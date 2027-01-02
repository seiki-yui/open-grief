"""利用同一批对象的原生 NOICF 对照，诊断 ConfigTool 同体函数的折叠位置。"""

from bisect import bisect_left
from collections import Counter, defaultdict
import hashlib
from pathlib import Path
import subprocess
import tempfile

import build_configtool as build
import match_report as mr
import prepare_vc10_crt


def candidates(symbols, unfolded, ranges):
    """保留所有同名来源，不按 MAP 中同址别名的先后次序猜测代表。"""
    if Counter(name for _, name in symbols) != Counter(name for _, name in unfolded):
        raise ValueError("两次链接的代码符号或重名次数不同")
    if len(set(ranges.values())) != len(ranges):
        raise ValueError("原版区间地址重复")
    locations = defaultdict(set)
    for address, name in unfolded:
        locations[name].add(address)
    result = {x: set() for x in ranges}
    for address, name in symbols:
        # LTCG 函数内部的 catch 标签已包含在区间内，不单独参与排列。
        if address in result:
            result[address].update(locations[name])
    if not result or not all(result.values()):
        raise ValueError("存在缺少 MAP 符号的代码区间或没有区间")
    return result


def ranks(order, choices, direction):
    """求每个候选作为末项的最长严格递增子序列长度。逆向时反转地址的符号。"""
    tails = []
    levels = {}
    for x in order:
        levels[x] = {}
        # 同一个区间只能取一项，先处理大的值，避免同组候选相互延长。
        for address in sorted(choices[x], reverse=direction > 0):
            value = direction * address
            i = bisect_left(tails, value)
            levels[x][address] = i + 1
            if i == len(tails):
                tails.append(value)
            else:
                tails[i] = value
    return len(tails), levels


def feasible(order, choices):
    """返回最长有序子序列长度、任一最优解可选的位置和所有最优解必含的区间。"""
    order = list(order)
    length, left = ranks(order, choices, 1)
    _, right = ranks(reversed(order), choices, -1)
    possible = {}
    layers = defaultdict(set)
    for x in order:
        possible[x] = {v for v, n in left[x].items() if n + right[x][v] - 1 == length}
        for v in possible[x]:
            layers[left[x][v]].add(x)

    required = {next(iter(group)) for group in layers.values() if len(group) == 1}
    # 一个区间可能出现在不同层。无法直接判定时，检验删掉该组能否仍达到同样长度。
    for x in order:
        if x not in required and possible[x]:
            other, _ = ranks((y for y in order if x != y), choices, 1)
            if other < length:
                required.add(x)
    return length, possible, required


def classify(ranges, choices):
    """先检验重建版能否完整解释，再根据原版的顺序排除不兼容的位置。"""
    length, current, _ = feasible(sorted(ranges), choices)
    if length != len(ranges):
        raise ValueError("重建顺序无法由 NOICF 对照完整解释，停止推断")
    longest, original, fixed = feasible(sorted(ranges, key=ranges.get), choices)
    conflicts = {x for x in fixed if not current[x] & original[x]}
    uncertain = ranges.keys() - fixed
    multiple = {x for x in fixed if len(current[x] & original[x]) > 1}
    return longest, conflicts, uncertain, multiple, original, current


def predecessor_masks(order, possible, bits):
    """从 feasible 的可行位置中，找出能在同一条最长序列中先于各项出现的共同候选。"""
    order = list(order)
    length, ranks_by_item = ranks(order, possible, 1)
    layers = [[] for _ in range(length)]
    for i, x in enumerate(order):
        for address, level in ranks_by_item[x].items():
            layers[level - 1].append((i, x, address))

    # 每条最长序列在每层恰取一项。相邻层间必须同时满足区间和未折叠位置严格递增。
    # 非共同候选也能连接前后两层，仍须传递此前所有可达候选。
    masks = {}
    previous = []
    for layer in layers:
        following = []
        for i, x, address in layer:
            mask = 0
            for j, last, prefix in previous:
                if j < i and last < address:
                    mask |= prefix
            key = x, address
            if key in bits:
                masks[key] = mask
                mask |= bits[key]
            following.append((i, address, mask))
        previous = following
    return masks


