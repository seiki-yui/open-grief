#!/usr/bin/env python3
"""PE 资源段（.rsrc）提取与 .res 生成工具（自包含，无外部依赖）。

参考了 reference/th06/tools/rsrc.py 的 .res 二进制格式思路，
并支持列出资源树与解析 RT_DIALOG 对话框模板详情。

用法：
    python tools/rsrc.py <输入EXE> <输出.res>
    python tools/rsrc.py --list <输入EXE>
    python tools/rsrc.py --dialogs <输入EXE> [输出.txt]
"""

import struct
import sys

RESOURCE_DIRECTORY = 2
RT_NAMES = {
    1: "RT_CURSOR",
    2: "RT_BITMAP",
    3: "RT_ICON",
    4: "RT_MENU",
    5: "RT_DIALOG",
    6: "RT_STRING",
    7: "RT_FONTDIR",
    8: "RT_FONT",
    9: "RT_ACCELERATOR",
    10: "RT_RCDATA",
    11: "RT_MESSAGETABLE",
    12: "RT_GROUP_CURSOR",
    14: "RT_GROUP_ICON",
    16: "RT_VERSION",
    24: "RT_MANIFEST",
}


def iter_resources(data: bytes):
    """遍历 PE 的 .rsrc 树，产出 (type, name, lang, raw_bytes)。"""
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    num_sec = struct.unpack_from("<H", data, e_lfanew + 6)[0]
    opt_size = struct.unpack_from("<H", data, e_lfanew + 20)[0]
    opt_off = e_lfanew + 24
    rsrc_rva, rsrc_size = struct.unpack_from("<II", data, opt_off + 96 + 8 * RESOURCE_DIRECTORY)
    if not rsrc_size:
        return

    sec_off = opt_off + opt_size
    sections = []
    for i in range(num_sec):
        vsz, va, rsz, rptr = struct.unpack_from("<IIII", data, sec_off + i * 40 + 8)
        sections.append((va, vsz, rptr, rsz))

    def rva2off(rva: int) -> int:
        for va, vsz, rptr, rsz in sections:
            if va <= rva < va + max(vsz, rsz):
                return rptr + (rva - va)
        raise ValueError(f"无法映射 RVA 0x{rva:x}")

    base_off = rva2off(rsrc_rva)
    tree = data[base_off : base_off + rsrc_size]

    def read_entries(off: int):
        named, ids = struct.unpack_from("<HH", tree, off + 12)
        for i in range(named + ids):
            key, ptr = struct.unpack_from("<II", tree, off + 16 + 8 * i)
            if key & 0x80000000:
                at = key & 0x7FFFFFFF
                n = struct.unpack_from("<H", tree, at)[0]
                key = tree[at + 2 : at + 2 + 2 * n].decode("utf-16le")
            yield key, ptr

    for typ, p1 in read_entries(0):
        for name, p2 in read_entries(p1 & 0x7FFFFFFF):
            for lang, p3 in read_entries(p2 & 0x7FFFFFFF):
                data_rva, data_size = struct.unpack_from("<II", tree, p3)
                d_off = rva2off(data_rva)
                yield typ, name, lang, data[d_off : d_off + data_size]


def _id_or_name(key) -> bytes:
    if isinstance(key, int):
        return struct.pack("<HH", 0xFFFF, key)
    return (key + "\0").encode("utf-16le")


def _pad4(b: bytes) -> bytes:
    rem = len(b) % 4
    return b if rem == 0 else b + b"\x00" * (4 - rem)


def write_res(out_path: str, items) -> None:
    """将资源条目写为标准 32 位 .res 文件，供 cvtres/link 使用。"""
    out = bytearray(
        struct.pack("<II", 0, 32) + _id_or_name(0) + _id_or_name(0) + bytes(16)
    )
    for typ, name, lang, raw in items:
        head = _pad4(_id_or_name(typ) + _id_or_name(name))
        head += struct.pack("<IHHII", 0, 0x1030, lang, 0, 0)
        out += struct.pack("<II", len(raw), 8 + len(head)) + head + _pad4(raw)
    with open(out_path, "wb") as f:
        f.write(out)


def _read_u16z(buf: bytes, off: int):
    end = off
    while end + 2 <= len(buf):
        val = struct.unpack_from("<H", buf, end)[0]
        if val == 0:
            return buf[off:end].decode("utf-16le", "replace"), end + 2
        end += 2
    return buf[off:].decode("utf-16le", "replace"), len(buf)


def _read_sz_or_ord(buf: bytes, off: int):
    if off + 2 > len(buf):
        return "", off
    first = struct.unpack_from("<H", buf, off)[0]
    if first == 0x0000:
        return "", off + 2
    if first == 0xFFFF:
        val = struct.unpack_from("<H", buf, off + 2)[0]
        return f"#{val}", off + 4
    return _read_u16z(buf, off)


