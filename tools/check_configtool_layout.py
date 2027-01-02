"""在区间和引用验证后，按地址字段解释 ConfigTool 代码原始字节的差异。"""

from collections import Counter, defaultdict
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


def page_conflicts(first, actual, step, fields):
    """只检查已观察到的间隙。每个被跳过的起点都要有跨页的四字节字段。"""
    def conflict(start):
        return next((start + off for off in fields if (start + off) % 4096 > 4092), None)

    if step <= 0 or actual < first or (actual - first) % step or conflict(actual) is not None:
        return None
    conflicts = []
    for start in range(first, actual, step):
        field = conflict(start)
        if field is None:
            return None
        conflicts.append(field)
    return conflicts


def throw_terminator(block, throw_targets, absolute):
    """VC10 在两种抛异常的末尾调用后保留一个 CC。函数体基线仍按去尾后的长度统计。"""
    size = len(block.body)
    return (not block.tables and size >= 5 and block.body[-5] == 0xe8 and size - 4 not in absolute
            and block.operands.get(size - 4) in throw_targets)


def report_spacing(label, blocks, stop, throw_targets, runtime, relocs, detail=False):
    """从已核验的区间和 HIGHLOW 解释间隙。不能解释的排列只报告，不用推断替代字节检查。"""
    from check_configtool_runtime import offsets

    def show(addr, first, step, witness):
        if detail and witness:
            causes = (f"{start:08x}+{field - start}={field:08x}"
                      for start, field in zip(range(first, addr, step), witness))
            print(f"  {label} {addr:08x} 避免跨页 {addr - first} B，候选字段 " + "、".join(causes))

    ordered = sorted(blocks.items())
    previous = ordered[0][0]
    ends = [addr for addr, _ in ordered[1:]] + [stop]
    traps = padding = page = unknown = 0
    for (addr, block), end in zip(ordered, ends):
        first = (previous + 15) & ~15
        # 不从函数体长度推算末端，区间还可能包含已核验的跳转表及表前对齐。
        size = end - addr - block.padding
        fields = offsets(relocs, addr, size)
        trap = int(throw_terminator(block, throw_targets, fields))
        if trap > block.padding:
            unknown += 1
            trap = 0
        traps += trap
        witness = page_conflicts(first, addr, 16, fields)
        if witness is None:
            unknown += 1
            if detail:
                print(f"  {label} {addr:08x} 前的间隙未能按 16 B 对齐和跨页解释")
        else:
            padding += first - previous
            page += addr - first
            show(addr, first, 16, witness)
        previous = addr + size + trap
    if previous != stop:
        unknown += 1
    print(f"{label} LTCG 末尾异常调用后 CC {traps} B，16 B 对齐 {padding:,} B，"
          f"避免 HIGHLOW 跨页 {page} B，未解释 {unknown} 处")

    # MAP 区间未必等于单个物理贡献。只列举能逐字节说明的间隙，不推断其余区间的对齐要求。
    previous = stop
    gaps = []
    for addr, size in sorted(runtime):
        if addr > previous:
            fields = offsets(relocs, addr, size)
            witness = page_conflicts(previous, addr, 1, fields)
            if witness:
                gaps.append(f"{addr:08x} 前 {len(witness)} B")
                show(addr, previous, 1, witness)
        previous = addr + size
    if gaps:
        print(f"{label}运行库中符合跨页规避规律的 MAP 间隙为 " + "、".join(gaps))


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


