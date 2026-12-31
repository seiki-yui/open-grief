#!/usr/bin/env python3
"""函数级重定位掩码字节比对工具（专用于 LTCG 链接后逐函数匹配度体检）。

原理：
- 读取 build/ConfigTool.map 获取重建 EXE 中各函数符号与 VA；
- 读取原版与重建 EXE 的 .reloc 表，将指令中的绝对地址重定位字节与 E8/E9 相对跳转偏移掩码为通配；
- 按最长公共前缀 / 同位置字节计算每个关键函数的掩码匹配率，精准定位差异点。

用法：
    python tools/match_report.py
"""

import os
import re
import struct
import sys

from peinfo import parse_pe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_EXE = os.path.join(ROOT, "orig", "gs_1.1", "ConfigTool.exe")
BUILT_EXE = os.path.join(ROOT, "build", "ConfigTool.exe")
BUILT_MAP = os.path.join(ROOT, "build", "ConfigTool.map")

# (原版VA, 原版长度, 可读名称, map符号匹配正则)
TARGET_FUNCS = [
    (0x00401770, 60, "CFileReader::Open(const char*)", r"Open@CFileReader@@UAE_NPBD@Z"),
    (0x004017B0, 37, "CFileReader::Read", r"Read@CFileReader@@UAE_NPAXK@Z"),
    (0x00401850, 63, "CFileWriter::Open(const char*)", r"Open@CFileWriter@@UAE_NPBD@Z"),
    (0x004018D0, 37, "CFileWriter::Write", r"Write@CFileWriter@@UAE_NPBXK@Z"),
    (0x00401950, 95, "ResetConfigDefaults", r"ResetConfigDefaults@@YAXXZ"),
    (0x004019B0, 237, "LoadConfigFile", r"LoadConfigFile@@YA_NXZ"),
    (0x00401AA0, 219, "SaveConfigFile", r"SaveConfigFile@@YA_NXZ"),
    (0x00401C30, 260, "CInputEdit::CInputEdit", r"\?\?0CInputEdit@@QAE@XZ"),
    (0x00401DD0, 366, "CInputEdit::OnPaint", r"OnPaint@CInputEdit@@"),
    (0x00402480, 133, "CInputDialog::OnMessage", r"OnMessage@CInputDialog@@"),
    (0x004026A0, 1586, "CConfigDialog::OnInitDialog", r"OnInitDialog@CConfigDialog@@"),
    (0x00402CE0, 226, "CConfigDialog::ResetKeyDefaults", r"ResetKeyDefaults@CConfigDialog@@"),
    (0x00402DD0, 156, "CConfigDialog::OnTabChange", r"OnTabChange@CConfigDialog@@"),
    (0x00402E70, 134, "CConfigDialog::FocusNextEdit", r"FocusNextEdit@CConfigDialog@@"),
    (0x00402F00, 624, "CConfigDialog::OnTimer", r"OnTimer@CConfigDialog@@"),
    (0x00403180, 170, "CConfigDialog::OnHScroll", r"OnHScroll@CConfigDialog@@"),
    (0x00403230, 218, "CConfigDialog::OnDefault", r"OnDefault@CConfigDialog@@"),
    (0x00403310, 512, "CConfigDialog::OnOK", r"OnOK@CConfigDialog@@"),
    (0x00403610, 428, "WinMain", r"_WinMain@16"),
    (0x0040CBE0, 94, "windows_file_codecvt::do_in", r"do_in@windows_file_codecvt@@"),
    (0x0040CC40, 98, "windows_file_codecvt::do_out", r"do_out@windows_file_codecvt@@"),
    (0x0040D850, 375, "generic_error_category::message", r"message@generic_error_category@"),
    (0x0040D9D0, 422, "system_error_category::message", r"message@system_error_category@"),
]


