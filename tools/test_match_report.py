"""与原版文件无关的 x86 比对回归测试。"""

import struct
import unittest

from match_report import jump_tables, known_refs, mask_func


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
