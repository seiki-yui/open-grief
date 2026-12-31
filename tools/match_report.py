#!/usr/bin/env python3
"""函数级重定位掩码字节比对工具（专用于 LTCG 链接后逐函数匹配度体检）。

原理：
- 读取 build/ConfigTool.map 获取重建 EXE 中各函数符号与 VA；
- 读取原版与重建 EXE 的 .reloc 表，将指令中的绝对地址重定位字节与 E8/E9 相对跳转偏移掩码为通配；
- 同时输出同位置掩码匹配率与 difflib 对齐相似度，支持 --diff <关键字> 打印首个差异与字节流。

用法：
    python tools/match_report.py
    python tools/match_report.py --diff OnPaint
"""

import difflib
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
    (0x004017E0, 4, "CFileReader::GetReadBytes", r"GetReadBytes@CFileReader@@UBEKXZ"),
    (0x004017F0, 13, "CFileReader::GetFileSize", r"GetFileSize@CFileReader@@UBEKXZ"),
    (0x00401850, 63, "CFileWriter::Open(const char*)", r"Open@CFileWriter@@UAE_NPBD@Z"),
    (0x00401890, 26, "CFileReader/Writer::Open(string)", r"Open@CFileReader@@UAE_NABV"),
    (0x004018B0, 26, "CFileReader/Writer::Close", r"Close@CFileReader@@UAEXXZ"),
    (0x004018D0, 37, "CFileWriter::Write", r"Write@CFileWriter@@UAE_NPBXK@Z"),
    (0x00401900, 27, "CFileReader/Writer::Seek", r"Seek@CFileReader@@UAEXJK@Z"),
    (0x00401950, 95, "ResetConfigDefaults", r"ResetConfigDefaults@@YAXXZ"),
    (0x004019B0, 237, "LoadConfigFile", r"LoadConfigFile@@YA_NXZ"),
    (0x00401AA0, 219, "SaveConfigFile", r"SaveConfigFile@@YA_NXZ"),
    (0x00401BC0, 106, "GetPressedPadInput", r"GetPressedPadInput@@YAHH@Z"),
    (0x00401C30, 260, "CInputEdit::CInputEdit", r"\?\?0CInputEdit@@QAE@XZ"),
    (0x00401D40, 55, "CInputEdit::~CInputEdit", r"\?\?1CInputEdit@@UAE@XZ"),
    (0x00401DD0, 369, "CInputEdit::OnPaint", r"OnPaint@CInputEdit@@"),
    (0x00401FB0, 362, "CInputDialog::CInputDialog", r"\?\?0CInputDialog@@QAE@XZ"),
    (0x00402120, 228, "CInputDialog::~CInputDialog", r"\?\?1CInputDialog@@UAE@XZ"),
    (0x00402210, 623, "CInputDialog::OnInitDialog", r"OnInitDialog@CInputDialog@@"),
    (0x00402480, 133, "CInputDialog::OnMessage", r"OnMessage@CInputDialog@@"),
    (0x004025A0, 245, "CConfigDialog::CConfigDialog", r"\?\?0CConfigDialog@@QAE@XZ"),
    (0x004026A0, 1586, "CConfigDialog::OnInitDialog", r"OnInitDialog@CConfigDialog@@"),
    (0x00402CE0, 226, "CConfigDialog::ResetKeyDefaults", r"ResetKeyDefaults@CConfigDialog@@"),
    (0x00402DD0, 156, "CConfigDialog::OnTabChange", r"OnTabChange@CConfigDialog@@"),
    (0x00402E70, 142, "CConfigDialog::FocusNextEdit", r"FocusNextEdit@CConfigDialog@@"),
    (0x00402F00, 624, "CConfigDialog::OnTimer", r"OnTimer@CConfigDialog@@"),
    (0x00403180, 170, "CConfigDialog::OnHScroll", r"OnHScroll@CConfigDialog@@"),
    (0x00403230, 218, "CConfigDialog::OnDefault", r"OnDefault@CConfigDialog@@"),
    (0x00403310, 512, "CConfigDialog::OnOK", r"OnOK@CConfigDialog@@"),
    (0x00403510, 21, "CConfigDialog::OnCancel", r"OnCancel@CConfigDialog@@"),
    (0x00403530, 51, "CConfigDialog::OnClose", r"OnClose@CConfigDialog@@"),
    (0x00403570, 22, "CConfigDialog::OnDestroy", r"OnDestroy@CConfigDialog@@"),
    (0x00403590, 128, "CConfigDialog::`scalar dtor'", r"\?\?_GCConfigDialog@@UAEPAXI@Z"),
    (0x00403610, 428, "WinMain", r"_WinMain@16"),
    (0x00408390, 142, "InitDirectInput", r"InitDirectInput@@YG_NPAUHWND__@@PAUHINSTANCE__@@@Z|InitDirectInput@@YA_NPAUHWND__@@PAUHINSTANCE__@@@Z"),
    (0x00408420, 331, "ReleaseDirectInput", r"ReleaseDirectInput@@YAXXZ"),
    (0x00408570, 188, "InitKeyboard", r"InitKeyboard@@YA_NXZ"),
    (0x00408630, 116, "UpdateGamepads", r"UpdateGamepads@@YAXXZ"),
    (0x004086B0, 98, "GetGamepadName", r"GetGamepadName@@YA"),
    (0x00408720, 361, "IsPadInputPressed", r"CheckPadInput@@YAEPBUDIJOYSTATE@@H@Z"),
    (0x004088D0, 515, "EnumJoyCallback", r"EnumJoyCallback@"),
    (0x00408AE0, 108, "EnumAxesCallback", r"EnumAxesCallback@"),
    (0x004099A0, 331, "CNativeDialog::DialogProc", r"DialogProc@CNativeDialog@@"),
    (0x00409D00, 354, "CNativeWindow::CNativeWindow", r"\?\?0CNativeWindow@@QAE@XZ"),
    (0x00409EA0, 229, "CNativeWindow::~CNativeWindow", r"\?\?1CNativeWindow@@UAE@XZ"),
    (0x00409F90, 372, "CNativeWindow::WindowProc", r"WindowProc@CNativeWindow@@"),
    (0x0040A120, 224, "CNativeWindow::OnMessage", r"OnMessage@CNativeWindow@@"),
    (0x0040A200, 223, "CNativeWindow::Unsubclass", r"Unsubclass@CNativeWindow@@"),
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


