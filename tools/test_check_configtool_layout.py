"""用合成代码核对绝对地址、相对分支和单字段统计。"""

from contextlib import redirect_stdout
import io
import struct
import unittest

from check_configtool_layout import explain, report


def sample(start, pointer, target):
    code = struct.pack("<BIBi", 0x68, pointer, 0xe8, target - start - 10)
    return code, {1: pointer, 6: target}


def region(start=0x1000, moved=0, pointer=0, target=0):
    old, a = sample(start, 0x403000, 0x0800)
    new, b = sample(start + moved, 0x403000 + pointer, 0x0800 + target)
    return explain(start, start + moved, "示例", old, new, a, b, (1,))


class LayoutTests(unittest.TestCase):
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