def common_positions(ranges, original, current):
    """返回两侧各自保持最长顺序时，能同时选用相同未折叠位置的最大集合之一。"""
    order = sorted(ranges, key=ranges.get)
    pairs = [(x, v) for x in order for v in sorted(original[x] & current[x])]
    bits = {p: 1 << i for i, p in enumerate(pairs)}
    left = predecessor_masks(order, original, bits)
    right = predecessor_masks(sorted(ranges), current, bits)

    # 两侧都能从同一前项到达本项，才能把它们接在同一条共同序列中。
    # 按长度记录可作为末项的候选位集。前驱只取其中一个，供详细报告举例。
    ends = [0]
    parent = []
    for p in pairs:
        before = left[p] & right[p]
        n = len(ends) - 1
        while n and not before & ends[n]:
            n -= 1
        parent.append((before & ends[n]).bit_length() - 1)
        if n + 1 == len(ends):
            ends.append(0)
        ends[n + 1] |= bits[p]

    answer = {}
    i = ends[-1].bit_length() - 1
    while i >= 0:
        x, address = pairs[i]
        answer[x] = address
        i = parent[i]
    return answer


def code(image):
    start, end = image.bounds(".text")
    return image.read(start, end - start)


def check_control(built, symbols, image, table):
    if code(image) != code(built) or Counter(table) != Counter(symbols):
        raise ValueError("临时 ICF 链接与当前 EXE 代码或 MAP 不符，请先重新构建")


def relink(built, symbols):
    """在两个独立临时目录原生链接。先复现正式代码及 MAP，防止混用不同批次的对象。"""
    cfg = build.load_config()
    tc, tcfg = cfg["toolchain"], cfg["target"]["config_tool"]
    folder = Path(build.ROOT) / "build"
    obj = folder / "obj_configtool"
    res, _ = build.prepare_resources(folder, tcfg)
    env = build.build_env(tc)
    env["LIB"] = str(prepare_vc10_crt.prepare()) + ";" + env["LIB"]
    libs = [obj / name for name in build.SHARED_LIBRARIES]
    for fold in (True, False):
        with tempfile.TemporaryDirectory(dir=folder, prefix="icf-") as tmp:
            cmd = build.link_command(tc, tcfg, tmp, obj / "ConfigDialog.obj", libs, res, fold=fold)
            subprocess.run(cmd, env=env, check=True)
            image = type(built).load(Path(tmp) / "ConfigTool.exe")
            table = mr.parse_map(Path(tmp) / "ConfigTool.map")
            if fold:
                check_control(built, symbols, image, table)
    return image, table


def describe(addresses, names):
    # 仅展示一个同址别名，地址集仍是完整的。没有候选时没有可标注的名字。
    return "，".join(f"{v:08x} {names[v]}" for v in sorted(addresses)) or "无"


def diagnose(built, symbols, ranges, detail=False):
    image, table = relink(built, symbols)
    choices = candidates(symbols, table, ranges)
    longest, conflicts, uncertain, multiple, original, current = classify(ranges, choices)
    shared = common_positions(ranges, original, current)
    print(f"NOICF 代码 {len(code(image)):,} B，SHA-256 {hashlib.sha256(code(image)).hexdigest()}")
    print(f"重建顺序可解释全部 {len(ranges):,} 个区间，按原版顺序最多容纳 {longest:,} 个。")
    print(f"在所有最长序列都包含的区间中，{len(conflicts)} 个的候选位置互斥，"
          f"{len(multiple)} 个有多个共同位置。另有 {len(uncertain)} 个区间需单独检查顺序。")
    print(f"两侧同时保持上述长度时，最多 {len(shared):,} 个区间可共用相同位置，"
          f"原版最长序列中至少 {longest - len(shared):,} 个区间的位置不同。")
    if detail:
        names = {}
        for address, name in table:
            names.setdefault(address, name)
        for x in sorted(conflicts | uncertain, key=ranges.get):
            reason = "顺序待查" if x in uncertain else "候选互斥"
            print(f"{reason} {ranges[x]:08x} → {x:08x}  原序候选 {describe(original[x], names)}，"
                  f"现序候选 {describe(current[x], names)}")
        for x in sorted(ranges.keys() - conflicts - uncertain - shared.keys(), key=ranges.get):
            print(f"一组最优解中未共用 {ranges[x]:08x} → {x:08x}  "
                  f"逐项可选 {describe(original[x] & current[x], names)}")
    print("此推断假设未折叠时的顺序可比。候选位置来自本机对照，不能证明原版采用了哪个符号。")
