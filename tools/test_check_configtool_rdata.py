"""只读节的正反例。样本均在内存中建立，不需要原件。"""

from contextlib import redirect_stdout
import io
import struct
import unittest

from check_configtool_rdata import (
    check_all_relocations, check_handlers, check_rdata, check_targets, gaps, handlers,
    throw_tables, xdata,
)
from check_configtool_runtime import AddressPairs
from test_check_ltcg import image, pointer


def sample(first, second):
    img = image()
    img.data[0x100:0x200] = b"\xcc" * 256
    for start in (first, second):
        img.data[start:start + 12] = bytes(12)
    img.pe.update(timestamp=1234, dds={
        "Debug": (0x200, 28), "LoadConfig": (0x240, 64),
        "Import": (0x2d0, 20), "BaseReloc": (0x3c0, 12),
    })
    struct.pack_into("<7I", img.data, 0x200, 0, 1234, 0, 2, 28, 0x220, 0x220)
    img.data[0x220:0x224] = b"RSDS"
    struct.pack_into("<II", img.data, 0x280, 0x290, 2)
    struct.pack_into("<II", img.data, 0x290, *sorted((first, second)))
    pointer(img, 0x23c, first)
    pointer(img, 0x2ac, second)
    struct.pack_into("<IIHH", img.data, 0x3c0, 0, 12, 0x323c, 0x32ac)
    return img


