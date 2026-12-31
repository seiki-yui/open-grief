#!/usr/bin/env python3
"""检查 ConfigTool 开头由 LTCG 生成的连续代码区，允许正常链接导致的地址变化。"""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
import struct

import match_report as mr


@dataclass
class Image:
    data: bytes
    pe: dict
    relocs: set[int]

    @classmethod
    def load(cls, path):
        data = Path(path).read_bytes()
        pe = mr.parse_pe(data)
        return cls(data, pe, mr.parse_reloc_rvas(data, pe))

    def read(self, va, size):
        return mr.read_initialized(self.data, self.pe, va, size)

    def integer(self, va):
        return struct.unpack("<I", self.read(va, 4))[0]

    def relocated(self, va):
        rva = va - self.pe["image_base"]
        return all(rva + i in self.relocs for i in range(4))

    def bounds(self, name):
        section = next(s for s in self.pe["sections"] if s["name"] == name)
        start = self.pe["image_base"] + section["va"]
        return start, start + min(section["vsz"], section["rsz"])


def rtti(image):
    """用 MSVC x86 类型描述符和完整对象定位符区分指令形状相同的虚函数。"""
    start, end = image.bounds(".data")
    names = {}
    for match in re.finditer(rb"\.\?A[VU][\x21-\x7e]+?@@\x00", image.read(start, end - start)):
        va = start + match.start() - 8
        if va < start or not image.relocated(va):
            continue
        # 匿名命名空间含编译路径的标识。仅规范化引用标签，保留原始数据供整文件比较。
        name = match[0][:-1].decode("ascii")
        names[va] = "type " + re.sub(r"\?A0x[0-9a-fA-F]{8}@", "?A...@", name)

    first, last = image.bounds(".text")
    start, end = image.bounds(".rdata")
    tables = {}
    slots = defaultdict(list)
    for pointer in range(start, end - 7, 4):
        if not image.relocated(pointer):
            continue
        locator = image.integer(pointer)
        if not (start <= locator <= end - 20 and image.relocated(locator + 12)):
            continue
        owner = names.get(image.integer(locator + 12))
        if not owner or image.integer(locator) != 0:
            continue
        table = pointer + 4
        if not first <= image.integer(table) < last:
            continue
        label = f"vftable {owner}+{image.integer(locator + 4)}"
        tables[table] = label
        addr = table
        while addr <= end - 4 and image.relocated(addr):
            dest = image.integer(addr)
            if not first <= dest < last:
                break
            slots[dest].append((label, (addr - table) // 4))
            addr += 4
    return {**names, **tables}, {addr: sorted(items) for addr, items in slots.items()}


def locate(symbols, targets):
    by_name = defaultdict(set)
    for address, symbol in symbols:
        by_name[symbol].add(address)
    result = {}
    for va, _, label, pattern in targets:
        regex = re.compile(pattern)
        addresses = {address for name, addrs in by_name.items() if regex.fullmatch(name) for address in addrs}
        if len(addresses) != 1:
            raise ValueError(f"0x{va:08x} {label} 找到 {len(addresses)} 个 MAP 地址")
        if va in result:
            raise ValueError(f"重复的原版地址 0x{va:08x}")
        result[va] = addresses.pop()
    if len(set(result.values())) != len(result):
        raise ValueError("多个待检查的代码块映射到同一重建地址")
    return result


def check_starts(expected, actual):
    if expected != actual:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ValueError(f"代码区边界不同，缺少 {[hex(v) for v in missing]}，多出 {[hex(v) for v in extra]}")


@dataclass
class Block:
    body: bytes
    masked: list
    refs: dict
    slots: list
    tables: dict
    padding: int

    def differences(self, other):
        return [name for name, a, b in (
            ("函数体", self.masked, other.masked),
            ("已知引用", self.refs, other.refs),
            ("虚表槽位", self.slots, other.slots),
            ("跳转表", self.tables, other.tables),
        ) if a != b]


def read_block(image, start, end, names, slots, objects):
    """按下一个入口划分，异常处理片段保留在所属块内。"""
    raw = image.read(start, end - start).rstrip(b"\xcc")
    if not raw:
        raise ValueError(f"0x{start:08x} 代码区块为空")
    base = image.pe["image_base"]
    body = mr.strip_trailing_jumptable(raw, start, base, image.relocs)
    mask = mr.mask_func(body, start, base, image.relocs)
    refs = mr.known_refs(body, start, image.pe, image.relocs, names, objects)
    tables = mr.jump_tables(image.data, image.pe, body, start, image.relocs)
    if len(raw) > len(body):
        table_start = (len(body) + 3) & ~3
        if len(tables) != 1 or table_start + 4 * len(next(iter(tables.values()))) != len(raw):
            raise ValueError(f"0x{start:08x} 跳转表长度与指令引用不符")
    return Block(body, mask, refs, slots.get(start, []), tables, end - start - len(raw))


def blocks(image, mapping, anchor, objects):
    names, slots = rtti(image)
    # 折叠后的函数可能有多个名字。用原版地址作为标识，允许不同模板拥有相同的简写名。
    names.update({dest: f"code {src:08x}" for src, dest in mapping.items()})
    ordered = sorted((dest, src) for src, dest in mapping.items() if src < anchor)
    if not ordered or ordered[0][0] != image.bounds(".text")[0] or ordered[-1][0] >= mapping[anchor]:
        raise ValueError("LTCG 段首尾未覆盖")
    ends = [dest for dest, _ in ordered[1:]] + [mapping[anchor]]
    return {src: read_block(image, dest, end, names, slots, objects)
            for (dest, src), end in zip(ordered, ends)}


def compare(exe=mr.BUILT_EXE, map_path=mr.BUILT_MAP, detail=False):
    original = Image.load(mr.ORIG_EXE)
    built = Image.load(exe)
    functions = list(mr.load_targets("track")) + list(mr.load_targets("ltcg"))
    anchors = list(mr.load_targets("anchor"))
    if len(anchors) != 1:
        raise ValueError("缺少唯一的运行库边界")
    anchor = anchors[0][0]
    targets = functions + anchors
    info = {va: (size, name) for va, size, name, _ in targets}
    syms = mr.parse_map(map_path)
    mapping = locate(syms, targets)
    check_starts({dest for va, dest in mapping.items() if va < anchor},
                 {v for v, name in syms if v < mapping[anchor] and not name.startswith("__catch$")})
    old_objects, new_objects, errors = mr.compare_objects(
        original.data, original.pe, built.data, built.pe, mr.parse_map(map_path, ("0002", "0003")))
    old = blocks(original, {v: v for v in mapping}, anchor, old_objects)
    new = blocks(built, mapping, anchor, new_objects)
    passed = same_va = same_body = size = refs = slots = 0
    for va, a in old.items():
        b = new[va]
        length, label = info[va]
        reasons = a.differences(b)
        if length > len(a.body):
            reasons.append("符号长度超过代码块")
        if not reasons:
            passed += 1
            size += len(a.body)
        same_va += va == mapping[va]
        same_body += a.body == b.body
        refs += len(a.refs)
        slots += len(a.slots)
        if reasons or detail:
            status = "、".join(reasons) if reasons else "通过"
            print(f"{va:08x} {mapping[va]:08x} {len(a.body):4d} {label}  {status}")
    print(f"LTCG 代码块 {passed}/{len(old)} 通过，覆盖 {size:,} B，"
          f"同址 {same_va}，原始函数体相同 {same_body}")
    print(f"原版已识别 {refs} 处引用、{slots} 个虚表槽位，"
          f"块间对齐字节共 {sum(x.padding for x in old.values())} / {sum(x.padding for x in new.values())} B")
    for error in errors:
        print(f"数据校验失败，{error}")
    return passed == len(old) and not errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detail", action="store_true", help="显示全部代码块及两侧地址")
    args = parser.parse_args()
    try:
        return 0 if compare(detail=args.detail) else 1
    except (OSError, ValueError, struct.error) as error:
        print(f"LTCG 检查失败，{error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
