#!/usr/bin/env python3
"""核对 ConfigTool 原生构建已恢复的 PE 特征。完整逐字节验收仍用 compare_exe.py。"""

import argparse
from pathlib import Path
import re
import struct

from build_configtool import ROOT, load_config, read_original
from peinfo import parse_pe, relocation_blocks, rva_bytes
from rsrc import iter_resources


def section_bytes(data, pe, name):
    section = next(s for s in pe["sections"] if s["name"] == name)
    return rva_bytes(data, pe, section["va"], section["rsz"])


def check_data(original, built):
    """按位置检查整个 .data，单独报告两个 Boost 类型的匿名命名空间编号。"""
    if original == built:
        return []
    ids = []
    allowed = set()
    for category in (b"generic", b"system"):
        prefix = b".?AV" + category + b"_error_category@?A0x"
        start = original.find(prefix)
        if start < 0 or original.count(prefix) != 1:
            raise ValueError("未找到唯一的 Boost 错误类别")
        start += len(prefix)
        expected, actual = original[start:start + 8], built[start:start + 8]
        if not re.fullmatch(b"[0-9a-f]{8}", actual):
            raise ValueError("Boost 匿名命名空间编号格式不符")
        allowed.update(range(start, start + 8))
        ids.append((category.decode(), expected.decode(), actual.decode()))
    if ids[0][2] != ids[1][2]:
        raise ValueError("两种 Boost 错误类别来自不同的匿名命名空间")
    if len(original) != len(built):
        raise ValueError(".data 长度不同")
    for offset, (a, b) in enumerate(zip(original, built)):
        if a != b and offset not in allowed:
            raise ValueError(f".data 在匿名编号之外另有差异，首处 +0x{offset:x}")
    return ids


def check_imports(data, pe):
    """同时核对查找表和实际 IAT，避免只按名字解析时漏掉槽内的差异。"""
    start, size = pe["dds"]["Import"]
    directory = rva_bytes(data, pe, start, size)
    if size != (len(pe["imports"]) + 1) * 20 or any(directory[-20:]):
        raise ValueError("导入描述符目录长度或终止项不符")
    for index, (dll, names) in enumerate(pe["imports"]):
        ilt, _, _, _, iat = struct.unpack_from("<5I", directory, 20 * index)
        length = 4 * (len(names) + 1)
        table = rva_bytes(data, pe, iat, length)
        if table != rva_bytes(data, pe, ilt, length) or any(table[-4:]):
            raise ValueError(f"{dll} 的 IAT 与查找表不符")


def check_relocations(data, pe):
    """限定本工程的 MSVC 10 输出格式。每页只在条数为奇数时追加一个零字。"""
    start, size = pe["dds"]["BaseReloc"]
    section = next(s for s in pe["sections"] if s["name"] == ".reloc")
    if start != section["va"] or not 0 < size <= section["vsz"] <= section["rsz"]:
        raise ValueError("基址重定位目录超出 .reloc")
    if any(section_bytes(data, pe, ".reloc")[size:]):
        raise ValueError(".reloc 目录之后存在非零数据")
    pages = {}
    previous = -4
    for page, words in relocation_blocks(data, pe):
        if page & 0xfff or (pages and page <= next(reversed(pages))):
            raise ValueError(f".reloc 页地址未对齐或未严格升序，0x{page:x}")
        if words and words[-1] == 0:
            words = words[:-1]
        if not words or any(word >> 12 != 3 for word in words):
            raise ValueError(f".reloc 页 0x{page:x} 为空或填充错误")
        pages[page] = len(words)
        for word in words:
            rva = page + (word & 0xfff)
            if rva < previous + 4:
                raise ValueError(f".reloc HIGHLOW 未升序或重叠，RVA 0x{rva:x}")
            rva_bytes(data, pe, rva, 4)
            previous = rva
    return pages


def relocation_estimate(pe):
    """按 VC10 x86 非增量链接的 .reloc 虚拟大小反推预留计数，仅供诊断。"""
    first, reloc = pe["sections"][0], pe["sections"][-1]
    if (pe["machine"] != 0x14c or pe["linker"] != "10.0" or pe["sec_align"] != 4096
            or reloc["name"] != ".reloc" or first["va"] % 4096 or reloc["va"] % 4096):
        return None
    pages = (reloc["va"] - first["va"]) // 4096
    size = reloc["vsz"]
    if pages <= 0 or size <= 0:
        return None
    # 每项 2 B，可能用到的每页另留 8 B 块头和至多一个 2 B 零字。
    # 预留计数比页数还小时，最多每项占一页。实际 HIGHLOW 独立解析。
    if size < 12 * pages:
        count, remainder = divmod(size, 12)
    else:
        count, remainder = divmod(size - 10 * pages, 2)
    return None if remainder else (pages, count)


