"""用合成代码核对绝对地址、相对分支和单字段统计。"""

from contextlib import redirect_stdout
from dataclasses import replace
import io
import struct
import unittest

from check_configtool_layout import (
    check_progress, check_raw_regions, explain, explain_transition, group_targets, page_conflicts,
    report, report_spacing, report_targets, throw_terminator,
)
from check_ltcg import Block


def sample(start, pointer, target):
    code = struct.pack("<BIBi", 0x68, pointer, 0xe8, target - start - 10)
    return code, {1: pointer, 6: target}


def region(start=0x1000, moved=0, pointer=0, target=0):
    old, a = sample(start, 0x403000, 0x0800)
    new, b = sample(start + moved, 0x403000 + pointer, 0x0800 + target)
    return explain(start, start + moved, "示例", old, new, a, b, (1,))


class SpacingTests(unittest.TestCase):
    def test_last_four_bytes_fit_but_last_three_cross(self):
        self.assertEqual(page_conflicts(0xffc, 0xffc, 1, (0,)), [])
        self.assertIsNone(page_conflicts(0xffc, 0x1000, 1, (0,)))
        self.assertEqual(page_conflicts(0xffd, 0x1000, 1, (0,)), [0xffd, 0xffe, 0xfff])
        self.assertIsNone(page_conflicts(0xffd, 0xfff, 1, (0,)))

    def test_each_skipped_position_needs_a_witness(self):
        self.assertEqual(page_conflicts(0x1f70, 0x1f90, 16, (125, 141)), [0x1ffd, 0x1ffd])
        for fields in ((125,), (141,), ()):
            self.assertIsNone(page_conflicts(0x1f70, 0x1f90, 16, fields))
        for args in [(32, 16, 16), (8, 16, 16), (16, 16, 0)]:
            self.assertIsNone(page_conflicts(*args, (0,)))

    def test_only_a_decoded_final_throw_call_owns_a_cc(self):
        block = Block(b"\xe8\0\0\0\0", [], {}, [], {}, 1, {1: 100}, b"")
        self.assertTrue(throw_terminator(block, {100}, ()))
        self.assertFalse(throw_terminator(block, {100}, (1,)))
        self.assertFalse(throw_terminator(block, {200}, ()))
        self.assertFalse(throw_terminator(replace(block, operands={}), {100}, ()))
        self.assertFalse(throw_terminator(replace(block, body=b"\xe9\0\0\0\0"), {100}, ()))
        self.assertFalse(throw_terminator(replace(block, tables={1: [0]}), {100}, ()))

    def test_call_alignment_and_runtime_gap(self):
        call = Block(b"\x90" * 11 + b"\xe8\0\0\0\0", [], {}, [], {}, 16, {12: 42}, b"")
        last = Block(b"\xc3" * 12, [], {}, [], {}, 0, {}, b"")
        with redirect_stdout(io.StringIO()) as out:
            report_spacing("示例", {0xff0: last, 0xfd0: call}, 0xffc, {42},
                           [(0xffd, 7)], [0x1000], detail=True)
        self.assertIn("CC 1 B，16 B 对齐 15 B", out.getvalue())
        self.assertIn("未解释 0 处", out.getvalue())
        self.assertIn("00000ffd 前 1 B", out.getvalue())
        self.assertIn("候选字段 00000ffc+3=00000fff", out.getvalue())

    def test_spacing_preserves_table_and_reports_unexplained_gaps(self):
        table = Block(b"1234567", [], {}, [], {8: [0] * 3}, 12, {}, b"\xcc")
        last = Block(b"\xc3" * 24, [], {}, [], {}, 0, {}, b"")
        with redirect_stdout(io.StringIO()) as out:
            report_spacing("示例", {0xfd0: table, 0xff0: last}, 0x1008, set(), [], [0xfd8])
        self.assertIn("16 B 对齐 12 B", out.getvalue())
        self.assertIn("未解释 0 处", out.getvalue())
        with redirect_stdout(io.StringIO()) as out:
            report_spacing("示例", {0xfd0: replace(table, padding=28), 0x1000: last},
                           0x1018, set(), [], [0xfd8])
        self.assertIn("未解释 1 处", out.getvalue())

    def test_repeated_page_steps_and_missing_terminal_cc(self):
        a = Block(b"\xc3", [], {}, [], {}, 47, {}, b"")
        b = Block(b"\x90" * 155 + b"\xe8\0\0\0\0", [], {}, [], {}, 0, {156: 42}, b"")
        with redirect_stdout(io.StringIO()) as out:
            report_spacing("示例", {0xf60: a, 0xf90: b}, 0x1030, {42}, [], [0x100d, 0x101d], True)
        self.assertIn("避免跨页 32 B", out.getvalue())
        self.assertIn("00000f70+141=00000ffd、00000f80+125=00000ffd", out.getvalue())
        self.assertIn("未解释 1 处", out.getvalue())


