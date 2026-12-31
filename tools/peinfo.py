#!/usr/bin/env python3
"""PE 文件结构与 Rich Header / RTTI 体检工具。

用法：
    python tools/peinfo.py <目标EXE路径>
"""

import datetime
import re
import struct
import sys


def rva_bytes(data, pe, rva, size):
    """只读取同一节内确实写入文件的字节，拒绝越过节边界或进入未初始化区域。"""
    for section in pe["sections"]:
        delta = rva - section["va"]
        if 0 <= delta and 0 <= size and delta + size <= section["rsz"]:
            start = section["rptr"] + delta
            if start + size <= len(data):
                return data[start:start + size]
    raise ValueError(f"RVA 0x{rva:x} 的 {size} 字节未完整映射到文件")


def relocation_blocks(data, pe):
    """按文件顺序读取 x86 重定位页，保留 ABSOLUTE 项供调用方判断填充。"""
    rva, size = pe["dds"]["BaseReloc"]
    if not rva and not size:
        return
    buf = rva_bytes(data, pe, rva, size)
    offset = 0
    while offset < size:
        if offset + 8 > size:
            raise ValueError("重定位块头不完整")
        page, length = struct.unpack_from("<II", buf, offset)
        if length < 8 or length % 4 or offset + length > size:
            raise ValueError(f"重定位块长度无效，偏移 0x{offset:x}")
        words = struct.unpack_from(f"<{(length - 8) // 2}H", buf, offset + 8)
        if any(word >> 12 not in (0, 3) for word in words):
            raise ValueError(f"重定位页 0x{page:x} 存在不支持的 x86 重定位类型")
        yield page, words
        offset += length


def highlow_rvas(data, pe):
    """读取 x86 基址重定位目录，返回每个 HIGHLOW 字段的起始 RVA。"""
    return [page + (word & 0xfff) for page, words in relocation_blocks(data, pe)
            for word in words if word >> 12 == 3]


