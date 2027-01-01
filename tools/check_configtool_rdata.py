"""按全代码段的地址对应关系检查 ConfigTool 只读节，不改写任何待测字节。"""

import re
import struct

from check_configtool_runtime import addresses, check_code_offsets, exception_tables, link_table, offsets


def throw_tables(image, va, count):
    """MSVC x86 ThrowInfo → CatchableTypeArray → CatchableType，类型允许共享。"""
    table = image.integer(va + 12)
    if not 0 < count <= 1024 or image.integer(table) != count:
        raise ValueError(f"0x{va:08x} 的可捕获类型数与 MAP 不符")
    records = [(va, 16), (table, 4 + 4 * count)]
    for i in range(count):
        records.append((image.integer(table + 4 + 4 * i), 28))
    return records


def gaps(records, start, end):
    """拒绝越界或重叠的记录。共享同一张表时只计一次。"""
    cursor = start
    for va, size in sorted(set(records)):
        if va < cursor or size <= 0 or va + size > end:
            raise ValueError(f"0x{va:08x} 的异常记录重叠或越界")
        if va > cursor:
            yield cursor, va - cursor
        cursor = va + size
    if cursor < end:
        yield cursor, end - cursor


def xdata(original, built, pairs, symbols, start, end):
    """由处理器和抛出点确定两侧记录位置，剩余 SEH 作用域表等仍须同址逐项核对。"""
    records = set()
    functions = throws = 0
    for x, y in list(pairs.forward.items()):
        if not start <= x < end:
            continue
        a, b = exception_tables(original, y), exception_tables(built, x)
        if a or b:
            functions += 1
            records.update(zip(b, a, strict=True))
    for x, name in symbols:
        match = re.match(r"__TI(\d+)\?", name)
        if not match:
            continue
        if x not in pairs.forward:
            raise ValueError(f"抛出信息 {name} 缺少已验证的代码引用")
        count = int(match[1])
        a = throw_tables(original, pairs.forward[x], count)
        b = throw_tables(built, x, count)
        records.update(zip(b, a, strict=True))
        throws += 1

    left = list(gaps((a for _, a in records), start, end))
    right = list(gaps((b for b, _ in records), start, end))
    if left != right:
        raise ValueError("两侧异常记录之间的区间位置不符")
    records.update((span, span) for span in left)
    for (x, length), (y, other) in sorted(records):
        if length != other:
            raise ValueError(f"0x{x:08x} 的异常记录长度不同")
        pairs.add(x, y)
    if sum(b[1] for b, _ in records) != end - start:
        raise ValueError("异常区间未完整覆盖")
    return records, functions, throws


def handlers(image, va, count):
    """SafeSEH 存放已排序的 RVA，不是普通 HIGHLOW 指针。"""
    if count <= 0:
        raise ValueError("SafeSEH 为空")
    entries = struct.unpack(f"<{count}I", image.read(va, count * 4))
    if sorted(set(entries)) != list(entries):
        raise ValueError("SafeSEH 未严格升序排列")
    return {image.pe["image_base"] + rva for rva in entries}


def check_handlers(original, built, pairs, va, count):
    a, b = handlers(original, va, count), handlers(built, va, count)
    if {pairs.forward.get(x) for x in b} != a:
        raise ValueError("SafeSEH 处理器与代码区间不符")


def layout(image):
    base = image.pe["image_base"]
    section = next(s for s in image.pe["sections"] if s["name"] == ".rdata")
    lo, hi = image.bounds(".rdata")
    dbg, size = image.pe["dds"]["Debug"]
    dbg += base
    if size != 28 or image.integer(dbg + 12) != 2 or image.integer(dbg + 4) != image.pe["timestamp"]:
        raise ValueError("调试目录类型、大小或构建时间不符")
    rsds = base + image.integer(dbg + 20)
    if image.read(rsds, 4) != b"RSDS" or image.integer(dbg + 16) < 24:
        raise ValueError("CodeView 记录不符")
    config = base + image.pe["dds"]["LoadConfig"][0]
    seh, count = struct.unpack("<II", image.read(config + 64, 8))
    # 本工程 MAP 的 .rdata$sxdata 后依次为四个 .rtc 哨兵、.xdata$x 和 .idata$2。
    start = seh + 4 * count + 16
    end = base + image.pe["dds"]["Import"][0]
    if not lo <= dbg < dbg + 28 <= rsds < rsds + 24 <= seh < start < end < hi <= lo + section["rsz"]:
        raise ValueError("只读节区间无效")
    return lo, dbg, rsds, seh, count, start, end, hi, lo + section["rsz"]


def check_targets(pairs, code_bounds, ranges, records, zero_records=()):
    """防止未命名的常量、表项或成员被错误地指向另一块数据。"""
    check_code_offsets(pairs, code_bounds, ranges)
    mapped = {x + off: y + off for (x, size), (y, _) in (*records, *zero_records) for off in range(size)}
    old_records = set(mapped.values())
    for x, y in pairs.forward.items():
        if x in mapped or y in old_records:
            if mapped.get(x) != y:
                raise ValueError(f"记录内部引用 0x{x:08x} / 0x{y:08x} 偏移不同")
            continue
        if x == y or code_bounds[0] <= x < code_bounds[1]:
            continue
        raise ValueError(f"非代码目标 0x{x:08x} / 0x{y:08x} 缺少对应记录")