def parse_reloc_rvas(data: bytes, pe_info: dict) -> set[int]:
    """解析 PE BaseReloc 节，返回所有 32 位 HIGHLOW 重定位对应的 RVA 字节偏移集合。"""
    rva, size = pe_info["dds"]["BaseReloc"]
    if not rva or not size:
        return set()
    reloc_sec = next((s for s in pe_info["sections"] if s["va"] <= rva < s["va"] + max(s["vsz"], s["rsz"])), None)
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


def mask_func(code: bytes, base_va: int, img_base: int, relocs: set[int]) -> list[int | None]:
    """将重定位地址字节以及 E8/E9 相对跳转的目标偏移掩码为 None。"""
    masked: list[int | None] = list(code)
    base_rva = base_va - img_base
    for i in range(len(code)):
        if (base_rva + i) in relocs:
            masked[i] = None
    i = 0
    while i + 5 <= len(code):
        if code[i] in (0xE8, 0xE9):
            for k in range(1, 5):
                masked[i + k] = None
            i += 5
        else:
            i += 1
    return masked


def parse_map(map_path: str) -> list[tuple[int, str]]:
    """解析 MSVC .map 文件中所有位于 .text (segment 0001) 的符号。"""
    syms = []
    pat = re.compile(r"^\s*0001:([0-9a-fA-F]{8})\s+(\S+)\s+([0-9a-fA-F]{8})\s+")
    with open(map_path, "r", encoding="latin1", errors="replace") as f:
        for line in f:
            m = pat.match(line)
            if m:
                syms.append((int(m.group(3), 16), m.group(2)))
    syms.sort(key=lambda x: x[0])
    return syms


def main() -> int:
    if not (os.path.exists(ORIG_EXE) and os.path.exists(BUILT_EXE) and os.path.exists(BUILT_MAP)):
        print("错误: 缺少原版 EXE、build/ConfigTool.exe 或 build/ConfigTool.map")
        return 1

    orig_data = open(ORIG_EXE, "rb").read()
    built_data = open(BUILT_EXE, "rb").read()
    o_pe = parse_pe(orig_data)
    b_pe = parse_pe(built_data)
    o_rel = parse_reloc_rvas(orig_data, o_pe)
    b_rel = parse_reloc_rvas(built_data, b_pe)
    syms = parse_map(BUILT_MAP)

    print(f"{'函数名称':36s} {'原版B':>5s} {'重建B':>5s} {'掩码匹配':>8s}  {'状态/说明'}")
    print("-" * 82)
    for o_va, o_len, label, sym_re in TARGET_FUNCS:
        rx = re.compile(sym_re)
        idx = next((i for i, (_, nm) in enumerate(syms) if rx.search(nm)), None)
        if idx is None:
            print(f"{label:36s} {o_len:5d} {'-':>5s} {'-':>8s}  [未找到/被内联或裁剪]")
            continue
        b_va = syms[idx][0]
        # 计算重建函数长度（到下一个符号为止，去掉末尾 0xCC 对齐填充）
        b_end = syms[idx + 1][0] if idx + 1 < len(syms) else b_pe["image_base"] + b_pe["sections"][0]["va"] + b_pe["sections"][0]["vsz"]
        b_raw = va_to_bytes(built_data, b_pe, b_va, max(0, b_end - b_va))
        b_raw_trim = b_raw.rstrip(b"\xCC")
        o_raw = va_to_bytes(orig_data, o_pe, o_va, o_len)

        om = mask_func(o_raw, o_va, o_pe["image_base"], o_rel)
        bm = mask_func(b_raw_trim, b_va, b_pe["image_base"], b_rel)

        common = min(len(om), len(bm))
        same = sum(1 for i in range(common) if om[i] is None or bm[i] is None or om[i] == bm[i])
        denom = max(len(om), len(bm), 1)
        pct = same * 100.0 / denom
        tag = "EXACT!" if (len(om) == len(bm) and same == len(om)) else f"b_va=0x{b_va:08x}"
        print(f"{label:36s} {len(om):5d} {len(bm):5d} {pct:7.2f}%  {tag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
