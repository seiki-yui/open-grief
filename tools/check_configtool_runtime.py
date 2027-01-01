"""补充 check_ltcg.py --full-text 的静态库和异常处理区检查。

由重建 MAP 划分区间，在原件中找出所有满足相同字节、相同地址字段位置的候选。
只接受由实际引用和不重叠条件唯一确定的结果。全程只读，不输出重排的程序。
"""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
import struct

import match_report as mr
from peinfo import highlow_rvas


class AddressPairs:
    """重建地址和原版地址必须一一对应，同一地址的所有别名共用一项。"""

    def __init__(self):
        self.forward = {}
        self.reverse = {}

    def accepts(self, new, old):
        return self.forward.get(new, old) == old and self.reverse.get(old, new) == new

    def add(self, new, old):
        if not self.accepts(new, old):
            raise ValueError(f"地址对应冲突，重建 0x{new:08x} / 原版 0x{old:08x}")
        self.forward[new] = old
        self.reverse[old] = new


@dataclass
class Interval:
    name: str
    body: bytes
    absolute: tuple
    targets: dict
    candidates: dict


def addresses(image):
    return sorted(image.pe["image_base"] + v for v in highlow_rvas(image.data, image.pe))


def offsets(addresses, start, size):
    i = bisect_left(addresses, start)
    j = bisect_left(addresses, start + size)
    if (i and addresses[i - 1] + 4 > start) or (j > i and addresses[j - 1] + 4 > start + size):
        raise ValueError(f"0x{start:08x} 的区间边界截断了重定位")
    return tuple(v - start for v in addresses[i:j])


def operands(image, va, body, absolute):
    """若含内嵌跳转表，只在表前解码直接调用。表及其后的非重定位字节照原样比较。"""
    pointers = {off: struct.unpack_from("<I", body, off)[0] for off in absolute}
    end = va + len(body)
    local = {i for i, v in pointers.items() if va <= v < end}
    cut = min((i for i in local if i + 4 in local and i + 8 in local), default=len(body))
    decoded = mr.address_operands(body[:cut], va, image.pe["image_base"], image.relocs)
    for i, target in decoded.items():
        if i not in pointers and not va <= target < end:
            pointers[i] = target
    return pointers


def literals(body, targets):
    """按长度降序返回全部固定字节串，最长一段仅用于加速搜索。"""
    chunks = []
    pos = 0
    for off in sorted(targets):
        if not pos <= off <= len(body) - 4:
            raise ValueError("地址字段重叠或越过区间末尾")
        if pos < off:
            chunks.append((pos, body[pos:off]))
        pos = off + 4
    if pos < len(body):
        chunks.append((pos, body[pos:]))
    if not chunks:
        raise ValueError("区间缺少可供定位的固定字节")
    return sorted(chunks, key=lambda pair: -len(pair[1]))


def find_candidates(interval, text, start, relocations, pairs):
    """保留全部可能位置，不按距离最近或第一个命中猜选。"""
    chunks = literals(interval.body, interval.targets)
    offset, pattern = chunks[0]
    size = len(interval.body)
    pos = offset
    while True:
        hit = text.find(pattern, pos)
        if hit < 0:
            return
        pos = hit + 1
        at = hit - offset
        if at + size > len(text):
            continue
        if any(not text.startswith(chunk, at + i) for i, chunk in chunks[1:]):
            continue
        va = start + at
        # 候选可能落在另一条指令内部，先按实际重定位起点筛掉。
        left = bisect_left(relocations, va)
        right = bisect_left(relocations, va + size)
        if tuple(v - va for v in relocations[left:right]) != interval.absolute:
            continue
        refs = {}
        for i, dest in interval.targets.items():
            if i in interval.absolute:
                value = struct.unpack_from("<I", text, at + i)[0]
            else:
                value = va + i + 4 + struct.unpack_from("<i", text, at + i)[0]
            if not pairs.accepts(dest, value):
                break
            refs[i] = value
        else:
            yield va, refs


