"""折叠位置推断的合成对照，不读取原版或调用链接器。"""

from itertools import permutations, product
import unittest
from unittest.mock import Mock

from build_configtool import link_command
from check_configtool_icf import candidates, check_control, classify, common_positions, feasible


def longest_orders(choices):
    """穷举小规模输入，每组可以略去或选择一个位置。"""
    best = []
    length = -1
    for sequence in product(*([None, *values] for values in choices.values())):
        values = [v for v in sequence if v is not None]
        if any(a >= b for a, b in zip(values, values[1:])):
            continue
        if len(values) > length:
            length = len(values)
            best.clear()
        if len(values) == length:
            best.append(sequence)
    return length, best


def enumerate_orders(choices):
    length, best = longest_orders(choices)
    possible, required = {}, set()
    for i, key in enumerate(choices):
        positions = {row[i] for row in best}
        possible[key] = positions - {None}
        if None not in positions:
            required.add(key)
    return length, possible, required


class FoldingTest(unittest.TestCase):
    def test_commands_only_differ_in_folding(self):
        args = ({"msvc_bin": "bin"}, {"pdb_path": "example.pdb"}, "build",
                "main.obj", ["a.lib", "b.lib"], "input.res")
        normal = link_command(*args)
        other = link_command(*args, fold=False)
        self.assertEqual([(a, b) for a, b in zip(normal, other, strict=True) if a != b],
                         [("/OPT:ICF", "/OPT:NOICF")])
        self.assertIn("/OPT:REF", other)
        self.assertNotIn("/VERBOSE:ICF", other)

    def test_repeated_and_aliased_names(self):
        folded = [(10, "a"), (10, "b"), (12, "__catch$x"), (20, "x"), (30, "x")]
        separate = [(1, "b"), (3, "a"), (5, "__catch$x"), (7, "x"), (9, "x")]
        self.assertEqual(candidates(folded, separate, {10: 11, 20: 22, 30: 33}),
                         {10: {1, 3}, 20: {7, 9}, 30: {7, 9}})

    def test_control_requires_both_code_and_map(self):
        built = Mock()
        built.bounds.return_value = (10, 13)
        built.read.return_value = b"abc"
        other = Mock()
        other.bounds.return_value = (10, 13)
        other.read.return_value = b"abc"
        symbols = [(10, "a"), (10, "b")]
        check_control(built, symbols, other, symbols[::-1])
        with self.assertRaisesRegex(ValueError, "请先重新构建"):
            check_control(built, symbols, other, [(10, "a"), (11, "b")])
        other.read.return_value = b"abd"
        with self.assertRaisesRegex(ValueError, "请先重新构建"):
            check_control(built, symbols, other, symbols)

    def test_incomplete_or_duplicate_maps(self):
        with self.assertRaisesRegex(ValueError, "重名次数"):
            candidates([(1, "a"), (2, "a")], [(1, "a")], {1: 2})
        with self.assertRaisesRegex(ValueError, "区间地址重复"):
            candidates([(1, "a")], [(1, "a")], {1: 2, 3: 2})
        with self.assertRaisesRegex(ValueError, "缺少 MAP"):
            candidates([(1, "a")], [(1, "a")], {1: 2, 3: 4})

    def test_exhaustive_small_groups(self):
        subsets = [{v for v in range(3) if mask & (1 << v)} for mask in range(1, 8)]
        for values in product(subsets, repeat=3):
            choices = dict(zip([71, 43, 15], values))
            self.assertEqual(feasible(list(choices), choices), enumerate_orders(choices), choices)

    def test_common_positions_against_all_pairs_of_longest_orders(self):
        # 让相邻组共享部分候选，并保留至少一份完整的重建顺序。
        options = [{j for j in range(4) if mask & (1 << j)} for mask in range(1, 16)]
        for groups in product(*([s for s in options if i in s] for i in range(3))):
            choices = dict(enumerate(groups))
            _, built = longest_orders(choices)
            for order in permutations(choices):
                ranges = {x: i for i, x in enumerate(order)}
                _, original = longest_orders({x: choices[x] for x in order})
                matches = [{x: a[i] for i, x in enumerate(order) if a[i] == b[x]}
                           for a in original for b in built]
                *_, left, right = classify(ranges, choices)
                result = common_positions(ranges, left, right)
                self.assertEqual(len(result), max(map(len, matches)), (ranges, choices))
                self.assertIn(result, matches, (ranges, choices))

    def test_common_candidates_can_be_mutually_exclusive(self):
        ranges = {1: 20, 2: 10, 3: 30}
        choices = {1: {1, 3, 5}, 2: {2, 4, 6}, 3: {7}}
        length, conflicts, uncertain, _, original, current = classify(ranges, choices)
        self.assertEqual((length, conflicts, uncertain), (3, set(), set()))
        shared = common_positions(ranges, original, current)
        self.assertEqual(len(shared), 2)
        self.assertEqual(shared[3], 7)

    def test_common_positions_must_extend_to_longest_orders(self):
        # 重建顺序只能取 0、2、4、6。原序可取 2、4、6 或 0、3、4。
        # 两侧都有 0 在 6 前，但原序同时取它们就无法保留第三项。
        ranges = {2: 0, 0: 1, 3: 2, 1: 3}
        choices = {0: {0, 4}, 1: {2, 4}, 2: {2, 4}, 3: {3, 6}}
        length, _, _, _, original, current = classify(ranges, choices)
        self.assertEqual(length, 3)
        self.assertIn(common_positions(ranges, original, current), ({0: 0}, {3: 6}))

    def test_no_shared_position(self):
        ranges = {1: 30, 2: 20, 3: 10}
        choices = {1: {1, 2}, 2: {1, 2}, 3: {2, 3}}
        length, _, _, _, original, current = classify(ranges, choices)
        self.assertEqual(length, 2)
        self.assertEqual(common_positions(ranges, original, current), {})

    def test_strict_order_and_competing_subsequences(self):
        choices = {1: {1, 2}, 2: {4}, 3: {3}, 4: {5, 6}}
        length, possible, fixed = feasible([1, 2, 3, 4], choices)
        self.assertEqual(length, 3)
        self.assertEqual(fixed, {1, 4})
        self.assertEqual(possible, choices)

    def test_disjoint_and_ambiguous_locations(self):
        ranges = {1: 20, 2: 10, 3: 30}
        choices = {1: {1, 3}, 2: {2}, 3: {4, 5}}
        length, conflicts, uncertain, multiple, original, current = classify(ranges, choices)
        self.assertEqual((length, conflicts, uncertain, multiple), (3, {1}, set(), {3}))
        self.assertEqual((original[1], current[1]), ({3}, {1}))

    def test_order_exceptions_are_not_folding_conflicts(self):
        ranges = {1: 20, 2: 10, 3: 30}
        choices = {1: {1}, 2: {2}, 3: {3}}
        self.assertEqual(classify(ranges, choices)[:4], (2, set(), {1, 2}, set()))

    def test_reject_inconsistent_control(self):
        with self.assertRaisesRegex(ValueError, "重建顺序"):
            classify({1: 2, 2: 1}, {1: {5}, 2: {5}})
