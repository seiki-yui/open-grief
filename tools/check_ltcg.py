#!/usr/bin/env python3
"""检查 ConfigTool 开头由 LTCG 生成的连续代码区，允许正常链接导致的地址变化。"""

import argparse
from collections import defaultdict
from dataclasses import dataclass
import os
from pathlib import Path
import re
import struct
import subprocess
import tomllib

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
    operands: dict
    table_padding: bytes

    def differences(self, other):
        return [name for name, a, b in (
            ("函数体", self.masked, other.masked),
            ("已知引用", self.refs, other.refs),
            ("虚表槽位", self.slots, other.slots),
            ("跳转表", self.tables, other.tables),
            ("跳转表前对齐", self.table_padding, other.table_padding),
        ) if a != b]


def read_block(image, start, end, names, slots, objects):
    """按下一个入口划分，异常处理片段保留在所属块内。"""
    raw = image.read(start, end - start).rstrip(b"\xcc")
    if not raw:
        raise ValueError(f"0x{start:08x} 代码区块为空")
    base = image.pe["image_base"]
    body = mr.strip_trailing_jumptable(raw, start, base, image.relocs)
    operands = mr.address_operands(body, start, base, image.relocs)
    mask = mr.mask_func(body, start, base, image.relocs, operands=operands)
    refs = mr.known_refs(body, start, image.pe, image.relocs, names, objects, operands=operands)
    tables = mr.jump_tables(image.data, image.pe, body, start, image.relocs)
    table_padding = b""
    if len(raw) > len(body):
        table_start = (len(body) + 3) & ~3
        if len(tables) != 1 or table_start + 4 * len(next(iter(tables.values()))) != len(raw):
            raise ValueError(f"0x{start:08x} 跳转表长度与指令引用不符")
        table_padding = raw[len(body):table_start]
    return Block(body, mask, refs, slots.get(start, []), tables, end - start - len(raw), operands,
                 table_padding)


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


def string_at(image, address, boost_roots):
    """仅把构建配置中的两个 Boost 根目录视作同一头文件来源。"""
    start, end = image.bounds(".rdata")
    if not start <= address < end:
        raise ValueError(f"0x{address:08x} 不在只读节内")
    value, zero, _ = image.read(address, end - address).partition(b"\0")
    if not zero:
        raise ValueError(f"0x{address:08x} 字符串没有结束符")
    for root in boost_roots:
        if value == root + b"\\boost/exception/detail/exception_ptr.hpp":
            return ("Boost", "exception_ptr.hpp")
    return value


def check_references(original, built, old, new, mapping, symbols, locals_, literals, boost_roots):
    """覆盖未由符号表直接命名的地址字段，并保持全区引用的一一对应关系。"""
    aliases = defaultdict(set)
    for addr, symbol in symbols:
        aliases[addr].add(symbol)
    forward, reverse, bases = {}, {}, {}
    count = 0
    code_start, code_end = original.bounds(".text")
    for va, block in old.items():
        other = new[va]
        if block.operands.keys() != other.operands.keys() or block.refs != other.refs:
            raise ValueError(f"0x{va:08x} 地址字段或已知引用不同")
        for off, target in block.operands.items():
            dest = other.operands[off]
            where = f"0x{va:08x}+0x{off:x} 引用 0x{target:08x} → 0x{dest:08x}"
            if forward.setdefault(target, dest) != dest or reverse.setdefault(dest, target) != target:
                raise ValueError(f"{where}，同一引用目标被拆分或合并")
            if off in block.refs:
                continue
            count += 1
            # 块内标签及紧随其后的跳转表必须保持相对位置。
            if va <= target < va + len(block.body) or (
                block.tables and target == va + ((len(block.body) + 3) & ~3)
            ):
                if dest - mapping[va] != target - va:
                    raise ValueError(f"{where}，块内偏移不同")
            elif code_start <= target < code_end:
                # 折叠时同一段处理代码可以对应多个函数，必须包含当前函数的处理器。
                if not any("__ehhandler$" + name in aliases[dest] for name in aliases[mapping[va]]):
                    raise ValueError(f"{where}，异常处理器与所属函数不符")
            elif target in literals:
                size = literals[target]
                lo, hi = built.bounds(".rdata")
                if not lo <= dest <= hi - size or original.read(target, size) != built.read(dest, size):
                    raise ValueError(f"{where}，常量表内容不同")
            else:
                for start, length, label, _ in locals_:
                    if start <= target < start + length:
                        # LTCG 不在 MAP 中列出这些内部静态对象。检查所有成员推得的基址。
                        base = dest - (target - start)
                        section = next(s for s in built.pe["sections"] if s["name"] == ".data")
                        data = built.pe["image_base"] + section["va"]
                        if (not data + section["rsz"] <= base <= data + section["vsz"] - length
                                or bases.setdefault(start, base) != base):
                            raise ValueError(f"{where}，{label} 所在区域或成员偏移不同")
                        break
                else:
                    if string_at(original, target, boost_roots) != string_at(built, dest, boost_roots):
                        raise ValueError(f"{where}，字符串内容不同")
    return count, len(forward)


