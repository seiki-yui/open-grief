"""临时目录联接与运行库缓存的回归测试，不需要原版程序。"""

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from build_configtool import boost_include
import prepare_vc10_crt as crt


class BoostPathTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "source"
        self.source.mkdir()
        self.header = self.source / "header.hpp"
        self.header.write_bytes(b"original")
        self.alias = self.root / "home" / "lib" / "boost"

    def test_default_and_existing_path(self):
        with boost_include(str(self.source)) as result:
            self.assertEqual(result, str(self.source))
        self.assertFalse(self.alias.parent.exists())
        with boost_include(self.source, self.source) as result:
            self.assertTrue(Path(result).samefile(self.source))
        self.assertTrue(self.source.is_dir())

    def test_refuse_collision(self):
        self.alias.mkdir(parents=True)
        with self.assertRaises(ValueError):
            with boost_include(self.source, self.alias):
                self.fail("不可使用其他目录")
        self.assertTrue(self.alias.is_dir())

    @unittest.skipUnless(sys.platform == "win32", "需要 Windows 目录联接")
    def test_cleanup_when_build_fails(self):
        parent = self.root / "home"
        parent.mkdir()
        with self.assertRaisesRegex(RuntimeError, "模拟失败"):
            with boost_include(self.source, self.alias) as path:
                self.assertTrue(Path(path).is_junction())
                self.assertTrue((Path(path) / self.header.name).samefile(self.header))
                raise RuntimeError("模拟失败")
        self.assertFalse(self.alias.parent.exists())
        self.assertTrue(parent.is_dir())
        self.assertEqual(self.header.read_bytes(), b"original")


class CrtCacheTest(unittest.TestCase):
    def test_cache_requires_all_files_and_checks_every_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {"a.lib": ("a", hashlib.sha256(b"A").hexdigest()),
                     "a.pdb": ("b", hashlib.sha256(b"B").hexdigest())}
            archive = root / "missing.exe"
            with patch.object(crt, "LIB_DIR", root), patch.object(crt, "FILES", files):
                (root / "a.lib").write_bytes(b"A")
                with self.assertRaises(FileNotFoundError):
                    crt.prepare(archive)
                (root / "a.pdb").write_bytes(b"B")
                self.assertEqual(crt.prepare(archive), root)
                (root / "a.pdb").write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    crt.prepare(archive)

    def test_bad_archive_is_not_extracted(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "wrong.exe"
            archive.write_bytes(b"wrong")
            with patch.object(crt, "LIB_DIR", root), patch.object(crt, "extract") as extract:
                with self.assertRaises(ValueError):
                    crt.prepare(archive)
                extract.assert_not_called()


if __name__ == "__main__":
    unittest.main()