class RawRegionTests(unittest.TestCase):
    header = "address,size,local,original"
    base = [header, "0x00001000,10,1,1", "0x00001100,10,0,1", "0x00001200,10,0,0"]

    def test_path_and_identity_even_if_total_increases(self):
        rows = [region(0x1200), region(0x1100), region(pointer=4)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertFalse(check_raw_regions(self.base, rows, False, detail=True))
        self.assertIn("保留 0 个，新增 2 个，失去 1 个", out.getvalue())
        self.assertIn("原始内容退化 0x00001000", out.getvalue())
        self.assertIn("新增原始匹配 0x00001200", out.getvalue())

    def test_original_path_requires_extra_interval(self):
        rows = [region(0x1200, pointer=4), region(0x1100, pointer=4), region(moved=8, target=8)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertTrue(check_raw_regions(self.base, rows, False))
            self.assertFalse(check_raw_regions(self.base, rows, True))
        self.assertIn("原始内容退化 0x00001100", out.getvalue())

    def test_local_path_can_have_its_own_match(self):
        lines = self.base.copy()
        lines[3] = "0x00001200,10,1,0"
        rows = [region(), region(0x1100), region(0x1200, pointer=4)]
        with redirect_stdout(io.StringIO()):
            self.assertTrue(check_raw_regions(lines, rows, True))
            self.assertFalse(check_raw_regions(lines, rows, False))

    def test_refuse_partial_or_ambiguous_coverage(self):
        head, a, b, c = self.base
        rows = [region(), region(0x1100), region(0x1200)]
        for lines in ([], [a, b, c], [head, a, b], [head, a, b, c, c],
                      [head, a, a, c], [head, b, a, c], [head, a, b, "0x00001200,11,0,0"],
                      [head, a, b, "0x00001200,10,0,2"], [head, a, b, "0x00001200,10,0"]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                check_raw_regions(lines, rows, False)
        for invalid in ([], rows[:2] + [rows[0]]):
            with self.subTest(rows=invalid), self.assertRaises(ValueError):
                check_raw_regions(self.base, invalid, True)

    def test_empty_requirement_is_not_a_pass(self):
        with self.assertRaisesRegex(ValueError, "没有已验收"):
            check_raw_regions([self.header, "0x00001000,10,0,1"], [region()], False)


class LayoutTests(unittest.TestCase):
    def test_target_groups_require_a_single_cause(self):
        a = region(target=8)
        b = region(0x1100, moved=-16, pointer=8, target=-16)
        c = region(0x1200, target=8)
        rest = [region(0x1300), region(0x1400, moved=8), region(0x1500, moved=8, target=16),
                region(0x1600, pointer=8, target=8)]
        self.assertEqual(group_targets([b, a, c] + rest),
                         [((0x800, 0x808), [a, c]), ((0x403000, 0x403008), [b])])

    def test_target_groups_count_repeated_uses_once_per_region(self):
        old, a = sample(0x1000, 0x800, 0x800)
        new, b = sample(0x1000, 0x901, 0x901)
        rows = [region(0x1100, target=0x101), explain(0x1000, 0x1000, "重复", old, new, a, b, (1,))]
        with redirect_stdout(io.StringIO()) as out:
            report_targets(rows, True)
        self.assertIn("目标 00000800 → 00000901（+257 B），2 个区间，3 个字段，不同 6 B", out.getvalue())
        self.assertIn("来源 00001000 00001100", out.getvalue())

    def test_target_groups_distinguish_destinations_and_limit_summary(self):
        rows = [region(0x1000 + 16 * i, target=i) for i in range(6, 0, -1)]
        for detail, count in ((False, 5), (True, 6)):
            with redirect_stdout(io.StringIO()) as out:
                report_targets(rows, detail)
            text = out.getvalue()
            self.assertIn("共 6 个，涉及 6 组目标地址", text)
            self.assertEqual(text.count("目标 00000800"), count)
            self.assertEqual("00000806" in text, detail)
        with redirect_stdout(io.StringIO()) as out:
            report_targets([region()], False)
        self.assertEqual(out.getvalue(), "")

    def test_regression_explains_both_ends_from_previous_build(self):
        before = region(moved=32, target=32)
        after = region(moved=80, pointer=-4, target=24)
        with redirect_stdout(io.StringIO()) as out:
            self.assertFalse(check_progress([before], [after]))
        text = out.getvalue()
        self.assertIn("0x00001000+0x6 相对分支，区间移动 +48 B", text)
        self.assertIn("目标 0x00000820 → 0x00000818（-8 B），编码变化 -56", text)
        self.assertIn("0x00001000+0x1 绝对地址", text)
        self.assertIn("目标 0x00403000 → 0x00402ffc（-4 B），编码变化 -4", text)

    def test_gain_reverses_the_field_change_without_reversing_time(self):
        before = region(moved=80, pointer=-4, target=24)
        after = region(moved=32, target=32)
        with redirect_stdout(io.StringIO()) as out:
            self.assertTrue(check_progress([before], [after], detail=True))
        text = out.getvalue()
        self.assertIn("目标 0x00000818 → 0x00000820（+8 B），编码变化 +56", text)
        self.assertIn("目标 0x00402ffc → 0x00403000（+4 B），编码变化 +4", text)
        self.assertEqual(text.count("编码变化"), 2)

    def test_detail_explains_each_lost_region_once(self):
        old = [region(), region(0x1100)]
        new = [region(0x1100, target=12), region(moved=8)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertFalse(check_progress(old, new, detail=True))
        text = out.getvalue()
        self.assertEqual(text.count("编码变化"), 2)
        self.assertIn("区间移动 +8 B，目标 0x00000800 → 0x00000800（+0 B），编码变化 -8", text)
        self.assertIn("区间移动 +0 B，目标 0x00000800 → 0x0000080c（+12 B），编码变化 +12", text)

    def test_transition_requires_one_matching_side_and_consistent_delta(self):
        changed = region(target=4)
        for a, b in ((region(), region()), (changed, changed)):
            with self.assertRaisesRegex(ValueError, "仅一侧"):
                explain_transition(a, b)
        bad = replace(changed, changes=(replace(changed.changes[0], delta=8),))
        with self.assertRaisesRegex(ValueError, "编码不符"):
            explain_transition(region(), bad)

    def test_progress_checks_membership_even_if_counts_match(self):
        old = [region(), region(0x1100, pointer=4)]
        new = [region(0x1100), region(pointer=8)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertFalse(check_progress(old, new, detail=True))
        text = out.getvalue()
        self.assertIn("原始内容相同 1 → 1 个区间，新增 1 个，失去 1 个", text)
        self.assertIn("新增原始内容相同 00001100", text)
        self.assertIn("失去原始内容相同 00001000", text)
        self.assertIn("首个区间 0x00001000", text)

    def test_progress_distinguishes_position_and_contents(self):
        old = [region(), region(0x1100, pointer=4)]
        new = [region(0x1100), region(moved=16, target=16)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertTrue(check_progress(old, new))
        self.assertIn("同址 2 → 1", out.getvalue())
        self.assertIn("原始内容相同 1 → 2", out.getvalue())

    def test_progress_uses_original_address_not_alias(self):
        row = region()
        with redirect_stdout(io.StringIO()):
            self.assertTrue(check_progress([row], [replace(row, label="另一名称")]))

    def test_progress_rejects_different_coverage(self):
        row = region()
        for old, new in (([], []), ([row], []), ([row], [row, row]), ([row, row], [row]),
                         ([row], [region(0x1100)]), ([row], [replace(row, size=11)]),
                         ([row], [replace(row, fields=1)])):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                check_progress(old, new)

    def test_unchanged_encoding_after_common_shift(self):
        row = region(moved=32, target=32)
        self.assertEqual((row.fields, row.size, row.changes), (2, 10, ()))

    def test_backward_branch_source_shift(self):
        c, = region(moved=16).changes
        self.assertTrue(c.relative)
        self.assertEqual((c.offset, c.delta, c.target, c.destination, c.different), (6, -16, 0x800, 0x800, 1))

    def test_absolute_change_counts_bytes_and_not_source_shift(self):
        c, = region(moved=32, pointer=0x101, target=32).changes
        self.assertFalse(c.relative)
        self.assertEqual((c.delta, c.different), (0x101, 2))

    def test_wrong_target_despite_matching_bytes(self):
        code, refs = sample(0x1000, 0x403000, 0x0800)
        with self.assertRaisesRegex(ValueError, "目标不符"):
            explain(0x1000, 0x1010, "错位", code, code, refs, refs, (1,))

    def test_unexplained_literal(self):
        code, refs = sample(0x1000, 0x403000, 0x0800)
        with self.assertRaisesRegex(ValueError, "字段之外"):
            explain(0x1000, 0x1000, "常量", code, b"X" + code[1:], refs, refs, (1,))

    def test_overlapping_or_truncated_fields(self):
        for refs in ({0: 0, 3: 0}, {5: 0}, {-1: 0}):
            with self.subTest(refs=refs), self.assertRaisesRegex(ValueError, "重叠或越界"):
                explain(0, 0, "范围", bytes(8), bytes(8), refs, refs, refs.keys())

    def test_different_fields_or_length(self):
        for new, refs, absolute in ((bytes(5), {0: 0}, (0,)), (bytes(4), {}, (0,)), (bytes(4), {0: 0}, (1,))):
            with self.subTest(refs=refs), self.assertRaisesRegex(ValueError, "不对应"):
                explain(0, 0, "范围", bytes(4), new, {0: 0}, refs, absolute)

    def test_summary_and_single_field_details(self):
        rows = [region(), region(0x1100, moved=8), region(0x1200, pointer=1),
                region(0x1300, pointer=1, target=1)]
        with redirect_stdout(io.StringIO()) as out:
            report(rows, {row.built: row.original for row in rows}, 0x1200, True)
        text = out.getvalue()
        self.assertIn("4 个区间，原始内容相同 1，仅相对分支不同 1，仅绝对地址不同 1，两类都有 1", text)
        self.assertIn("8 个地址字段，变化 4 个（相对 2，绝对 2）", text)
        self.assertEqual(text.count("单字段 "), 2)

    def test_missing_duplicate_or_wrong_region(self):
        row = region()
        for rows, ranges in (([], {0x1000: 0x1000}), ([row], {0x1000: 0x1010}),
                             ([row, row], {0x1000: 0x1000, 0x1100: 0x1100})):
            with self.subTest(ranges=ranges), self.assertRaises(ValueError):
                report(rows, ranges, 0x1100)


if __name__ == "__main__":
    unittest.main()