def link_table(original, built, pairs, old, new, size):
    """核对固定记录，并由成对的 HIGHLOW 指针推导相应引用。"""
    pairs.add(new, old)
    a, b = original.read(old, size), built.read(new, size)
    i = 0
    while i < size:
        pointer = built.relocated(new + i)
        if pointer != original.relocated(old + i):
            raise ValueError(f"记录中的重定位位置不同，0x{new + i:08x}")
        if pointer:
            if i + 4 > size:
                raise ValueError("记录末尾截断了指针")
            pairs.add(built.integer(new + i), original.integer(old + i))
            i += 4
        else:
            if a[i] != b[i]:
                raise ValueError(f"记录中的非指针字节不同，0x{new + i:08x}")
            i += 1


def exception_tables(image, va):
    """本程序 MSVC 10 x86 FuncInfo、UnwindMap、TryBlockMap 及 HandlerType 数组。"""
    if image.integer(va) != 0x19930522:
        return []
    _, states, unwind, count, blocks, ip_count, _, _, _ = struct.unpack("<9I", image.read(va, 36))
    if states > 1024 or count > 1024 or ip_count:
        raise ValueError(f"无法解析 0x{va:08x} 的 x86 异常表")
    result = [(va, 36)]
    if states:
        result.append((unwind, 8 * states))
    if count:
        result.append((blocks, 20 * count))
    for i in range(count):
        size, handlers = struct.unpack("<II", image.read(blocks + i * 20 + 12, 8))
        if size > 1024:
            raise ValueError(f"0x{va:08x} 的 catch 项数异常")
        result.append((handlers, size * 16))
    return result


def resolve(original, built, pairs, entries):
    parsed = set()
    lo, hi = built.bounds(".rdata")
    while True:
        before = len(pairs.forward)
        for x, block in entries.items():
            for y, values in list(block.candidates.items()):
                if not pairs.accepts(x, y) or any(not pairs.accepts(v, values[i])
                                                  for i, v in block.targets.items()):
                    del block.candidates[y]
            if not block.candidates:
                raise ValueError(f"0x{x:08x} {block.name} 无相符的原版区间")
            if len(block.candidates) == 1:
                y, values = next(iter(block.candidates.items()))
                pairs.add(x, y)
                for i, target in block.targets.items():
                    pairs.add(target, values[i])

        for x, y in list(pairs.forward.items()):
            if x in parsed or not lo <= x <= hi - 4:
                continue
            parsed.add(x)
            old, new = exception_tables(original, y), exception_tables(built, x)
            if [n for _, n in old] != [n for _, n in new]:
                raise ValueError(f"0x{x:08x} 异常表结构不同")
            for (a, size), (b, _) in zip(old, new):
                link_table(original, built, pairs, a, b, size)

        # 很短的入口可能也出现在长函数内部，剔除已由其他符号占用的区间。
        spans = sorted((pairs.forward[x], pairs.forward[x] + len(b.body))
                       for x, b in entries.items() if x in pairs.forward)
        starts = [s for s, _ in spans]
        for x, block in entries.items():
            if x in pairs.forward:
                continue
            for y in list(block.candidates):
                i = bisect_left(starts, y)
                if ((i and spans[i - 1][1] > y)
                        or (i < len(starts) and y + len(block.body) > starts[i])):
                    del block.candidates[y]
        if before == len(pairs.forward):
            break

    for x, block in entries.items():
        if x not in pairs.forward or len(block.candidates) != 1:
            raise ValueError(f"0x{x:08x} {block.name} 剩余 {len(block.candidates)} 个候选")
    if any(left[1] > right[0] for left, right in zip(spans, spans[1:])):
        raise ValueError("候选区间相互重叠")


