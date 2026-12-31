#!/usr/bin/env python3
"""原生链接后按 CSV 中标记为 track 的目标进行函数比对。"""

import argparse
import csv
import difflib
import os
import re
import struct
import sys
import tomllib

from peinfo import parse_pe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_EXE = os.path.join(ROOT, "orig", "gs_1.1", "ConfigTool.exe")
BUILT_EXE = os.path.join(ROOT, "build", "ConfigTool.exe")
BUILT_MAP = os.path.join(ROOT, "build", "ConfigTool.map")

sys.path.insert(0, os.path.join(ROOT, "build", "python"))
try:
    import capstone
except ImportError:
    raise SystemExit("需要 Capstone 5，请按 docs/research/configtool.md 的离线步骤安装。")


def load_targets(status="track"):
    with open(os.path.join(ROOT, "config", "project.toml"), "rb") as f:
        cfg = tomllib.load(f)["target"]["config_tool"]
    with open(os.path.join(ROOT, cfg["symbols_csv"]), encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["status"] != status:
                continue
            # 匿名命名空间标识随路径变化，仅在查找 MAP 符号时忽略。
            name = re.escape(row["mangled"])
            pattern = re.sub(r"0x[0-9a-fA-F]{8}@", "0x[0-9a-fA-F]{8}@", name)
            yield int(row["address"], 16), int(row["size"]), row["name"], "^" + pattern + "$"


TARGET_FUNCS = list(load_targets())


def parse_reloc_rvas(data: bytes, pe_info: dict) -> set[int]:
    """解析 PE BaseReloc 节，返回所有 32 位 HIGHLOW 重定位对应的 RVA 字节偏移集合。"""
    rva, size = pe_info["dds"]["BaseReloc"]
    if not rva or not size:
        return set()
    reloc_sec = next(
        (s for s in pe_info["sections"] if s["va"] <= rva < s["va"] + max(s["vsz"], s["rsz"])),
        None,
    )
    if not reloc_sec:
        return set()
    off = reloc_sec["rptr"] + (rva - reloc_sec["va"])
    end = off + size
    res = set()
    while off + 8 <= end:
        page_rva, block_sz = struct.unpack_from("<II", data, off)
        if block_sz < 8:
            break
        cnt = (block_sz - 8) // 2
        for i in range(cnt):
            ent = struct.unpack_from("<H", data, off + 8 + i * 2)[0]
            if (ent >> 12) == 3:  # IMAGE_REL_BASED_HIGHLOW
                base_rva = page_rva + (ent & 0xFFF)
                for k in range(4):
                    res.add(base_rva + k)
        off += block_sz
    return res


def va_to_bytes(data: bytes, pe_info: dict, va: int, length: int) -> bytes:
    rva = va - pe_info["image_base"]
    for s in pe_info["sections"]:
        if s["va"] <= rva < s["va"] + s["vsz"]:
            off = s["rptr"] + (rva - s["va"])
            return data[off : off + length]
    return b""


def strip_trailing_jumptable(code: bytes, base_va: int, img_base: int, relocs: set[int]) -> bytes:
    """剥离紧跟在函数尾部的 switch 跳转表及紧邻对齐填充字节。"""
    n = len(code)
    if n < 16 or (n % 4) != 0:
        # 尾部可能不足 4 字节对齐，先尝试找末尾 4 字节对齐处
        aligned_end = n - (n % 4)
    else:
        aligned_end = n
    base_rva = base_va - img_base
    pos = aligned_end
    count = 0
    while pos >= 4:
        off = pos - 4
        rva = base_rva + off
        if rva not in relocs:
            break
        target = struct.unpack_from("<I", code, off)[0]
        if not (base_va <= target < base_va + n):
            break
        count += 1
        pos = off
    if count >= 4:
        code = code[:pos]
        # 剥离紧邻跳转表前的常见对齐填充（如 8d 49 00 / 8b ff / 66 90 / 90 / cc）
        while True:
            if code.endswith(b"\x8d\x49\x00"):
                code = code[:-3]
            elif code.endswith(b"\x8b\xff") or code.endswith(b"\x66\x90"):
                code = code[:-2]
            elif code.endswith(b"\x90") or code.endswith(b"\xcc"):
                code = code[:-1]
            else:
                break
    return code


def address_operands(code: bytes, base_va: int, img_base: int, relocs: set[int]) -> dict[int, int]:
    """返回地址字段偏移和实际目标，供掩码与引用检查共用。"""
    result = {}
    i = 0
    while i < len(code):
        if base_va - img_base + i not in relocs:
            i += 1
            continue
        if i + 4 > len(code) or not all(base_va - img_base + k in relocs for k in range(i, i + 4)):
            raise ValueError(f"0x{base_va + i:08x} 重定位字段不完整")
        result[i] = struct.unpack_from("<I", code, i)[0]
        i += 4
    decoder = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    end = 0
    for addr, size, _, _ in decoder.disasm_lite(code, base_va):
        start = addr - base_va
        end = start + size
        if size == 5 and code[start] in (0xE8, 0xE9):
            dest = end + struct.unpack_from("<i", code, start + 1)[0]
            if not 0 <= dest < len(code):
                if any(base_va - img_base + k in relocs for k in range(start, end)):
                    raise ValueError(f"0x{addr:08x} 相对分支与重定位重叠")
                result[start + 1] = base_va + dest
    if not code or end != len(code):
        raise ValueError(f"0x{base_va:08x}+0x{end:x} 指令不完整，请核对函数范围")
    return result


def mask_func(code: bytes, base_va: int, img_base: int, relocs: set[int], *, operands=None) -> list[int | None]:
    """仅掩盖 HIGHLOW 地址及跨函数直接调用和跳转的 rel32 字段。"""
    masked = list(code)
    if operands is None:
        operands = address_operands(code, base_va, img_base, relocs)
    for i in operands:
        masked[i:i + 4] = [None] * 4
    return masked


def known_refs(code, va, pe, relocs, names, objects=(), *, operands=None):
    """标识已知函数、导入槽和数据成员引用，未定位目标留待人工验证。"""
    refs = {}
    if operands is None:
        operands = address_operands(code, va, pe["image_base"], relocs)
    for i, dest in operands.items():
        if dest in pe["iat_names"]:
            refs[i] = pe["iat_names"][dest]
        elif dest in names:
            refs[i] = names[dest]
        else:
            for start, length, label in objects:
                if start <= dest < start + length:
                    refs[i] = f"{label}+0x{dest - start:x}"
                    break
    return refs


def jump_tables(data, pe, code, va, relocs):
    """核对 x86 jmp [index*4 + 表地址] 引用的紧邻跳转表，保留分支顺序和重复项。"""
    decoder = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    starts = set()
    tables = {}
    for addr, size, _, _ in decoder.disasm_lite(code, va):
        starts.add(addr)
        i = addr - va
        # FF /4，SIB 指定比例 4、无基址。索引字段 4 代表无索引。
        if size != 7 or code[i:i + 2] != b"\xff\x24":
            continue
        sib = code[i + 2]
        if (sib & 0xc7) != 0x85 or sib == 0xa5:
            continue
        table = struct.unpack_from("<I", code, i + 3)[0]
        if table == ((va + len(code) + 3) & ~3):
            tables[i] = table
    result = {}
    for i, table in tables.items():
        targets = []
        slot = table
        while slot - pe["image_base"] in relocs:
            raw = va_to_bytes(data, pe, slot, 4)
            if len(raw) != 4:
                raise ValueError(f"0x{slot:08x} 跳转表项不完整")
            target = struct.unpack("<I", raw)[0]
            if target not in starts:
                break
            targets.append(target - va)
            slot += 4
        result[i] = targets
    return result


def parse_map(map_path: str, segments=("0001",)) -> list[tuple[int, str]]:
    """解析 MSVC .map 文件中指定段的符号，默认只取 .text。"""
    syms = []
    pat = re.compile(r"^\s*([0-9a-fA-F]{4}):[0-9a-fA-F]{8}\s+(\S+)\s+([0-9a-fA-F]{8})\s+")
    with open(map_path, "r", encoding="latin1", errors="replace") as f:
        for line in f:
            m = pat.match(line)
            if m and m.group(1) in segments:
                syms.append((int(m.group(3), 16), m.group(2)))
    syms.sort(key=lambda x: x[0])
    return syms


def read_initialized(data, pe, address, size):
    """只读取磁盘上真实存在的节内数据，防止把 .bss 映射到后续节。"""
    for section in pe["sections"]:
        delta = address - pe["image_base"] - section["va"]
        if delta >= 0 and delta + size <= section["rsz"]:
            start = section["rptr"] + delta
            if start + size <= len(data):
                return data[start:start + size]
    raise ValueError(f"0x{address:08x} 起的 {size} 字节不在已初始化节内")


def input_format(data, pe, address):
    """比较 32 位 DIDATAFORMAT 的字段、对象序列和 GUID，允许表及 GUID 随链接移动。"""
    header = read_initialized(data, pe, address, 24)
    size, stride, flags, state_size, count, table = struct.unpack("<6I", header)
    if size != 24 or stride != 16 or not count:
        raise ValueError(f"0x{address:08x} 不是有效的 32 位 DirectInput 格式表")
    raw = read_initialized(data, pe, table, count * stride)
    entries = []
    for guid, offset, kind, options in struct.iter_unpack("<4I", raw):
        value = read_initialized(data, pe, guid, 16) if guid else None
        entries.append((value, offset, kind, options))
    return flags, state_size, entries


def compare_objects(orig_data, o_pe, built_data, b_pe, symbols):
    """按 MAP 符号定位全局对象，同时验证控件 ID 和 DirectInput 格式表。"""
    original, built, errors = [], [], []
    for status in ("data", "bytes", "format"):
        for va, length, label, pattern in load_targets(status):
            original.append((va, length, label))
            matches = {addr for addr, symbol in symbols if re.fullmatch(pattern, symbol)}
            if len(matches) != 1:
                errors.append(f"{label} 无法唯一定位")
                continue
            addr = matches.pop()
            built.append((addr, length, label))
            if status == "data":
                continue
            try:
                if status == "format":
                    same = input_format(orig_data, o_pe, va) == input_format(built_data, b_pe, addr)
                else:
                    same = (read_initialized(orig_data, o_pe, va, length) ==
                            read_initialized(built_data, b_pe, addr, length))
                if not same:
                    errors.append(f"{label} 内容不同")
            except ValueError as exc:
                errors.append(f"{label} 读取失败，{exc}")
    return original, built, errors


def fmt_masked(seq: list[int | None]) -> str:
    return " ".join("??" if b is None else f"{b:02x}" for b in seq)


def main() -> int:
    if not (os.path.exists(ORIG_EXE) and os.path.exists(BUILT_EXE) and os.path.exists(BUILT_MAP)):
        print("错误: 缺少原版 EXE、build/ConfigTool.exe 或 build/ConfigTool.map")
        return 1

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diff", help="仅显示含指定关键词的函数和首个差异")
    parser.add_argument("--check", action="store_true", help="已验收函数退化时返回非零")
    args = parser.parse_args()
    if args.check and args.diff:
        parser.error("--check 必须检查完整目标集")
    diff_filter = (args.diff or "").lower()

    orig_data = open(ORIG_EXE, "rb").read()
    built_data = open(BUILT_EXE, "rb").read()
    o_pe = parse_pe(orig_data)
    b_pe = parse_pe(built_data)
    o_rel = parse_reloc_rvas(orig_data, o_pe)
    b_rel = parse_reloc_rvas(built_data, b_pe)
    syms = parse_map(BUILT_MAP)
    o_objects, b_objects, data_errors = compare_objects(
        orig_data, o_pe, built_data, b_pe, parse_map(BUILT_MAP, ("0002", "0003"))
    )

    located = {}
    for _, _, label, pattern in TARGET_FUNCS:
        rx = re.compile(pattern)
        matches = {va for va, nm in syms if rx.fullmatch(nm)}
        if len(matches) > 1:
            raise ValueError(f"{label} 对应多个 MAP 地址")
        if matches:
            located[label] = matches.pop()
    orig_names = {va: label for va, _, label, _ in TARGET_FUNCS}
    if len(orig_names) != len(TARGET_FUNCS) or len({x[2] for x in TARGET_FUNCS}) != len(TARGET_FUNCS):
        raise ValueError("跟踪目标存在重复名称或原版地址")
    built_names = {va: label for label, va in located.items()}
    passed = set()
    raw_count = found_cnt = total = 0
    print(f"{'函数名称':36s} {'原版B':>5s} {'重建B':>5s} {'同位率':>7s} {'对齐率':>7s}  {'状态/说明'}")
    print("-" * 92)
    for o_va, o_len, label, _ in TARGET_FUNCS:
        if diff_filter and diff_filter not in label.lower():
            continue
        total += 1
        if label not in located:
            print(f"{label:36s} {o_len:5d} {'-':>5s} {'-':>7s} {'-':>7s}  [未找到/被内联或折叠]")
            continue
        found_cnt += 1
        b_va = located[label]
        next_va = next((va for va, _ in syms if va > b_va), None)
        b_end = (
            next_va
            if next_va is not None
            else b_pe["image_base"] + b_pe["sections"][0]["va"] + b_pe["sections"][0]["vsz"]
        )
        b_raw = va_to_bytes(built_data, b_pe, b_va, max(0, b_end - b_va)).rstrip(b"\xCC")
        b_raw = strip_trailing_jumptable(b_raw, b_va, b_pe["image_base"], b_rel)
        o_raw = va_to_bytes(orig_data, o_pe, o_va, o_len)

        om = mask_func(o_raw, o_va, o_pe["image_base"], o_rel)
        bm = mask_func(b_raw, b_va, b_pe["image_base"], b_rel)

        common = min(len(om), len(bm))
        same = sum(1 for i in range(common) if om[i] == bm[i])
        denom = max(len(om), len(bm), 1)
        pos_pct = same * 100.0 / denom

        # 将掩码统一转成可哈希 token 计算序列对齐率
        ot = [-1 if x is None else x for x in om]
        bt = [-1 if x is None else x for x in bm]
        align_pct = difflib.SequenceMatcher(None, ot, bt).ratio() * 100.0

        is_exact = om == bm
        tag = f"b_va=0x{b_va:08x}"
        if is_exact:
            old = known_refs(o_raw, o_va, o_pe, o_rel, orig_names, o_objects)
            new = known_refs(b_raw, b_va, b_pe, b_rel, built_names, b_objects)
            old_tables = jump_tables(orig_data, o_pe, o_raw, o_va, o_rel)
            new_tables = jump_tables(built_data, b_pe, b_raw, b_va, b_rel)
            if old != new:
                tag = "已知引用目标不同"
            elif old_tables != new_tables:
                tag = "跳转表目标不同"
            else:
                passed.add(label)
                tag = "EXACT!"
        if o_raw == b_raw:
            raw_count += 1
            tag += " RAW"
        print(f"{label:36s} {len(om):5d} {len(bm):5d} {pos_pct:6.2f}% {align_pct:6.2f}%  {tag}")

        if diff_filter and is_exact and old != new:
            print(f"  原版引用 {old}\n  重建引用 {new}")
        if diff_filter and is_exact and old_tables != new_tables:
            print(f"  原版跳转表 {old_tables}\n  重建跳转表 {new_tables}")
        if diff_filter:
            first_diff = next(
                (i for i in range(common) if om[i] != bm[i]),
                common if len(om) != len(bm) else None,
            )
            print(f"  首个差异偏移: {f'+0x{first_diff:x} ({first_diff})' if first_diff is not None else '无'}")
            lo = max(0, (first_diff or 0) - 16)
            hi = min(len(om), (first_diff or 0) + 48)
            hi_b = min(len(bm), (first_diff or 0) + 48)
            print(f"  ORIG  [0x{lo:x}..]: {fmt_masked(om[lo:hi])}")
            print(f"  BUILT [0x{lo:x}..]: {fmt_masked(bm[lo:hi_b])}")

    print("-" * 92)
    print(f"统计: 目标 {total} 项 | 已定位 {found_cnt} 项 | 掩码及已知引用匹配 {len(passed)} 项 | 原始字节相同 {raw_count} 项")
    for error in data_errors:
        print(f"数据校验失败，{error}")
    if args.check:
        path = os.path.join(ROOT, "config", "configtool_baseline.txt")
        with open(path, encoding="utf-8") as f:
            missing = set(f.read().splitlines()) - passed
        if missing:
            print("以下已验收函数退化或缺失", sorted(missing))
            return 1
        if data_errors:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