def compare(original, built, original_boost=False):
    """只检查已经实证的约束，同时输出原始差异，绝不修改待测文件。"""
    ref, cur = parse_pe(original), parse_pe(built)
    for key in ("machine", "magic", "linker", "image_base", "entry_rva", "size_of_image",
                "size_of_headers", "subsystem", "dll_chars", "chars", "sec_align", "file_align",
                "rich_key", "rich_entries", "pdb_path", "imports", "iat_names", "exports"):
        if ref[key] != cur[key]:
            raise ValueError(f"PE 字段 {key} 不符")
    if [s["name"] for s in cur["sections"]] != [s["name"] for s in ref["sections"]]:
        raise ValueError("节名称或顺序不符")
    for a, b in zip(ref["sections"], cur["sections"]):
        name = a["name"]
        fields = {"va", "chars", "rptr", "rsz", "vsz"}
        if name == ".reloc":
            fields -= {"rsz", "vsz"}
        if name == ".rdata" and not original_boost:
            fields.remove("vsz")
        for key in sorted(fields):
            if a[key] != b[key]:
                raise ValueError(f"{name} 的 {key} 不符，0x{a[key]:x} / 0x{b[key]:x}")
        section_bytes(built, cur, name)
    last = cur["sections"][-1]
    if last["rptr"] + last["rsz"] != len(built):
        raise ValueError("文件末尾与最后一节边界不符")
    for key, (rva, size) in ref["dds"].items():
        new_rva, new_size = cur["dds"][key]
        if key == "BaseReloc":
            continue
        variable = not original_boost and key in ("Import", "LoadConfig")
        if size != new_size or (rva != new_rva and not variable):
            raise ValueError(f"数据目录 {key} 不符")
        if new_size:
            rva_bytes(built, cur, new_rva, new_size)

    check_imports(built, cur)
    if original_boost:
        # 当前 MAP 中 .idata$2 至 .idata$6 占据只读节末尾，.idata$5 单独位于节首。
        rdata = next(s for s in ref["sections"] if s["name"] == ".rdata")
        start = ref["dds"]["Import"][0]
        for rva, size in (ref["dds"]["IAT"], (start, rdata["va"] + rdata["vsz"] - start)):
            if rva_bytes(original, ref, rva, size) != rva_bytes(built, cur, rva, size):
                raise ValueError("导入区原始字节不符")
    resources = list(iter_resources(original))
    if list(iter_resources(built)) != resources:
        raise ValueError("资源树、语言或资源内容不符")
    if section_bytes(original, ref, ".rsrc") != section_bytes(built, cur, ".rsrc"):
        raise ValueError(".rsrc 原始字节不符")
    ids = check_data(section_bytes(original, ref, ".data"), section_bytes(built, cur, ".data"))
    expected = set(ref["rtti"])
    for category, old, new in ids:
        expected.remove(f".?AV{category}_error_category@?A0x{old}@@")
        expected.add(f".?AV{category}_error_category@?A0x{new}@@")
    if expected != set(cur["rtti"]):
        raise ValueError("RTTI 类型名不符")
    old_pages = check_relocations(original, ref)
    new_pages = check_relocations(built, cur)
    count = sum(new_pages.values())
    if count != sum(old_pages.values()):
        raise ValueError(f"HIGHLOW 重定位数量不符，当前 {count}")

    print(f"入口 RVA 0x{cur['entry_rva']:x}，Rich Header {len(cur['rich_entries'])} 项及键值一致，"
          f"导入顺序和 IAT 槽位 {len(cur['iat_names'])} 项一致")
    print(f"资源 {len(resources)} 项及整个 .rsrc 一致，"
          f"RTTI 名称原样相同 {len(set(ref['rtti']) & set(cur['rtti']))}/{len(ref['rtti'])}")
    for category, old, new in ids:
        print(f"  Boost {category}_error_category 的匿名编号 {old} / {new}")
    print(f"HIGHLOW 各 {count:,} 项，重定位目录长度 "
          f"0x{ref['dds']['BaseReloc'][1]:x} / 0x{cur['dds']['BaseReloc'][1]:x}")
    changed = sum(old_pages.get(page) != new_pages.get(page) for page in old_pages.keys() | new_pages.keys())
    padding = [sum(n % 2 for n in pages.values()) for pages in (old_pages, new_pages)]
    print(f"  页数 {len(old_pages)} / {len(new_pages)}，其中 {changed} 页条数不同，"
          f"页尾填充 {padding[0]} / {padding[1]} 个 2 B 零字")
    old_estimate, new_estimate = relocation_estimate(ref), relocation_estimate(cur)
    if old_estimate and new_estimate:
        print(f"  VC10 预留估算（首节至 .reloc 前共 {old_estimate[0]} / {new_estimate[0]} 页）"
              f"原版 {old_estimate[1]:,} 项，重建 {new_estimate[1]:,} 项，"
              f"重建减原版 {new_estimate[1] - old_estimate[1]:+,} 项")
    for pe in (ref, cur):
        reloc = pe["sections"][-1]
        print(f"  .reloc 目录 {pe['dds']['BaseReloc'][1]:,} B"
              f" + 节内留白 {reloc['vsz'] - pe['dds']['BaseReloc'][1]:,} B"
              f" + 文件对齐 {reloc['rsz'] - reloc['vsz']:,} B = {reloc['rsz']:,} B")
    for name in (".text", ".rdata", ".data", ".rsrc", ".reloc"):
        a, b = section_bytes(original, ref, name), section_bytes(built, cur, name)
        same = sum(x == y for x, y in zip(a, b))
        print(f"  {name:7} 同位相同 {same:7,}/{max(len(a), len(b)):7,} B")
    print(f"PE 特征检查通过。文件大小 {len(original):,} / {len(built):,} B，"
          + ("全文件一致。" if original == built else "全文件仍有差异。"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-boost-path", action="store_true", help="追加核对只读节大小、目录位置和原始导入区")
    parser.add_argument("--exe", type=Path, default=Path(ROOT) / "build/ConfigTool.exe")
    args = parser.parse_args()
    target = load_config()["target"]["config_tool"]
    try:
        original = read_original(Path(ROOT) / target["original_exe"], target)
        if original != read_original(Path(ROOT) / target["original_exe_10"], target):
            raise ValueError("两版原件不同")
        print("已核对 1.0 和 1.1 原件的大小、SHA-256 和全部字节。")
        compare(original, args.exe.read_bytes(), args.original_boost_path)
    except (OSError, ValueError, struct.error) as exc:
        print(f"PE 特征检查失败，{exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
