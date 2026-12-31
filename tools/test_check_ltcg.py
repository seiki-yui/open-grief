"""使用合成的节、符号和调用关系测试 LTCG 比对，不依赖游戏文件。"""

import struct
import unittest

from check_ltcg import Image, check_starts, locate, read_block, rtti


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


if __name__ == "__main__":
    unittest.main()
