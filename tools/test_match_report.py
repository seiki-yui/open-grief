"""与原版文件无关的 x86 比对回归测试。"""

import struct
import unittest

from match_report import (address_operands, boost_header, check_baseline, input_format, jump_tables,
                          known_refs, mask_func, read_initialized)


class BaselineTests(unittest.TestCase):
    def test_read_linked_header_only(self):
        suffix = b"\\boost/exception/detail/exception_ptr.hpp"
        path = b"C:\\lib" + suffix
        outside = b"D:\\other" + suffix + b"\0"
        data = outside + (path + b"\0") * 2 + outside
        size = 2 * (len(path) + 1)
        section = {"name": ".rdata", "va": 0x2000, "rptr": len(outside), "vsz": size,
                   "rsz": size + len(outside)}
        pe = {"image_base": 0x400000, "sections": [section]}
        self.assertEqual(boost_header(data, pe), path)
        section["vsz"] = section["rsz"]
        with self.assertRaises(ValueError):
            boost_header(data, pe)
        section["vsz"] = len(path)
        with self.assertRaises(ValueError):
            boost_header(data, pe)

    def test_path_specific_raw_names(self):
        lines = ["A\tRAW\n", "B\tRAW-ORIGINAL\n", "C\n"]
        self.assertEqual(check_baseline(lines, set("ABC"), {"A"}, False), ([], []))
        self.assertEqual(check_baseline(lines, set("ABC"), {"A"}, True), ([], ["B"]))
        # 新增 RAW 不能抵消已验收函数的退化。
        self.assertEqual(check_baseline(lines, set("ABC"), set("BC"), True), ([], ["A"]))
        self.assertEqual(check_baseline(lines, set("AC"), set("AB"), True), (["B"], []))

    def test_bad_baseline(self):
        for lines in ([], [""], ["A", "A\tRAW"], ["A\t"], ["A\tRAWW"], ["A\tRAW\tRAW"]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                check_baseline(lines, set(), set(), True)


class MaskTests(unittest.TestCase):
    def mask(self, code, relocs=()):
        return mask_func(bytes.fromhex(code), 0x401000, 0x400000, set(relocs))

    def test_operands_are_not_opcodes(self):
        for code in ("0f 85 e8 00 00 00 c3", "b8 e9 00 00 00 c3", "ff 15 e8 80 43 00 c3"):
            self.assertEqual(self.mask(code), list(bytes.fromhex(code)))

    def test_rel32(self):
        for opcode in ("e8", "e9"):
            self.assertEqual(self.mask(opcode + " 20 00 00 00 c3")[1:5], [None] * 4)
            self.assertEqual(self.mask(opcode + " 00 00 00 00 c3")[1:5], [0] * 4)

    def test_masks_must_be_symmetric(self):
        code = "ff 15 e8 80 43 00 c3"
        self.assertNotEqual(self.mask(code), self.mask(code, range(0x1002, 0x1006)))

    def test_adjacent_addresses(self):
        # mov dword ptr [地址], 地址。两项连续的 HIGHLOW 不能被视作一个字段。
        code = bytes.fromhex("c7 05 00 20 40 00 00 30 40 00 c3")
        self.assertEqual(address_operands(code, 0x401000, 0x400000, set(range(0x1002, 0x100a))),
                         {2: 0x402000, 6: 0x403000})
        with self.assertRaises(ValueError):
            address_operands(code, 0x401000, 0x400000, set(range(0x1002, 0x1009)))

    def test_overlap_and_internal_call(self):
        with self.assertRaises(ValueError):
            self.mask("e8 20 00 00 00 c3", range(0x1001, 0x1005))
        code = bytes.fromhex("e8 fb ff ff ff c3")
        self.assertEqual(address_operands(code, 0x401000, 0x400000, set()), {})

    def test_reject_partial_instruction(self):
        with self.assertRaises(ValueError):
            self.mask("55 e8 a2 ae")

    def test_known_targets(self):
        code = bytes.fromhex("ff 15 e8 80 43 00 e8 20 00 00 00 c3")
        pe = {"image_base": 0x400000, "iat_names": {0x4380e8: "KERNEL32.dll!GetFileSize"}}
        refs = known_refs(code, 0x401000, pe, set(range(0x1002, 0x1006)), {0x40102b: "sample"})
        self.assertEqual(refs, {2: "KERNEL32.dll!GetFileSize", 7: "sample"})

    def test_callback_address(self):
        code = bytes.fromhex("68 50 1f 40 00 c3")
        pe = {"image_base": 0x400000, "iat_names": {}}
        refs = known_refs(code, 0x401000, pe, set(range(0x1001, 0x1005)), {0x401f50: "callback"})
        self.assertEqual(refs, {1: "callback"})


class DataTests(unittest.TestCase):
    def test_member_offsets(self):
        def refs(base, offset):
            code = b"\xa1" + struct.pack("<I", base + offset) + b"\xc3"
            pe = {"image_base": 0x400000, "iat_names": {}}
            return known_refs(code, 0x401000, pe, set(range(0x1001, 0x1005)),
                              {}, [(base, 0x154, "input")])

        self.assertEqual(refs(0x440000, 8), {1: "input+0x8"})
        self.assertEqual(refs(0x440000, 8), refs(0x450000, 8))
        self.assertNotEqual(refs(0x440000, 8), refs(0x450000, 12))
        self.assertEqual(refs(0x440000, 0x154), {})

    def decode(self, va, guid, offset=4, count=2):
        data = struct.pack("<6I", 24, 16, 2, 20, count, va + 24)
        data += struct.pack("<4I", va + 56, offset, 3, 0)
        data += struct.pack("<4I", 0, 12, 12, 0) + guid
        pe = {"image_base": 0x400000,
              "sections": [{"va": va - 0x400000, "rsz": len(data), "rptr": 0}]}
        return input_format(data, pe, va)

    def test_format_relocation_and_identity(self):
        sample = self.decode(0x410000, bytes(16))
        self.assertEqual(sample, self.decode(0x420000, bytes(16)))
        self.assertIsNone(sample[2][1][0])
        self.assertNotEqual(sample, self.decode(0x410000, bytes(range(16))))
        self.assertNotEqual(sample, self.decode(0x410000, bytes(16), offset=8))

    def test_truncated_table(self):
        with self.assertRaises(ValueError):
            self.decode(0x410000, bytes(16), count=4)

    def test_uninitialized_tail(self):
        pe = {"image_base": 0x400000, "sections": [{"va": 0x1000, "rsz": 4, "rptr": 0}]}
        with self.assertRaises(ValueError):
            read_initialized(bytes(16), pe, 0x401002, 4)


class JumpTableTests(unittest.TestCase):
    def decode(self, va, offsets, table_delta=0):
        code = b"\xff\x24\x8d" + struct.pack("<I", va + 12 + table_delta) + b"\x90\xc3"
        data = code + bytes(3) + b"".join(struct.pack("<I", va + off) for off in offsets)
        pe = {"image_base": 0x400000,
              "sections": [{"va": va - 0x400000, "vsz": len(data), "rptr": 0}]}
        relocs = set(range(va + 12 - pe["image_base"], va + len(data) - pe["image_base"]))
        return jump_tables(data, pe, code, va, relocs)

    def test_preserve_order_and_duplicates(self):
        original = self.decode(0x401000, [0, 7, 7, 8])
        self.assertEqual(original, {0: [0, 7, 7, 8]})
        self.assertEqual(original, self.decode(0x402000, [0, 7, 7, 8]))
        self.assertNotEqual(original, self.decode(0x402000, [0, 7, 8, 7]))

    def test_wrong_pointer_and_invalid_destination(self):
        original = self.decode(0x401000, [0, 7, 7, 8])
        self.assertNotEqual(original, self.decode(0x401000, [0, 7, 7, 8], 4))
        self.assertNotEqual(original, self.decode(0x401000, [0, 7, 1, 8]))


if __name__ == "__main__":
    unittest.main()
