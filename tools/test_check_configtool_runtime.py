"""全代码段检查的合成反例。只操作内存中的短字节串。"""

from contextlib import redirect_stdout
import io
import struct
import unittest

from check_configtool_runtime import (
    AddressPairs, Interval, check_code_offsets, exception_tables, find_candidates,
    link_table, literals, offsets, operands, resolve, zero_fill_records,
)
from test_check_ltcg import image, pointer


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        self.old, self.new = image(), image()
        self.pairs = AddressPairs()

    def test_pairs_reject_split_or_merge(self):
        self.pairs.add(1, 2)
        self.pairs.add(1, 2)
        for pair in [(1, 3), (3, 2)]:
            with self.assertRaises(ValueError):
                self.pairs.add(*pair)

    def test_candidate_requires_fixed_bytes_and_branch_destination(self):
        body = b"\xe8" + struct.pack("<i", 0x180 - 0x105) + b"\xc3"
        block = Interval("f", body, (), {1: 0x180}, {})
        self.pairs.add(0x180, 0x180)
        self.assertEqual(dict(find_candidates(block, body, 0x100, [], self.pairs)),
                         {0x100: {1: 0x180}})
        for other in (body[:-1] + b"\x90", b"\xe8\x00" + body[2:]):
            self.assertFalse(list(find_candidates(block, other, 0x100, [], self.pairs)))
        self.assertFalse(list(find_candidates(block, body, 0x100, [0x101], self.pairs)))

    def test_overlapping_or_truncated_fields(self):
        for fields in ({1: 4, 3: 4}, {3: 4}):
            with self.assertRaises(ValueError):
                literals(bytes(6), fields)
        for relocs in ([0xff], [0x103]):
            with self.assertRaises(ValueError):
                offsets(relocs, 0x100, 5)

    def test_cannot_guess_between_identical_occurrences(self):
        block = Interval("f", b"\xc3", (), {}, {0x110: {}, 0x170: {}})
        entries = {0x100: block}
        with self.assertRaisesRegex(ValueError, "2 个候选"):
            resolve(self.old, self.new, self.pairs, entries)
        self.pairs.add(0x100, 0x170)
        resolve(self.old, self.new, self.pairs, entries)
        self.assertEqual(set(block.candidates), {0x170})

    def test_overlapping_entries(self):
        entries = {
            0x100: Interval("f", b"\x90\xc3", (), {}, {0x110: {}}),
            0x120: Interval("g", b"\xc3", (), {}, {0x111: {}}),
        }
        with self.assertRaisesRegex(ValueError, "重叠"):
            resolve(self.old, self.new, self.pairs, entries)

    def test_internal_reference_must_preserve_offset(self):
        self.pairs.add(0x115, 0x146)
        with self.assertRaisesRegex(ValueError, "偏移"):
            check_code_offsets(self.pairs, (0x100, 0x200), {0x110: 0x140})

    def test_matching_offset_cannot_cross_original_block(self):
        self.pairs.add(0x128, 0x158)
        with self.assertRaisesRegex(ValueError, "偏移"):
            check_code_offsets(self.pairs, (0x100, 0x200), {0x110: 0x140, 0x150: 0x150})

    def test_data_after_table_is_compared_without_decoding(self):
        for i, target in enumerate((0x100, 0x100, 0x100)):
            pointer(self.new, 0x104 + i * 4, target)
        self.new.data[0x100:0x104] = b"\xc3\x90\x90\x90"
        self.new.data[0x110:0x115] = b"\xe8\x01\x02\x03\x04"
        body = self.new.read(0x100, 0x15)
        refs = operands(self.new, 0x100, body, (4, 8, 12))
        self.assertEqual(refs, {4: 0x100, 8: 0x100, 12: 0x100})
        self.assertIn((16, body[16:]), literals(body, refs))

    def test_exception_record_and_unwind_target(self):
        for img, handler in ((self.old, 0x150), (self.new, 0x140)):
            struct.pack_into("<II", img.data, 0x200, 0x19930522, 1)
            pointer(img, 0x208, 0x230)
            pointer(img, 0x234, handler)
        self.assertEqual(exception_tables(self.old, 0x200), [(0x200, 36), (0x230, 8)])
        link_table(self.old, self.new, self.pairs, 0x230, 0x230, 8)
        self.assertEqual(self.pairs.forward[0x140], 0x150)
        self.new.data[0x230] = 1
        with self.assertRaisesRegex(ValueError, "非指针"):
            link_table(self.old, self.new, self.pairs, 0x230, 0x230, 8)


class ZeroFillTest(unittest.TestCase):
    def setUp(self):
        self.old, self.new = image(), image()
        for img in (self.old, self.new):
            img.pe["sections"][2]["vsz"] = 0x200
        self.before = [(0x420, 16, "named")]
        self.after = [(0x450, 16, "named")]
        self.locals = [(0x440, 16, "local", "")]

    def compare(self, refs):
        pairs = AddressPairs()
        for x, y in refs:
            pairs.add(x, y)
        with redirect_stdout(io.StringIO()):
            return zero_fill_records(self.old, self.new, pairs, self.before, self.after, self.locals)

    def test_local_inferred_from_member_and_named_from_map(self):
        refs = [(0x454, 0x424), (0x474, 0x444), (0x47c, 0x44c), (0x490, 0x490)]
        self.assertEqual(self.compare(refs), [((0x450, 16), (0x420, 16)), ((0x470, 16), (0x440, 16))])

    def test_conflicting_members_and_same_address(self):
        for ref in ((0x478, 0x44c), (0x454, 0x428), (0x450, 0x450), (0x420, 0x420)):
            with self.subTest(ref=ref), self.assertRaisesRegex(ValueError, "成员偏移"):
                self.compare([(0x474, 0x444), ref])

    def test_overlap_in_either_image(self):
        with self.assertRaisesRegex(ValueError, "重建补零区重叠"):
            self.compare([(0x45c, 0x444)])
        self.locals = [(0x42c, 8, "local", "")]
        with self.assertRaisesRegex(ValueError, "原版补零区对象重叠"):
            self.compare([(0x470, 0x42c)])

    def test_out_of_bounds_or_missing_local(self):
        for refs in ([], [(0x400, 0x444)], [(0x4fc, 0x444)]):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                self.compare(refs)
        self.after = [(0x3f8, 16, "named")]
        with self.assertRaisesRegex(ValueError, "超出补零区"):
            self.compare([(0x474, 0x444)])

    def test_unknown_targets_must_not_move(self):
        for ref in ((0x490, 0x480), (0x490, 0x380), (0x380, 0x490)):
            with self.subTest(ref=ref), self.assertRaisesRegex(ValueError, "缺少对应对象"):
                self.compare([(0x474, 0x444), ref])

    def test_different_zero_fill_boundaries(self):
        self.new.pe["sections"][2]["rsz"] += 4
        with self.assertRaisesRegex(ValueError, "边界"):
            self.compare([(0x474, 0x444)])

    def test_missing_named_object_reference(self):
        with self.assertRaisesRegex(ValueError, "named 缺少补零区引用"):
            self.compare([(0x474, 0x444)])


if __name__ == "__main__":
    unittest.main()