def compare(exe=mr.BUILT_EXE, map_path=mr.BUILT_MAP, detail=False, *, full_text=False, rdata=False,
            icf=False, layout=False, check_against=None, check_raw=False):
    original = Image.load(mr.ORIG_EXE)
    built = Image.load(exe)
    regions = [] if layout or check_raw or check_against is not None else None
    if check_against is not None:
        folder = Path(check_against)
        previous = Image.load(folder / "ConfigTool.exe")
        if mr.boost_header(previous.data, previous.pe) != mr.boost_header(built.data, built.pe):
            raise ValueError("两份构建的 Boost 头文件路径不同，不能比较区间得失")
        baseline = []
        print("核对先前构建")
        if not check_code(original, previous, folder / "ConfigTool.map", rdata=rdata, regions=baseline):
            return False
        print("核对当前构建")
    if not check_code(original, built, map_path, detail=detail, full_text=full_text,
                      rdata=rdata, icf=icf, regions=regions):
        return False
    passed = True
    if check_raw:
        from check_configtool_layout import check_raw_regions
        original_path = mr.boost_header(original.data, original.pe) == mr.boost_header(built.data, built.pe)
        with (Path(mr.ROOT) / "config" / "configtool_regions.csv").open(encoding="ascii") as lines:
            passed = check_raw_regions(lines, regions, original_path, detail)
    if check_against is not None:
        from check_configtool_layout import check_progress
        passed = check_progress(baseline, regions, detail) and passed
    return passed


def check_code(original, built, map_path, *, detail=False, full_text=False, rdata=False,
               icf=False, regions=None):
    functions = list(mr.load_targets("track")) + list(mr.load_targets("ltcg"))
    anchors = list(mr.load_targets("anchor"))
    if len(anchors) != 1:
        raise ValueError("缺少唯一的运行库边界")
    anchor = anchors[0][0]
    targets = functions + anchors + list(mr.load_targets("external"))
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
    if passed == len(old):
        with open(Path(mr.ROOT) / "config" / "project.toml", "rb") as f:
            cfg = tomllib.load(f)
        roots = (cfg["toolchain"]["boost_dir"], cfg["target"]["config_tool"]["boost_include"])
        extra, unique = check_references(
            original, built, old, new, mapping, syms, list(mr.load_targets("local")),
            {va: size for va, size, _, _ in mr.load_targets("literal")},
            [root.encode("mbcs" if os.name == "nt" else "utf-8") for root in roots],
        )
        print(f"已检查 {refs + extra} 处掩码地址引用，指向 {unique} 个不同目标")
    print(f"原版已识别 {slots} 个虚表槽位，"
          f"块尾连续 CC 共 {sum(x.padding for x in old.values())} / {sum(x.padding for x in new.values())} B")
    for error in errors:
        print(f"数据校验失败，{error}")
    if passed != len(old) or errors:
        return False
    if full_text or rdata or icf or regions is not None:
        from check_configtool_runtime import check_runtime, zero_fill_records
        pairs, ranges = check_runtime(original, built, old, new, mapping, syms, anchor, rtti, detail,
                                      regions=regions)
        zero_records = zero_fill_records(original, built, pairs, old_objects, new_objects,
                                         list(mr.load_targets("local")), detail)
        if rdata:
            from check_configtool_rdata import check_rdata
            check_rdata(original, built, pairs, ranges, mr.parse_map(map_path, ("0002",)), zero_records)
        if regions is not None:
            from check_configtool_layout import explain, report, report_spacing
            from check_configtool_runtime import addresses
            for va, block in old.items():
                other = new[va]
                absolute = {i for i in block.operands if original.relocated(va + i)}
                if absolute != {i for i in other.operands if built.relocated(mapping[va] + i)}:
                    raise ValueError(f"0x{va:08x} 两侧的绝对地址字段位置不同")
                regions.append(explain(va, mapping[va], info[va][1], block.body, other.body,
                                       block.operands, other.operands, absolute))
            report(regions, ranges, anchor, detail)
            throw_targets = {va for va, (_, name) in info.items()
                             if name in {"_CxxThrowException", "std::_Xout_of_range"}}
            runtime = [row for row in regions if row.original >= anchor]
            report_spacing("原版", old, anchor, throw_targets,
                           [(row.original, row.size) for row in runtime], addresses(original), detail)
            report_spacing("重建", {mapping[va]: block for va, block in new.items()},
                           mapping[anchor], {mapping[va] for va in throw_targets},
                           [(row.built, row.size) for row in runtime], addresses(built), detail)
        if icf:
            from check_configtool_icf import diagnose
            diagnose(built, syms, ranges, detail)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detail", action="store_true", help="显示全部代码块及两侧地址")
    parser.add_argument("--full-text", action="store_true",
                        help="追加核对余下全部 MAP 区间、地址引用、异常表及区间间隙")
    parser.add_argument("--rdata", action="store_true",
                        help="包含 --full-text，再核对整个只读节及全部 HIGHLOW。需使用 --original-boost-path 构建")
    parser.add_argument("--icf", action="store_true",
                        help="包含 --full-text，使用现有对象在临时目录重链接，诊断同体函数折叠")
    parser.add_argument("--layout", action="store_true",
                        help="包含 --full-text，按地址字段解释区间原始字节差异，配合 --detail 列出单字段差异")
    parser.add_argument("--check-raw", action="store_true",
                        help="按实际 Boost 头文件路径逐项核对仓库中的原始区间基线，包含 --layout")
    parser.add_argument("--check-against", type=Path, metavar="DIR",
                        help="对照目录中的 ConfigTool.exe 和 ConfigTool.map，逐项检查已匹配的原始区间，包含 --layout")
    args = parser.parse_args()
    try:
        return 0 if compare(detail=args.detail, full_text=args.full_text, rdata=args.rdata,
                            icf=args.icf, layout=args.layout, check_against=args.check_against,
                            check_raw=args.check_raw) else 1
    except (OSError, ValueError, RuntimeError, struct.error, subprocess.CalledProcessError) as error:
        print(f"LTCG 检查失败，{error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