def seed_types(original, built, pairs, rtti):
    def labels(image):
        names, slots = rtti(image)
        result = {name: addr for addr, name in names.items()}
        result.update({tuple(items): addr for addr, items in slots.items()})
        if len(result) != len(names) + len(slots):
            raise ValueError("类型或虚表槽位标签不唯一")
        return result, sum(len(items) for items in slots.values())

    old, count = labels(original)
    new, _ = labels(built)
    if old.keys() != new.keys():
        raise ValueError("RTTI 或完整虚表槽位集合不同")
    for name in old:
        pairs.add(new[name], old[name])
    return count


def check_code_offsets(pairs, bounds, ranges):
    """跳转表等引用区间内部时必须命中相同的相对位置。"""
    starts = sorted(ranges)
    original_starts = sorted(ranges.values())
    for x, y in pairs.forward.items():
        if bounds[0] <= x < bounds[1] or bounds[0] <= y < bounds[1]:
            i = bisect_right(starts, x) - 1
            j = bisect_right(original_starts, y) - 1
            if (i < 0 or j < 0 or max(x, y) >= bounds[1]
                    or ranges[starts[i]] != original_starts[j]
                    or x - starts[i] != y - original_starts[j]):
                raise ValueError(f"0x{x:08x} 的代码引用在原版区间内偏移不同")


def zero_fill_bounds(image):
    """只取 .data 在内存中补零的尾部，不把磁盘对齐区当作可任意移动的空间。"""
    section = next(s for s in image.pe["sections"] if s["name"] == ".data")
    start = image.pe["image_base"] + section["va"]
    return start + section["rsz"], start + section["vsz"]


def zero_fill_records(original, built, pairs, old_objects, new_objects, locals_, detail=False):
    """合并 MAP 对象和内部静态对象，核对整个代码段对补零区的引用。"""
    lo, hi = zero_fill_bounds(original)
    if (lo, hi) != zero_fill_bounds(built) or lo > hi:
        raise ValueError(".data 补零区边界不同或无效")
    objects = []
    for (y, size, name), (x, other, label) in zip(old_objects, new_objects, strict=True):
        if (size, name) != (other, label):
            raise ValueError(f"{name} 的对象声明不同")
        if (y < hi and lo < y + size) or (x < hi and lo < x + size):
            objects.append((x, y, size, name))
    original_refs = sorted(pairs.reverse)
    for y, size, name, _ in locals_:
        # 内部对象不见于 MAP。由任一成员推得基址，再对全区全部成员逐一复核。
        ref = next((a for a in original_refs if y <= a < y + size), None)
        if ref is None:
            raise ValueError(f"{name} 缺少可定位的补零区引用")
        objects.append((pairs.reverse[ref] - (ref - y), y, size, name))

    records = []
    members = {}
    for x, y, size, name in sorted(objects, key=lambda obj: obj[1]):
        if size <= 0 or not (lo <= x <= hi - size and lo <= y <= hi - size):
            raise ValueError(f"{name} 超出补零区")
        for i in range(size):
            if x + i in members:
                raise ValueError(f"{name} 在重建补零区重叠")
            members[x + i] = y + i
        records.append(((x, size), (y, size)))
        if detail:
            print(f"{y:08x} {x:08x} {size:4d} {name}")
    targets = set(members.values())
    if len(targets) != len(members):
        raise ValueError("原版补零区对象重叠")

    total = moved = known = 0
    for x, y in pairs.forward.items():
        if not (lo <= x < hi or lo <= y < hi):
            continue
        total += 1
        moved += x != y
        if x in members or y in targets:
            if members.get(x) != y:
                raise ValueError(f"补零区对象或成员偏移不同，0x{x:08x} / 0x{y:08x}")
            known += 1
        elif x != y:
            raise ValueError(f"补零区目标 0x{x:08x} / 0x{y:08x} 缺少对应对象")
    for _, y, size, name in objects:
        if not any(y <= addr < y + size for addr in original_refs):
            raise ValueError(f"{name} 缺少补零区引用")
    print(f"补零区 {total} 个不同目标中，{known} 个归入 {len(objects)} 个对象，"
          f"其中 {moved} 个发生位移。其余 {total - known} 个目标均同址。")
    return records


