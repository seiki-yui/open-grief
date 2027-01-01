"""在区间和引用验证后，按地址字段解释 ConfigTool 代码原始字节的差异。"""

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Change:
    offset: int
    relative: bool
    target: int
    destination: int
    delta: int
    different: int


@dataclass(frozen=True)
class Region:
    original: int
    built: int
    label: str
    size: int
    fields: int
    changes: tuple[Change, ...]


def explain(va, address, label, old, new, targets, destinations, absolute):
    """按已验证的目标还原字段含义。相对分支的编码同时取决于两端的位置。"""
    absolute = set(absolute)
    if len(old) != len(new) or targets.keys() != destinations.keys() or not absolute.issubset(targets):
        raise ValueError(f"0x{va:08x} 两侧长度或地址字段不对应")
    changes = []
    end = 0
    for off in sorted(targets):
        if not end <= off <= len(old) - 4:
            raise ValueError(f"0x{va:08x} 地址字段重叠或越界")
        relative = off not in absolute
        end = off + 4
        a, b = old[off:end], new[off:end]
        value = int.from_bytes(a, "little", signed=relative)
        other = int.from_bytes(b, "little", signed=relative)
        if (targets[off] != value + (va + end if relative else 0)
                or destinations[off] != other + (address + end if relative else 0)):
            raise ValueError(f"0x{va:08x}+0x{off:x} 原始字段与已验证的目标不符")
        if a != b:
            changes.append(Change(off, relative, targets[off], destinations[off], other - value,
                                  sum(x != y for x, y in zip(a, b))))
    if sum(c.different for c in changes) != sum(x != y for x, y in zip(old, new)):
        raise ValueError(f"0x{va:08x} 存在地址字段之外的原始字节差异")
    return Region(va, address, label, len(old), len(targets), tuple(changes))


def summarize(regions):
    """同一字段可改变多个字节，多个字段也可指向同一目标。"""
    rows = list(regions)
    changes = [c for row in rows for c in row.changes]
    kinds = Counter((any(c.relative for c in row.changes), any(not c.relative for c in row.changes))
                    for row in rows)
    same, relative = kinds[False, False], kinds[True, False]
    absolute, mixed = kinds[False, True], kinds[True, True]
    count = sum(c.relative for c in changes)
    print(f"  {len(rows):,} 个区间，原始内容相同 {same:,}，仅相对分支不同 {relative:,}，"
          f"仅绝对地址不同 {absolute:,}，两类都有 {mixed:,}")
    print(f"  {sum(r.fields for r in rows):,} 个地址字段，变化 {len(changes):,} 个"
          f"（相对 {count:,}，绝对 {len(changes) - count:,}），"
          f"仅一个字段不同的区间 {sum(len(r.changes) == 1 for r in rows):,} 个")
    print(f"  按对应区间比较 {sum(r.size for r in rows):,} B，"
          f"不同 {sum(c.different for c in changes):,} B，均已由上述字段解释")


def check_progress(previous, current, detail=False):
    """比较两次完整验证的区间。以原版起点配对，同址变化单独报告。"""
    old = {r.original: r for r in previous}
    new = {r.original: r for r in current}
    if not old or len(old) != len(previous) or len(new) != len(current):
        raise ValueError("区间清单为空或原版起点重复")
    if old.keys() != new.keys():
        raise ValueError("两份构建覆盖的原版区间不同")
    for va, row in old.items():
        if (row.size, row.fields) != (new[va].size, new[va].fields):
            raise ValueError(f"原版区间 0x{va:08x} 的长度或地址字段数不同")

    def compare_sets(title, matches):
        before = {va for va, row in old.items() if matches(row)}
        after = {va for va, row in new.items() if matches(row)}
        gains, losses = after - before, before - after
        print(f"{title} {len(before):,} → {len(after):,} 个区间，"
              f"新增 {len(gains):,} 个，失去 {len(losses):,} 个")
        if detail:
            for action, items in (("新增", gains), ("失去", losses)):
                for va in sorted(items):
                    print(f"  {action}{title} {va:08x}  {old[va].built:08x} → "
                          f"{new[va].built:08x}  {new[va].size} B  {new[va].label}")
        return losses

    compare_sets("同址", lambda r: r.original == r.built)
    lost = compare_sets("原始内容相同", lambda r: not r.changes)
    if lost:
        first = new[min(lost)]
        print(f"原始内容退化，首个区间 0x{first.original:08x}，{first.label}")
    return not lost


def report(regions, ranges, anchor, detail=False):
    """只展示已通过完整代码检查的区间，不把相同位移或相同内容算作同址。"""
    if len(regions) != len(ranges) or any(ranges.get(r.built) != r.original for r in regions):
        raise ValueError("布局诊断与已验证区间的映射不同")
    if len({r.built for r in regions}) != len(regions):
        raise ValueError("布局诊断包含重复区间")
    print("原始字节差异按对应区间统计，范围与代码检查相同，不含区间外的对齐和跳转表。")
    for title, rows in (("LTCG", [r for r in regions if r.original < anchor]),
                        ("其余 MAP 区间", [r for r in regions if r.original >= anchor]),
                        ("合计", regions)):
        print(title)
        summarize(rows)
    relative = Counter(c.delta for r in regions for c in r.changes if c.relative)
    if relative:
        print("最常见的相对分支编码差值（重建减原版） "
              + "，".join(f"{delta:+d} B × {n}" for delta, n in relative.most_common(5)))
    if detail:
        for row in sorted(regions, key=lambda r: r.original):
            if len(row.changes) == 1:
                c = row.changes[0]
                kind = "相对" if c.relative else "绝对"
                print(f"单字段 {row.original:08x} → {row.built:08x} +0x{c.offset:x} "
                      f"{kind}目标 {c.target:08x} → {c.destination:08x}，"
                      f"编码差 {c.delta:+d}，不同 {c.different} B，{row.label}")