def parse_pe(data: bytes) -> dict:
    """解析 32 位 PE 文件的核心头信息、节表、Rich Header、导入表、导出表与 Debug 信息。"""
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew : e_lfanew + 4] != b"PE\x00\x00":
        raise ValueError("不是有效的 PE 文件")

    # 解析 Rich Header
    rich_key = None
    rich_entries = []
    rich_pos = data.find(b"Rich", 0x40, e_lfanew)
    if rich_pos != -1:
        rich_key = struct.unpack_from("<I", data, rich_pos + 4)[0]
        dans_enc = struct.pack("<I", 0x536E6144 ^ rich_key)
        dans_pos = data.find(dans_enc, 0x40, rich_pos)
        if dans_pos != -1:
            for off in range(dans_pos + 16, rich_pos, 8):
                comp_id, count = struct.unpack_from("<II", data, off)
                comp_id ^= rich_key
                count ^= rich_key
                rich_entries.append((comp_id >> 16, comp_id & 0xFFFF, count))

    # COFF 头
    machine, num_sec, timestamp, _, _, opt_size, chars = struct.unpack_from(
        "<HHIIIHH", data, e_lfanew + 4
    )
    opt_off = e_lfanew + 24
    (
        magic,
        maj_lnk,
        min_lnk,
        _sz_code,
        _sz_init,
        _sz_uninit,
        entry_rva,
        _base_code,
    ) = struct.unpack_from("<HBBIIIII", data, opt_off)
    (
        _base_data,
        img_base,
        sec_align,
        file_align,
    ) = struct.unpack_from("<IIII", data, opt_off + 24)
    (
        _maj_os,
        _min_os,
        _maj_img,
        _min_img,
        _maj_sub,
        _min_sub,
        _win32v,
        sz_img,
        sz_hdr,
        checksum,
        subsys,
        dll_chars,
    ) = struct.unpack_from("<HHHHHHIIIIHH", data, opt_off + 40)

    dd_names = [
        "Export",
        "Import",
        "Resource",
        "Exception",
        "Security",
        "BaseReloc",
        "Debug",
        "Architecture",
        "GlobalPtr",
        "TLS",
        "LoadConfig",
        "BoundImport",
        "IAT",
        "DelayImport",
        "CLR",
        "Reserved",
    ]
    dds = {}
    for i, name in enumerate(dd_names):
        rva, sz = struct.unpack_from("<II", data, opt_off + 96 + i * 8)
        dds[name] = (rva, sz)

    sec_off = opt_off + opt_size
    sections = []
    for i in range(num_sec):
        o = sec_off + i * 40
        sec_name = data[o : o + 8].rstrip(b"\x00").decode("latin1")
        vsz, va, rsz, rptr, _, _, _, _, schars = struct.unpack_from(
            "<IIIIIIHHI", data, o + 8
        )
        sections.append(
            {
                "name": sec_name,
                "va": va,
                "vsz": vsz,
                "rptr": rptr,
                "rsz": rsz,
                "chars": schars,
            }
        )

    def rva2off(rva: int):
        for s in sections:
            span = max(s["vsz"], s["rsz"])
            if s["va"] <= rva < s["va"] + span:
                off = s["rptr"] + (rva - s["va"])
                if off < len(data):
                    return off
        return None

    # PDB 路径
    pdb_path = None
    dbg_rva, dbg_sz = dds["Debug"]
    if dbg_rva and dbg_sz >= 28:
        off = rva2off(dbg_rva)
        if off is not None:
            for i in range(dbg_sz // 28):
                _, _, _, _, typ, sz_d, _, ptr_raw = struct.unpack_from(
                    "<IIHHIIII", data, off + i * 28
                )
                if typ == 2 and ptr_raw and sz_d > 24:
                    cv = data[ptr_raw : ptr_raw + sz_d]
                    if cv[:4] == b"RSDS":
                        pdb_path = cv[24:].split(b"\x00", 1)[0].decode("latin1", "replace")

    # 导入表
    imports = []
    iat_names = {}
    imp_rva, _ = dds["Import"]
    if imp_rva:
        off = rva2off(imp_rva)
        while off is not None and off + 20 <= len(data):
            ilt, _ts, _fc, name_rva, iat = struct.unpack_from("<IIIII", data, off)
            if not any((ilt, _ts, _fc, name_rva, iat)):
                break
            noff = rva2off(name_rva)
            dll = data[noff : data.find(b"\x00", noff)].decode("latin1")
            toff = rva2off(ilt or iat)
            funcs = []
            while toff is not None and toff + 4 <= len(data):
                val = struct.unpack_from("<I", data, toff)[0]
                if val == 0:
                    break
                if val & 0x80000000:
                    funcs.append(f"#{val & 0xFFFF}")
                else:
                    foff = rva2off(val)
                    fname = data[foff + 2 : data.find(b"\x00", foff + 2)].decode("latin1")
                    funcs.append(fname)
                toff += 4
            imports.append((dll, funcs))
            for index, func in enumerate(funcs):
                iat_names[img_base + iat + 4 * index] = f"{dll}!{func}"
            off += 20

    # 导出表
    exports = []
    exp_rva, _ = dds["Export"]
    if exp_rva:
        off = rva2off(exp_rva)
        if off is not None:
            (
                _,
                _,
                _,
                _,
                _name_rva,
                _ord_base,
                _num_funcs,
                num_names,
                addr_funcs,
                addr_names,
                addr_ords,
            ) = struct.unpack_from("<IIHHIIIIIII", data, off)
            fo = rva2off(addr_funcs)
            no = rva2off(addr_names)
            oo = rva2off(addr_ords)
            for i in range(num_names):
                nrva = struct.unpack_from("<I", data, no + i * 4)[0]
                oidx = struct.unpack_from("<H", data, oo + i * 2)[0]
                frva = struct.unpack_from("<I", data, fo + oidx * 4)[0]
                so = rva2off(nrva)
                sname = data[so : data.find(b"\x00", so)].decode("latin1")
                exports.append((img_base + frva, sname))

    rtti = sorted(set(m.decode("latin1") for m in re.findall(rb"\.\?A[VU][A-Za-z0-9_@?$]+", data)))

    return {
        "size": len(data),
        "machine": machine,
        "magic": magic,
        "linker": f"{maj_lnk}.{min_lnk}",
        "timestamp": timestamp,
        "image_base": img_base,
        "entry_rva": entry_rva,
        "size_of_image": sz_img,
        "size_of_headers": sz_hdr,
        "checksum": checksum,
        "subsystem": subsys,
        "dll_chars": dll_chars,
        "chars": chars,
        "sec_align": sec_align,
        "file_align": file_align,
        "rich_key": rich_key,
        "rich_entries": rich_entries,
        "dds": dds,
        "sections": sections,
        "pdb_path": pdb_path,
        "imports": imports,
        "iat_names": iat_names,
        "exports": exports,
        "rtti": rtti,
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python tools/peinfo.py <exe路径>")
        return 1
    path = sys.argv[1]
    data = open(path, "rb").read()
    info = parse_pe(data)
    dt = datetime.datetime.fromtimestamp(info["timestamp"], datetime.timezone.utc)
    print(f"文件: {path} ({info['size']} 字节)")
    print(
        f"Machine: 0x{info['machine']:x} | Linker: {info['linker']} | "
        f"Timestamp: 0x{info['timestamp']:08x} ({dt})"
    )
    print(
        f"ImageBase: 0x{info['image_base']:08x} | EntryPoint: 0x{info['image_base'] + info['entry_rva']:08x} | "
        f"Subsys: {info['subsystem']} | DllChars: 0x{info['dll_chars']:04x}"
    )
    if info["pdb_path"]:
        print(f"PDB: {info['pdb_path']}")
    if info["rich_entries"]:
        print(f"\nRich Header (key=0x{info['rich_key']:08x}):")
        for pid, build, count in info["rich_entries"]:
            print(f"  ProdID={pid:3d} (0x{pid:04x}) Build={build:5d} Count={count}")
    print("\n节表:")
    for s in info["sections"]:
        print(
            f"  {s['name']:8s} VA=0x{info['image_base'] + s['va']:08x} "
            f"VSz=0x{s['vsz']:08x} RawPtr=0x{s['rptr']:08x} RawSz=0x{s['rsz']:08x} Chars=0x{s['chars']:08x}"
        )
    print(f"\n导入表 ({len(info['imports'])} 个 DLL):")
    for dll, funcs in info["imports"]:
        preview = ", ".join(funcs[:10]) + (" ..." if len(funcs) > 10 else "")
        print(f"  {dll} ({len(funcs)}): {preview}")
    if info["exports"]:
        print(f"\n导出表 ({len(info['exports'])} 个符号):")
        for va, name in info["exports"][:10]:
            print(f"  0x{va:08x}: {name}")
        if len(info["exports"]) > 10:
            print(f"  ... ({len(info['exports']) - 10} more)")
    print(f"\nRTTI TypeDescriptors: {len(info['rtti'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