def check_runtime(original, built, old, new, mapping, symbols, anchor, rtti, detail=False, *, regions=None):
    if regions is not None:
        from check_configtool_layout import explain
    pairs = AddressPairs()
    for a, b in mapping.items():
        pairs.add(b, a)
    for va, block in old.items():
        for i, dest in block.operands.items():
            pairs.add(new[va].operands[i], dest)
    if original.pe["iat_names"] != built.pe["iat_names"]:
        raise ValueError("导入槽位不同，请先核对 PE 特征")
    for va in original.pe["iat_names"]:
        pairs.add(va, va)
    slots = seed_types(original, built, pairs, rtti)
    # 当前 MAP 中 .CRT$XCA 至 .CRT$XTZ 紧随 IAT，含初始化和退出函数指针。
    start = original.pe["image_base"] + sum(original.pe["dds"]["IAT"])
    link_table(original, built, pairs, start, start, 0xc4)

    text_start, text_end = built.bounds(".text")
    old_end = original.bounds(".text")[1]
    raw = original.read(anchor, old_end - anchor)
    relocs, orig_relocs = addresses(built), addresses(original)
    labels = {}
    for va, name in symbols:
        if mapping[anchor] <= va < text_end:
            labels.setdefault(va, name)
    starts = sorted(labels)
    entries = {}
    for x, end in zip(starts, starts[1:] + [text_end]):
        data = built.read(x, end - x)
        body = data.rstrip(b"\xcc") or data
        absolute = offsets(relocs, x, len(body))
        targets = operands(built, x, body, absolute)
        entry = Interval(labels[x], body, absolute, targets, {})
        entry.candidates.update(find_candidates(entry, raw, anchor, orig_relocs, pairs))
        entries[x] = entry

    resolve(original, built, pairs, entries)
    ordered = sorted((pairs.forward[x], x, block) for x, block in entries.items())
    end = anchor
    size = same_va = same_body = absolute_count = relative_count = 0
    for y, x, block in ordered:
        if y < end or original.read(end, y - end).strip(b"\xcc"):
            raise ValueError(f"原版区间重叠或有未解释的字节，0x{end:08x} / 0x{y:08x}")
        end = y + len(block.body)
        body = original.read(y, len(block.body))
        absolute = offsets(orig_relocs, y, len(body))
        # 在原版上独立解码，防止单向掩码漏掉字节或错误解释跳转表。
        targets = operands(original, y, body, absolute)
        if (block.absolute != absolute or block.targets.keys() != targets.keys()
                or literals(body, targets) != literals(block.body, block.targets)
                or any(pairs.forward[dest] != targets[i] for i, dest in block.targets.items())):
            raise ValueError(f"0x{y:08x} / 0x{x:08x} 反向校验失败，{block.name}")
        if regions is not None:
            regions.append(explain(y, x, block.name, body, block.body, targets, block.targets, absolute))
        size += len(body)
        same_va += x == y
        same_body += block.body == body
        absolute_count += len(absolute)
        relative_count += len(targets) - len(absolute)
        if detail:
            print(f"{y:08x} {x:08x} {len(body):4d} {block.name}")
    if end > old_end or original.read(end, old_end - end).strip(b"\xcc"):
        raise ValueError("原版代码节末尾存在未解释的内容")
    ranges = {mapping[a]: a for a in old}
    ranges.update({x: y for y, x, _ in ordered})
    check_code_offsets(pairs, (text_start, text_end), ranges)
    print(f"余下 {len(entries):,} 个 MAP 区间通过，覆盖 {size:,} B，"
          f"同址 {same_va}，原始区间内容相同 {same_body}")
    print(f"另核对 {absolute_count:,} 处 HIGHLOW 和 {relative_count:,} 处直接分支，"
          f"全区已识别虚表槽位 {slots} 个")
    print(f"余下区间间隙共 {len(raw) - size:,} / {text_end - mapping[anchor] - size:,} B，"
          "均为 CC。此检查允许地址和排列变化，全文件验收仍需逐字节比较。")
    return pairs, ranges
