"""使用合成的节、符号和调用关系测试 LTCG 比对，不依赖游戏文件。"""

import struct
import unittest

from check_ltcg import Image, check_references, check_starts, locate, read_block, rtti, string_at


def image(code=b"\xc3"):
    # 三段均以固定的小范围数据模拟，地址以 0 为基址。
    sections = [
        dict(name=name, va=offset, vsz=256, rptr=offset, rsz=256)
        for name, offset in ((".text", 0x100), (".rdata", 0x200), (".data", 0x300))
    ]
    buf = bytearray(0x400)
    buf[0x100:0x100 + len(code)] = code
    return Image(buf, {"sections": sections, "image_base": 0, "iat_names": {}}, set())


def pointer(img, address, dest):
    struct.pack_into("<I", img.data, address, dest)
    img.relocs.update(range(address, address + 4))


class BlockTests(unittest.TestCase):
    def test_folded_aliases(self):
        symbols = [(0x110, "alias"), (0x110, "primary"), (0x110, "primary")]
        target = [(0x100, 4, "f", "^primary$")]
        self.assertEqual(locate(symbols, target), {0x100: 0x110})
        with self.assertRaises(ValueError):
            locate(symbols, target + [(0x120, 4, "g", "^alias$")])
        with self.assertRaises(ValueError):
            locate(symbols + [(0x120, "primary")], target)

    def test_missing_or_extra_start(self):
        for actual in ({0x100}, {0x100, 0x110, 0x120}):
            with self.assertRaises(ValueError):
                check_starts({0x100, 0x120}, actual)

    def test_padding_and_inline_catch(self):
        img = image(bytes.fromhex("c3 33 c0 c3 cc cc"))
        block = read_block(img, 0x100, 0x106, {}, {}, [])
        self.assertEqual(block.padding, 2)
        self.assertEqual(len(block.body), 4)
        with self.assertRaises(ValueError):
            read_block(img, 0x104, 0x106, {}, {}, [])

    def test_different_destination_with_identical_mask(self):
        def call(target):
            img = image(b"\xe8" + struct.pack("<i", target - 0x105) + b"\xc3")
            return read_block(img, 0x100, 0x106, {0x150: "A", 0x160: "B"}, {}, [])
        a, b = call(0x150), call(0x160)
        self.assertEqual(a.masked, b.masked)
        self.assertEqual(a.differences(b), ["已知引用"])

    def test_table_padding_is_compared(self):
        def sample(padding):
            img = image(b"\xff\x24\x85" + struct.pack("<I", 0x108) + padding)
            pointer(img, 0x103, 0x108)
            for slot in range(0x108, 0x118, 4):
                pointer(img, slot, 0x100)
            return read_block(img, 0x100, 0x118, {}, {}, [])
        self.assertEqual(sample(b"\x90").differences(sample(b"\xcc")), ["跳转表前对齐"])

    def test_class_and_slot_index(self):
        img = image()
        img.data[0x308:0x310] = b".?AVX@@\0"
        pointer(img, 0x300, 0x2f0)
        pointer(img, 0x20c, 0x300)
        pointer(img, 0x220, 0x200)
        pointer(img, 0x224, 0x110)
        pointer(img, 0x228, 0x100)
        names, slots = rtti(img)
        self.assertEqual(slots[0x100], [(names[0x224], 1)])
        a = read_block(img, 0x100, 0x101, names, slots, [])
        pointer(img, 0x224, 0x100)
        pointer(img, 0x228, 0x110)
        names, slots = rtti(img)
        b = read_block(img, 0x100, 0x101, names, slots, [])
        self.assertEqual(a.differences(b), ["虚表槽位"])
        img.relocs.remove(0x20d)
        self.assertFalse(rtti(img)[1])


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.old = image()
        self.new = image()
        for img in (self.old, self.new):
            img.pe["sections"][2]["vsz"] = 0x200
        self.symbols = [(0x110, "owner"), (0x110, "alias"), (0x1a0, "__ehhandler$alias")]

    def check(self, a, b, locals_=(), literals=None):
        def block(img, va, targets):
            for i, target in enumerate(targets):
                img.data[va + i * 5] = 0x68
                pointer(img, va + i * 5 + 1, target)
            return {0x100: read_block(img, va, va + 5 * len(targets), {}, {}, [])}
        return check_references(
            self.old, self.new, block(self.old, 0x100, a), block(self.new, 0x110, b),
            {0x100: 0x110}, self.symbols, locals_, literals or {}, [],
        )

    def test_internal_offset_and_handler_owner(self):
        self.assertEqual(self.check([0x105, 0x180], [0x115, 0x1a0]), (2, 2))
        with self.assertRaises(ValueError):
            self.check([0x105, 0x180], [0x116, 0x1a0])
        with self.assertRaises(ValueError):
            self.check([0x180], [0x1a1])

    def test_member_bases_and_bounds(self):
        local = [(0x420, 16, "object", "")]
        self.assertEqual(self.check([0x420, 0x42c], [0x440, 0x44c], local), (2, 2))
        for targets in ([0x440, 0x448], [0x310, 0x31c], [0x4fc, 0x508]):
            with self.assertRaises(ValueError):
                self.check([0x420, 0x42c], targets, local)

    def test_aliases_and_literal(self):
        with self.assertRaises(ValueError):
            self.check([0x210, 0x220], [0x230, 0x230])
        with self.assertRaises(ValueError):
            self.check([0x210, 0x210], [0x230, 0x240])
        self.new.data[0x233] = 7
        with self.assertRaises(ValueError):
            self.check([0x210], [0x230], literals={0x210: 4})

    def test_string_and_boost_path(self):
        suffix = b"\\boost/exception/detail/exception_ptr.hpp\0"
        for img, root in ((self.old, b"C:\\lib"), (self.new, b"D:\\lib")):
            img.data[0x200:0x206 + len(suffix)] = root + suffix
        roots = [b"C:\\lib", b"D:\\lib"]
        self.assertEqual(string_at(self.old, 0x200, roots), string_at(self.new, 0x200, roots))
        self.assertNotEqual(string_at(self.old, 0x200, roots[:1]), string_at(self.new, 0x200, roots[:1]))
        self.new.data[0x208] += 1
        self.assertNotEqual(string_at(self.old, 0x200, roots), string_at(self.new, 0x200, roots))
        self.new.data[0x2ff] = 1
        with self.assertRaises(ValueError):
            string_at(self.new, 0x2ff, roots)


if __name__ == "__main__":
    unittest.main()
