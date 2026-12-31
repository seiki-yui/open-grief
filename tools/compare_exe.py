#!/usr/bin/env python3
"""原版 EXE 与原生重建 EXE 逐项比对工具。

对比内容：
- 文件大小与 SHA256
- PE 基础头字段与入口点
- Rich Header 编译器/工具对象表
- 各节区（.text/.rdata/.data/.rsrc/.reloc）大小与逐字节匹配率
- 导入表 DLL 与函数顺序
- 首个字节差异位置及十六进制上下文

用法：
    python tools/compare_exe.py <原版EXE> <重建EXE>
"""

import hashlib
from pathlib import Path
import struct
import sys

from peinfo import parse_pe


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hex_dump_slice(data: bytes, offset: int, radius: int = 16) -> str:
    start = max(0, offset - radius)
    end = min(len(data), offset + radius)
    return " ".join(f"{b:02x}" for b in data[start:end])


def compare_exe(orig_path: str, built_path: str) -> int:
    orig_data = Path(orig_path).read_bytes()
    built_data = Path(built_path).read_bytes()

    orig_sha = sha256_bytes(orig_data)
    built_sha = sha256_bytes(built_data)
    exact = orig_data == built_data

    print(f"原版: {orig_path} ({len(orig_data)} 字节) SHA256={orig_sha}")
    print(f"重建: {built_path} ({len(built_data)} 字节) SHA256={built_sha}")
    same = sum(x == y for x, y in zip(orig_data, built_data))
    total = max(len(orig_data), len(built_data))
    print(f"全文件同位相同 {same:,}/{total:,} 字节，计入长度差后相差 {total - same:,} 字节")
    if exact:
        print("结论: 100% 逐字节完全一致！")
        return 0

    o = parse_pe(orig_data)
    b = parse_pe(built_data)

    print("\n=== PE 头对比 ===")
    for k in ("linker", "image_base", "entry_rva", "size_of_image", "subsystem", "dll_chars"):
        ov, bv = o[k], b[k]
        mark = "OK  " if ov == bv else "DIFF"
        fmt = (lambda x: f"0x{x:x}") if isinstance(ov, int) else str
        print(f"  [{mark}] {k:15s}: orig={fmt(ov)} | built={fmt(bv)}")

    print("\n=== Rich Header 对比 ===")
    if o["rich_entries"] == b["rich_entries"]:
        print("  [OK  ] 所有 Rich 条目完全一致")
    else:
        print(f"  [DIFF] orig={len(o['rich_entries'])} 项 vs built={len(b['rich_entries'])} 项")
        max_len = max(len(o["rich_entries"]), len(b["rich_entries"]))
        for i in range(max_len):
            oe = o["rich_entries"][i] if i < len(o["rich_entries"]) else None
            be = b["rich_entries"][i] if i < len(b["rich_entries"]) else None
            mark = "OK  " if oe == be else "DIFF"
            print(f"    [{mark}] {i:2d}: orig={oe} | built={be}")

    print("\n=== 节区逐字节对比 ===")
    b_map = {s["name"]: s for s in b["sections"]}
    for os_sec in o["sections"]:
        name = os_sec["name"]
        bs_sec = b_map.get(name)
        if not bs_sec:
            print(f"  [MISS] {name:8s}: 重建文件中缺失")
            continue
        o_raw = orig_data[os_sec["rptr"] : os_sec["rptr"] + os_sec["rsz"]]
        b_raw = built_data[bs_sec["rptr"] : bs_sec["rptr"] + bs_sec["rsz"]]
        common = min(len(o_raw), len(b_raw))
        same = sum(1 for x, y in zip(o_raw[:common], b_raw[:common]) if x == y)
        pct = (same * 100.0 / max(1, len(o_raw)))
        first_diff = next(
            (i for i in range(common) if o_raw[i] != b_raw[i]),
            common if len(o_raw) != len(b_raw) else None,
        )
        status = "OK  " if first_diff is None else "DIFF"
        diff_info = "" if first_diff is None else f" 首个差异=+0x{first_diff:x}"
        print(
            f"  [{status}] {name:8s} VSz:0x{os_sec['vsz']:x}/0x{bs_sec['vsz']:x} "
            f"RawSz:0x{os_sec['rsz']:x}/0x{bs_sec['rsz']:x} 匹配={pct:6.2f}%{diff_info}"
        )

    print("\n=== 导入表对比 ===")
    o_dlls = [(d, len(fs)) for d, fs in o["imports"]]
    b_dlls = [(d, len(fs)) for d, fs in b["imports"]]
    if o["imports"] == b["imports"]:
        print("  [OK  ] DLL 及导入函数顺序完全一致")
    else:
        print(f"  [DIFF] DLL 概览 orig={o_dlls}")
        print(f"         DLL 概览 built={b_dlls}")

    # 全文件首个差异
    min_len = min(len(orig_data), len(built_data))
    first = next((i for i in range(min_len) if orig_data[i] != built_data[i]), min_len)
    print(f"\n全文件首个差异偏移: 0x{first:x} ({first})")
    print(f"  orig : {hex_dump_slice(orig_data, first)}")
    print(f"  built: {hex_dump_slice(built_data, first)}")
    return 1


def main() -> int:
    if len(sys.argv) != 3:
        print("用法: python tools/compare_exe.py <原版EXE> <重建EXE>")
        return 2
    try:
        return compare_exe(sys.argv[1], sys.argv[2])
    except (OSError, ValueError, struct.error) as exc:
        print(f"比对失败，{exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