def check_all_relocations(original, built, pairs, ranges, readonly):
    """逐项核对字段所在区间、区间内偏移和指针值。两个方向都不允许遗漏或重复。"""
    old_relocs, new_relocs = addresses(original), addresses(built)
    for relocs in (old_relocs, new_relocs):
        if any(a + 4 > b for a, b in zip(relocs, relocs[1:])):
            raise ValueError("存在重叠的 HIGHLOW 指针")

    # 每块的尾部 CC 可随排列变化。跳转表和表前对齐仍属于代码块。
    def code_sizes(image, starts):
        starts = sorted(starts)
        sizes = {}
        for start, end in zip(starts, starts[1:] + [image.bounds(".text")[1]]):
            block = image.read(start, end - start)
            sizes[start] = len(block.rstrip(b"\xcc") or block)
        return sizes

    old_sizes = code_sizes(original, ranges.values())
    new_sizes = code_sizes(built, ranges)
    code = []
    for x, y in ranges.items():
        if new_sizes[x] != old_sizes[y]:
            raise ValueError(f"代码区间 0x{x:08x} 的长度不同")
        code.append((x, y, new_sizes[x]))
    lo, hi = built.bounds(".data")
    if original.bounds(".data") != (lo, hi):
        raise ValueError(".data 文件范围不同")

    seen_old, seen_new = set(), set()
    counts = {}
    for name, spans in ((".text", code), (".rdata", readonly), (".data", [(lo, lo, hi - lo)])):
        total = moved = changed = 0
        for x, y, size in spans:
            fields = offsets(new_relocs, x, size)
            expected = offsets(old_relocs, y, size)
            if expected != fields:
                # 区间可以整体移动，按相对偏移找出首个仅出现于一侧的字段。
                first = min(set(expected) ^ set(fields))
                side = "原版" if first in expected else "重建"
                raise ValueError(
                    f"{name} 区间 0x{x:08x} 的重定位位置不同，首处偏移 +0x{first:x} "
                    f"仅{side}有 HIGHLOW（原版 0x{y + first:08x}，重建 0x{x + first:08x}）"
                )
            for i in fields:
                if x + i in seen_new or y + i in seen_old:
                    raise ValueError(f"{name} 区间重复覆盖重定位 0x{x + i:08x}")
                seen_new.add(x + i)
                seen_old.add(y + i)
                a, b = built.integer(x + i), original.integer(y + i)
                pairs.add(a, b)
                total += 1
                moved += x != y
                changed += a != b
        counts[name] = total, moved, changed
    if seen_old != set(old_relocs) or seen_new != set(new_relocs):
        raise ValueError("存在未归入已核验区间的 HIGHLOW 指针")
    return counts


def check_rdata(original, built, pairs, ranges, symbols, zero_records=()):
    plan = layout(original)
    if layout(built) != plan:
        raise ValueError("只读节位置不同，请先使用 --original-boost-path 构建")
    lo, dbg, rsds, seh, count, start, end, _, hi = plan
    check_handlers(original, built, pairs, seh, count)
    records, functions, throws = xdata(original, built, pairs, symbols, start, end)
    # 仅放行已核验的调试时间戳、PDB GUID 和 age。SafeSEH 单独检查。
    # 以下未覆盖的范围一旦含有 HIGHLOW，全目录校验将拒绝它。
    fixed = [(lo, dbg + 4), (dbg + 8, rsds + 4), (rsds + 24, seh),
             (seh + 4 * count, start), (end, hi)]
    spans = [(a, a, b - a) for a, b in fixed if b > a]
    spans.extend((x, y, n) for (x, n), (y, _) in sorted(records))
    counts = check_all_relocations(original, built, pairs, ranges, spans)
    for x, y, n in spans:
        link_table(original, built, pairs, y, x, n)
    check_targets(pairs, built.bounds(".text"), ranges, records, zero_records)
    total, _, moved = counts[".rdata"]
    print(f"SafeSEH {count} 个入口、{functions} 份 FuncInfo、{throws} 份 ThrowInfo 通过，"
          f"异常区间共 {end - start:,} B")
    print(f"只读节 {hi - lo:,} B 结构检查通过，核对 {total:,} 处 HIGHLOW，其中 {moved} 处目标地址变化。"
          "允许异常记录换位及 24 B 调试元数据变化。")
    print(f"全目录逐项核对 {sum(n for n, _, _ in counts.values()):,} 处 HIGHLOW，"
          "允许字段随所属区间移动，目标须符合地址对应关系。")
    for name, (n, moved, changed) in counts.items():
        print(f"  {name:7} 共 {n:5,} 处，字段位置变化 {moved:5,} 处，目标地址变化 {changed:5,} 处")