def check_raw_regions(lines, regions, original_path, detail=False):
    """按原版起点与长度逐行核对仓库清单。两种头文件路径分别验收。"""
    rows = sorted(regions, key=lambda row: row.original)
    lines = iter(lines)
    if next(lines, "").rstrip("\r\n") != "address,size,local,original":
        raise ValueError("原始区间清单表头错误")
    if not rows or len({row.original for row in rows}) != len(rows):
        raise ValueError("区间清单为空或原版起点重复")
    required = set()
    for i, row in enumerate(rows, 2):
        fields = next(lines, "").rstrip("\r\n").split(",")
        if len(fields) != 4 or fields[:2] != [f"0x{row.original:08x}", str(row.size)]:
            raise ValueError(f"原始区间清单第 {i} 行应为 0x{row.original:08x}，长度 {row.size} B")
        if any(flag not in ("0", "1") for flag in fields[2:]):
            raise ValueError(f"原始区间清单第 {i} 行的验收标记无效")
        if fields[3 if original_path else 2] == "1":
            required.add(row.original)
    if next(lines, None) is not None:
        raise ValueError("原始区间清单中还有未核对的行")
    if not required:
        raise ValueError("当前路径没有已验收的原始区间")

    actual = {row.original for row in rows if not row.changes}
    gains, losses = actual - required, required - actual
    mode = "原版" if original_path else "本机"
    print(f"{mode} Boost 头文件路径，原始区间基线 {len(required):,} 个，"
          f"保留 {len(required) - len(losses):,} 个，新增 {len(gains):,} 个，失去 {len(losses):,} 个")
    for row in rows:
        if row.original in losses:
            print(f"原始内容退化 0x{row.original:08x}，{row.size} B，{row.label}")
            if not detail:
                break
        elif detail and row.original in gains:
            print(f"新增原始匹配 0x{row.original:08x}，{row.size} B，{row.label}")
    return not losses


def explain_transition(before, after):
    """仅用于一侧原始字节匹配的区间。用相同的编码和该侧起点还原引用目标。"""
    if bool(before.changes) == bool(after.changes):
        raise ValueError("需要一侧且仅一侧的区间与原始字节相同")
    matched, changed = (before, after) if after.changes else (after, before)
    for field in changed.changes:
        target = field.target
        if field.relative:
            target += matched.built - matched.original
        start, end = (target, field.destination) if after.changes else (field.destination, target)
        source_delta = after.built - before.built
        target_delta = end - start
        encoding_delta = target_delta - source_delta if field.relative else target_delta
        if encoding_delta != (field.delta if after.changes else -field.delta):
            raise ValueError(f"区间 0x{before.original:08x} 的地址字段变化与编码不符")
        kind = "相对分支" if field.relative else "绝对地址"
        print(f"    0x{before.original:08x}+0x{field.offset:x} {kind}，区间移动 {source_delta:+d} B，"
              f"目标 0x{start:08x} → 0x{end:08x}（{target_delta:+d} B），"
              f"编码变化 {encoding_delta:+d}，涉及 {field.different} B")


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

    def compare_sets(title, matches, *, explain_fields=False):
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
                    if explain_fields:
                        explain_transition(old[va], new[va])
        return losses

    compare_sets("同址", lambda r: r.original == r.built)
    lost = compare_sets("原始内容相同", lambda r: not r.changes, explain_fields=True)
    if lost:
        first = new[min(lost)]
        print(f"原始内容退化，首个区间 0x{first.original:08x}，{first.label}")
        if not detail:
            explain_transition(old[first.original], first)
    return not lost


def group_targets(regions):
    """只按变化字段指向的确切地址配对。相对分支还要求来源区间同址。"""
    groups = defaultdict(list)
    for row in regions:
        if not row.changes:
            continue
        if row.original != row.built and any(c.relative for c in row.changes):
            continue
        targets = {(c.target, c.destination) for c in row.changes}
        if len(targets) == 1:
            groups[targets.pop()].append(row)
    return sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))


def report_targets(regions, detail):
    groups = group_targets(regions)
    if not groups:
        return
    print(f"差异仅由同一目标的位移解释的区间共 {sum(len(rows) for _, rows in groups):,} 个，"
          f"涉及 {len(groups):,} 组目标地址" + ("。" if detail or len(groups) <= 5 else "，列出前五组。"))
    for (target, destination), rows in (groups if detail else groups[:5]):
        fields = sum(len(row.changes) for row in rows)
        different = sum(c.different for row in rows for c in row.changes)
        print(f"  目标 {target:08x} → {destination:08x}（{destination - target:+d} B），"
              f"{len(rows):,} 个区间，{fields:,} 个字段，不同 {different:,} B")
        if detail:
            print("    来源 " + " ".join(f"{va:08x}" for va in sorted(row.original for row in rows)))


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
    report_targets(regions, detail)
    if detail:
        for row in sorted(regions, key=lambda r: r.original):
            if len(row.changes) == 1:
                c = row.changes[0]
                kind = "相对" if c.relative else "绝对"
                print(f"单字段 {row.original:08x} → {row.built:08x} +0x{c.offset:x} "
                      f"{kind}目标 {c.target:08x} → {c.destination:08x}，"
                      f"编码差 {c.delta:+d}，不同 {c.different} B，{row.label}")