class ReadonlyTests(unittest.TestCase):
    def setUp(self):
        self.old, self.new = sample(0x120, 0x150), sample(0x180, 0x130)
        self.ranges = {0x180: 0x120, 0x130: 0x150}
        self.pairs = self.code_pairs()

    def code_pairs(self):
        pairs = AddressPairs()
        for x, y in self.ranges.items():
            pairs.add(x, y)
        return pairs

    def compare(self):
        with redirect_stdout(io.StringIO()):
            check_rdata(self.old, self.new, self.code_pairs(), self.ranges, [])

    def test_moved_handlers_and_metadata(self):
        self.new.pe["timestamp"] = 4567
        struct.pack_into("<I", self.new.data, 0x204, 4567)
        self.new.data[0x224:0x238] = bytes(range(20))
        self.compare()

    def test_timestamp_and_fixed_bytes(self):
        for offset in (0x204, 0x220, 0x238, 0x268, 0x29f, 0x2b0, 0x2ff):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                self.new.data[offset] ^= 1
                self.compare()
            self.new.data[offset] ^= 1

    def test_handler_set_order_and_duplicate(self):
        for entries in ((0x180, 0x130), (0x130, 0x130)):
            struct.pack_into("<II", self.new.data, 0x290, *entries)
            with self.assertRaisesRegex(ValueError, "严格升序"):
                handlers(self.new, 0x290, 2)
        struct.pack_into("<II", self.new.data, 0x290, 0x130, 0x170)
        with self.assertRaisesRegex(ValueError, "处理器"):
            check_handlers(self.old, self.new, self.pairs, 0x290, 2)

    def test_targets_and_relocation_positions(self):
        pointer(self.new, 0x23c, 0x130)
        with self.assertRaisesRegex(ValueError, "对应冲突"):
            self.compare()
        pointer(self.new, 0x23c, 0x180)
        struct.pack_into("<H", self.new.data, 0x3ca, 0x32a8)
        with self.assertRaisesRegex(ValueError, "重定位位置"):
            self.compare()

    def add_fields(self):
        for img, first, second in ((self.old, 0x120, 0x150), (self.new, 0x180, 0x130)):
            pointer(img, first + 2, second + 1)
            pointer(img, 0x308, first)
            img.pe["dds"]["BaseReloc"] = (0x3c0, 16)
            struct.pack_into("<II4H", img.data, 0x3c0, 0, 16, 0x3002 + first, 0x323c, 0x32ac, 0x3308)

    def test_all_fields_include_code_and_data(self):
        self.add_fields()
        self.compare()
        counts = check_all_relocations(self.old, self.new, self.pairs, self.ranges, [(0x200, 0x200, 256)])
        self.assertEqual(counts, {".text": (1, 1, 1), ".rdata": (2, 0, 2), ".data": (1, 0, 1)})

    def test_same_count_wrong_field(self):
        self.add_fields()
        for offset, value in ((0x3c8, 0x3183), (0x3ce, 0x330c)):
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, "重定位位置"):
                old = struct.unpack_from("<H", self.new.data, offset)[0]
                struct.pack_into("<H", self.new.data, offset, value)
                self.compare()
            struct.pack_into("<H", self.new.data, offset, old)

    def test_first_relocation_difference_in_moved_code(self):
        self.add_fields()
        for offset, side in ((1, "重建"), (3, "原版")):
            with self.subTest(offset=offset):
                struct.pack_into("<H", self.new.data, 0x3c8, 0x3180 + offset)
                first = min(offset, 2)
                with self.assertRaisesRegex(
                    ValueError,
                    rf"首处偏移 \+0x{first} 仅{side}有 HIGHLOW"
                    rf"（原版 0x{0x120 + first:08x}，重建 0x{0x180 + first:08x}）",
                ):
                    self.compare()

    def test_missing_last_relocation_after_shared_prefix(self):
        self.add_fields()
        struct.pack_into("<H", self.new.data, 0x3ce, 0)
        with self.assertRaisesRegex(ValueError, r"\.data .*首处偏移 \+0x8 仅原版有 HIGHLOW"):
            self.compare()

    def test_same_count_wrong_pointer(self):
        self.add_fields()
        pointer(self.new, 0x308, 0x130)
        with self.assertRaisesRegex(ValueError, "对应冲突"):
            self.compare()
        pointer(self.new, 0x308, 0x180)
        pointer(self.new, 0x182, 0x132)
        with self.assertRaisesRegex(ValueError, "偏移不同"):
            self.compare()

    def test_overlapping_and_unexplained_fields(self):
        for value in (0x323e, 0x3204, 0x3290, 0x31a0):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "重叠|未归入"):
                for img in (self.old, self.new):
                    struct.pack_into("<H", img.data, 0x3ca, value)
                self.compare()

    def test_no_overlapping_or_partial_coverage(self):
        self.assertEqual(list(gaps([(2, 4), (2, 4), (9, 1)], 1, 12)), [(1, 1), (6, 3), (10, 2)])
        for spans in ([(2, 4), (3, 3)], [(1, 1)], [(7, 3)], [(4, 0)]):
            with self.assertRaises(ValueError):
                list(gaps(spans, 2, 9))

    def test_throw_types_can_move_and_be_shared(self):
        for img, types in ((self.old, (0x240, 0x25c)), (self.new, (0x25c, 0x240))):
            pointer(img, 0x20c, 0x210)
            struct.pack_into("<I", img.data, 0x210, 3)
            for i, target in enumerate((*types, types[0])):
                pointer(img, 0x214 + i * 4, target)
        symbols = [(0x200, "__TI3?AVx@@")]
        with self.assertRaisesRegex(ValueError, "代码引用"):
            xdata(self.old, self.new, self.pairs, symbols, 0x200, 0x280)
        self.pairs.add(0x200, 0x200)
        records, f, t = xdata(self.old, self.new, self.pairs, symbols, 0x200, 0x280)
        self.assertEqual((f, t), (0, 1))
        self.assertEqual(self.pairs.forward[0x240], 0x25c)
        self.assertEqual(sum(size for (_, size), _ in records), 0x80)
        with self.assertRaisesRegex(ValueError, "类型数"):
            throw_tables(self.new, 0x200, 4)

    def test_unexplained_targets_rejected(self):
        self.pairs.add(0x450, 0x460)
        with self.assertRaisesRegex(ValueError, "对应记录"):
            check_targets(self.pairs, (0x100, 0x200), self.ranges, [])
        records = [((0x450, 8), (0x460, 8))]
        check_targets(self.pairs, (0x100, 0x200), self.ranges, [], records)
        self.pairs.add(0x454, 0x454)
        with self.assertRaisesRegex(ValueError, "偏移不同"):
            check_targets(self.pairs, (0x100, 0x200), self.ranges, [], records)
        for x, y in ((0x230, 0x270), (0x490, 0x350)):
            pairs = AddressPairs()
            pairs.add(x, y)
            with self.assertRaisesRegex(ValueError, "对应记录"):
                check_targets(pairs, (0x100, 0x200), self.ranges, [], records)

    def test_same_address_cannot_hide_changed_throw_reference(self):
        records = [((0x210, 28), (0x240, 28)), ((0x240, 28), (0x210, 28))]
        self.pairs.add(0x214, 0x214)
        with self.assertRaisesRegex(ValueError, "偏移不同"):
            check_targets(self.pairs, (0x100, 0x200), self.ranges, records)


if __name__ == "__main__":
    unittest.main()
