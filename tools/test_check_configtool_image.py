"""使用合成表和本机只读样本验证 PE 特征检查。"""

from contextlib import redirect_stdout
import io
from pathlib import Path
import struct
import unittest

from build_configtool import ROOT, load_config, read_original
import check_configtool_image as image
from peinfo import highlow_rvas, parse_pe, rva_bytes


def sample_pe(size):
    return {"sections": [{"name": ".reloc", "va": 0x2000, "vsz": size + 8, "rsz": size, "rptr": 0}],
            "dds": {"BaseReloc": (0x2000, size)}}


class ImageTablesTest(unittest.TestCase):
    def test_relocation_estimate(self):
        def sample(start, size, **options):
            pe = dict(machine=0x14c, linker="10.0", sec_align=4096,
                      sections=[dict(va=0x1000), dict(name=".reloc", va=start, vsz=size)])
            pe.update(options)
            return image.relocation_estimate(pe)

        # 配置工具的正常链接、关闭折叠、去掉资源。有效目录条数可以不同。
        self.assertEqual(sample(0x74000, 0x4b18), (115, 9037))
        self.assertEqual(sample(0x7c000, 0x4b68), (123, 9037))
        self.assertEqual(sample(0x4c000, 0x4988), (75, 9037))
        # 独立数据 DLL 的一、二、三个指针，覆盖预留项少于、等于或多于页数。
        for size, n in [(12, 1), (24, 2), (26, 3)]:
            self.assertEqual(sample(0x3000, size), (2, n))
        for size in (0, 14, 25):
            self.assertIsNone(sample(0x3000, size))
        for options in (dict(linker="14.0"), dict(machine=0x8664), dict(sec_align=512)):
            self.assertIsNone(sample(0x3000, 24, **options))
        self.assertIsNone(sample(0x1000, 24))
        self.assertIsNone(sample(0x3100, 24))

    def test_uninitialized_tail_and_truncated_file(self):
        pe = sample_pe(4)
        self.assertEqual(rva_bytes(b"abcd", pe, 0x2001, 3), b"bcd")
        for data, rva, n in [(b"abcd", 0x2003, 2), (b"abcd", 0x1fff, 1), (b"abc", 0x2000, 4)]:
            with self.assertRaises(ValueError):
                rva_bytes(data, pe, rva, n)

    def test_relocations_and_absolute_padding(self):
        data = struct.pack("<IIHH", 0x1000, 12, 0x3abc, 0)
        self.assertEqual(highlow_rvas(data, sample_pe(12)), [0x1abc])

    def test_reject_bad_relocation_blocks(self):
        for length, word in ((0, 0), (10, 0), (16, 0), (12, 0xa010)):
            data = struct.pack("<IIHH", 0x1000, length, word, 0)
            with self.assertRaises(ValueError):
                highlow_rvas(data, sample_pe(12))
        with self.assertRaises(ValueError):
            highlow_rvas(b"1234", sample_pe(4))

    def test_native_relocation_pages(self):
        def verify(*blocks):
            buf = b"".join(struct.pack(f"<II{len(words)}H", page, 8 + 2 * len(words), *words)
                           for page, words in blocks)
            pe = sample_pe(len(buf))
            pe["sections"][0]["vsz"] = len(buf)
            pe["sections"].append(dict(name=".text", va=0x3000, rptr=len(buf), rsz=0x2000, vsz=0x2000))
            return image.check_relocations(buf + bytes(0x2000), pe)

        a = (0x3000, (0x3001, 0x3050))
        b = (0x4000, (0x3020, 0))
        self.assertEqual(verify(a, b), {0x3000: 2, 0x4000: 1})
        for blocks in ((b, a), (a, a), ((0x3001, (0x3000, 0)),), ((0x3000, ()),),
                       ((0x3000, (0, 0x3001)),), ((0x3000, (0x3001, 1)),),
                       ((0x3000, (0x3001, 0x3004)),), ((0x3000, (0x3020, 0x3001)),),
                       ((0x3000, (0x3fff, 0)), (0x4000, (0x3001, 0)))):
            with self.subTest(blocks=blocks), self.assertRaisesRegex(ValueError, ".reloc"):
                verify(*blocks)

    def test_names_do_not_hide_other_data_changes(self):
        old = b"prefix\0.?AVgeneric_error_category@?A0x01234567@@\0.?AVsystem_error_category@?A0x01234567@@\0"
        new = old.replace(b"01234567", b"abcdef89")
        self.assertEqual(len(image.check_data(old, new)), 2)
        for variant in (new[1:], new[:-1], b"x" + new[1:], new.replace(b"abc", b"xyz"),
                        new.replace(b"abc", b"def", 1)):
            with self.assertRaises(ValueError):
                image.check_data(old, variant)

    def test_iat_checked_separately_from_lookup_table(self):
        desc = struct.pack("<5I", 0x2028, 0, 0, 0x2040, 0x2030) + bytes(20)
        entry = struct.pack("<II", 0x2100, 0)
        data = desc + entry * 2
        pe = sample_pe(len(data))
        pe.update(imports=[("test.dll", ["func"])], dds={"Import": (0x2000, 40)})
        image.check_imports(data, pe)
        with self.assertRaisesRegex(ValueError, "IAT"):
            image.check_imports(data[:-8] + bytes(8), pe)


class OriginalImageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        target = load_config()["target"]["config_tool"]
        path = Path(ROOT) / target["original_exe"]
        if not path.exists():
            raise unittest.SkipTest("本机无原件，跳过只读集成测试")
        cls.original = read_original(path, target)
        cls.pe = parse_pe(cls.original)

    def test_identical_image(self):
        self.assertEqual(image.relocation_estimate(self.pe), (115, 9293))
        with redirect_stdout(io.StringIO()) as output:
            image.compare(self.original, self.original, original_boost=True)
        self.assertIn("全文件一致", output.getvalue())
        self.assertIn("原版 9,293 项，重建 9,293 项", output.getvalue())

    def test_reject_independent_changes(self):
        sections = {s["name"]: s for s in self.pe["sections"]}
        # 只在内存中的测试副本构造反例，磁盘上的原件和原生构建均保持只读。
        offsets = {
            "rich_key": self.original.index(b"Rich") + 4,
            "IAT": sections[".rdata"]["rptr"],
            ".data": sections[".data"]["rptr"] + 1,
            ".rsrc": sections[".rsrc"]["rptr"] + sections[".rsrc"]["rsz"] - 1,
            ".reloc": len(self.original) - 1,
        }
        for label, offset in offsets.items():
            with self.subTest(label=label):
                data = bytearray(self.original)
                data[offset] ^= 1
                with self.assertRaisesRegex(ValueError, label):
                    image.compare(self.original, bytes(data), original_boost=True)


if __name__ == "__main__":
    unittest.main()