def parse_dialog(raw: bytes) -> str:
    """解析标准 DLGTEMPLATE 或 DLGTEMPLATEEX，返回可读文本描述。"""
    sig_ver, sig = struct.unpack_from("<HH", raw, 0)
    lines = []
    if sig == 0xFFFF and sig_ver == 1:
        # DLGTEMPLATEEX
        _help_id, ex_style, style, count, x, y, cx, cy = struct.unpack_from("<IIIHHHHH", raw, 4)
        off = 26
        menu, off = _read_sz_or_ord(raw, off)
        cls, off = _read_sz_or_ord(raw, off)
        title, off = _read_u16z(raw, off)
        font_info = ""
        if style & 0x40:  # DS_SETFONT
            pt, weight, italic, charset = struct.unpack_from("<HHBB", raw, off)
            off += 6
            fname, off = _read_u16z(raw, off)
            font_info = f" font='{fname}' {pt}pt"
        lines.append(
            f"  [DLGTEMPLATEEX] title={title!r} style=0x{style:08x} exStyle=0x{ex_style:08x} "
            f"pos=({x},{y}) size=({cx},{cy}) items={count}{font_info}"
        )
        for _ in range(count):
            off = (off + 3) & ~3
            _h, ces, cs, ix, iy, icx, icy, cid = struct.unpack_from("<IIIhhhhI", raw, off)
            off += 24
            ccls, off = _read_sz_or_ord(raw, off)
            ctitle, off = _read_sz_or_ord(raw, off)
            extra_len = struct.unpack_from("<H", raw, off)[0]
            off += 2 + extra_len
            cls_map = {
                "#128": "Button",
                "#129": "Edit",
                "#130": "Static",
                "#131": "ListBox",
                "#132": "ScrollBar",
                "#133": "ComboBox",
            }
            lines.append(
                f"    id={cid:5d} (0x{cid & 0xFFFFFFFF:04x}) class={cls_map.get(ccls, ccls):18s} "
                f"pos=({ix:3d},{iy:3d}) size=({icx:3d},{icy:3d}) style=0x{cs:08x} text={ctitle!r}"
            )
    else:
        # 标准 DLGTEMPLATE
        style, ex_style, count, x, y, cx, cy = struct.unpack_from("<IIHHHHH", raw, 0)
        off = 18
        menu, off = _read_sz_or_ord(raw, off)
        cls, off = _read_sz_or_ord(raw, off)
        title, off = _read_u16z(raw, off)
        font_info = ""
        if style & 0x40:  # DS_SETFONT
            pt = struct.unpack_from("<H", raw, off)[0]
            off += 2
            fname, off = _read_u16z(raw, off)
            font_info = f" font='{fname}' {pt}pt"
        lines.append(
            f"  [DLGTEMPLATE] title={title!r} style=0x{style:08x} exStyle=0x{ex_style:08x} "
            f"pos=({x},{y}) size=({cx},{cy}) items={count}{font_info}"
        )
        for _ in range(count):
            off = (off + 3) & ~3
            cs, ces, ix, iy, icx, icy, cid = struct.unpack_from("<IIhhhhH", raw, off)
            off += 18
            ccls, off = _read_sz_or_ord(raw, off)
            ctitle, off = _read_sz_or_ord(raw, off)
            extra_len = struct.unpack_from("<H", raw, off)[0]
            off += 2 + extra_len
            cls_map = {
                "#128": "Button",
                "#129": "Edit",
                "#130": "Static",
                "#131": "ListBox",
                "#132": "ScrollBar",
                "#133": "ComboBox",
            }
            lines.append(
                f"    id={cid:5d} (0x{cid:04x}) class={cls_map.get(ccls, ccls):18s} "
                f"pos=({ix:3d},{iy:3d}) size=({icx:3d},{icy:3d}) style=0x{cs:08x} text={ctitle!r}"
            )
    return "\n".join(lines)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__.strip())
        return 1

    if sys.argv[1] == "--list":
        data = open(sys.argv[2], "rb").read()
        items = list(iter_resources(data))
        print(f"资源总数: {len(items)}")
        for typ, name, lang, raw in items:
            tname = RT_NAMES.get(typ, str(typ)) if isinstance(typ, int) else typ
            print(f"  {tname:16s} name={str(name):16s} lang=0x{lang:04x} size={len(raw)} 字节")
        return 0

    if sys.argv[1] == "--dialogs":
        data = open(sys.argv[2], "rb").read()
        chunks = []
        for typ, name, lang, raw in iter_resources(data):
            if typ == 5:
                chunks.append(f"Dialog ID={name} lang=0x{lang:04x} ({len(raw)} 字节)\n" + parse_dialog(raw))
        text = "\n\n".join(chunks) + "\n"
        if len(sys.argv) >= 4:
            with open(sys.argv[3], "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            print(f"已导出 {len(chunks)} 个对话框至 {sys.argv[3]}")
        else:
            print(text)
        return 0

    if sys.argv[1] == "--extract-manifest":
        if len(sys.argv) < 4:
            print("用法: python tools/rsrc.py --extract-manifest <输入EXE> <输出.manifest>")
            return 1
        data = open(sys.argv[2], "rb").read()
        for typ, name, _lang, raw in iter_resources(data):
            if typ == 24:
                with open(sys.argv[3], "wb") as f:
                    f.write(raw)
                print(f"已导出 RT_MANIFEST (name={name}, {len(raw)} 字节) 至 {sys.argv[3]}")
                return 0
        print("错误: 未找到 RT_MANIFEST 资源")
        return 1

    no_manifest = "--no-manifest" in sys.argv[1:]
    pos_args = [a for a in sys.argv[1:] if a != "--no-manifest"]
    if len(pos_args) < 2:
        print(__doc__.strip())
        return 1
    data = open(pos_args[0], "rb").read()
    items = [it for it in iter_resources(data) if not (no_manifest and it[0] == 24)]
    write_res(pos_args[1], items)
    print(f"已写出 {len(items)} 个资源至 {pos_args[1]}" + (" (不含 RT_MANIFEST)" if no_manifest else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