def fmt_masked(seq: list[int | None]) -> str:
    return " ".join("??" if b is None else f"{b:02x}" for b in seq)


def main() -> int:
    if not (os.path.exists(ORIG_EXE) and os.path.exists(BUILT_EXE) and os.path.exists(BUILT_MAP)):
        print("错误: 缺少原版 EXE、build/ConfigTool.exe 或 build/ConfigTool.map")
        return 1

    diff_filter = None
    if len(sys.argv) >= 3 and sys.argv[1] == "--diff":
        diff_filter = sys.argv[2].lower()

    orig_data = open(ORIG_EXE, "rb").read()
    built_data = open(BUILT_EXE, "rb").read()
    o_pe = parse_pe(orig_data)
    b_pe = parse_pe(built_data)
    o_rel = parse_reloc_rvas(orig_data, o_pe)
    b_rel = parse_reloc_rvas(built_data, b_pe)
    syms = parse_map(BUILT_MAP)

    exact_cnt = 0
    found_cnt = 0
    print(f"{'函数名称':36s} {'原版B':>5s} {'重建B':>5s} {'同位率':>7s} {'对齐率':>7s}  {'状态/说明'}")
    print("-" * 92)
    for o_va, o_len, label, sym_re in TARGET_FUNCS:
        if diff_filter and diff_filter not in label.lower():
            continue
        rx = re.compile(sym_re)
        idx = next((i for i, (_, nm) in enumerate(syms) if rx.search(nm)), None)
        if idx is None:
            print(f"{label:36s} {o_len:5d} {'-':>5s} {'-':>7s} {'-':>7s}  [未找到/被内联或折叠]")
            continue
        found_cnt += 1
        b_va = syms[idx][0]
        next_va = next((va for va, _ in syms[idx + 1 :] if va > b_va), None)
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
        same = sum(1 for i in range(common) if om[i] is None or bm[i] is None or om[i] == bm[i])
        denom = max(len(om), len(bm), 1)
        pos_pct = same * 100.0 / denom

        # 将掩码统一转成可哈希 token 计算序列对齐率
        ot = [-1 if x is None else x for x in om]
        bt = [-1 if x is None else x for x in bm]
        align_pct = difflib.SequenceMatcher(None, ot, bt).ratio() * 100.0

        is_exact = len(om) == len(bm) and same == len(om)
        if is_exact:
            exact_cnt += 1
        tag = "EXACT!" if is_exact else f"b_va=0x{b_va:08x}"
        print(f"{label:36s} {len(om):5d} {len(bm):5d} {pos_pct:6.2f}% {align_pct:6.2f}%  {tag}")

        if diff_filter:
            first_diff = next(
                (i for i in range(common) if om[i] is not None and bm[i] is not None and om[i] != bm[i]),
                common if len(om) != len(bm) else None,
            )
            print(f"  首个差异偏移: {f'+0x{first_diff:x} ({first_diff})' if first_diff is not None else '无'}")
            lo = max(0, (first_diff or 0) - 16)
            hi = min(len(om), (first_diff or 0) + 48)
            hi_b = min(len(bm), (first_diff or 0) + 48)
            print(f"  ORIG  [0x{lo:x}..]: {fmt_masked(om[lo:hi])}")
            print(f"  BUILT [0x{lo:x}..]: {fmt_masked(bm[lo:hi_b])}")

    print("-" * 92)
    print(f"统计: 目标 {len(TARGET_FUNCS)} 项 | 已定位 {found_cnt} 项 | 100% 掩码完全匹配 {exact_cnt} 项")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
