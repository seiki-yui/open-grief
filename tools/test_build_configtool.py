"""临时目录联接、资源与运行库缓存的回归测试，不需要原版程序。"""

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import build_boost as boost
from build_configtool import boost_include, prepare_resources
import prepare_vc10_crt as crt
from rsrc import write_res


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


class BoostCacheTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.tc = {"boost_dir": tmp.name, "boost_lib": str(self.folder / "lib"), "msvc_bin": "vc"}
        self.src = self.folder / "file.cpp"
        self.src.write_bytes(b"source")
        self.start = patch.object(boost, "SOURCES", {"system": ["file.cpp"]})
        self.start.start()
        self.addCleanup(self.start.stop)
        settings = patch.object(boost, "build_env", return_value={})
        settings.start()
        self.addCleanup(settings.stop)

    def test_rebuild_only_after_change(self):
        def compile_lib(tc, env, folder, files, out):
            target = Path(out)
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(b"OK")

        with patch.object(boost, "compile_and_archive", side_effect=compile_lib) as compiler:
            lib = boost.prepare(self.tc)
            self.assertEqual(lib, boost.prepare(self.tc))
            self.assertEqual(compiler.call_count, 1)
            for item in (self.src, next(lib.glob("*.lib")), lib / "build.json"):
                item.write_bytes(b"modified")
                boost.prepare(self.tc)
            boost.prepare(self.tc, rebuild=True)
            self.assertEqual(compiler.call_count, 5)

    def test_partial_archive_is_never_reused(self):
        lib = self.folder / "lib"
        lib.mkdir()
        (lib / "build.json").write_bytes(b"previous")
        with patch.object(boost, "compile_and_archive", side_effect=RuntimeError("模拟失败")):
            with self.assertRaises(RuntimeError):
                boost.prepare(self.tc)
        self.assertFalse((lib / "build.json").exists())


class ResourceCacheTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.source = self.folder / "sample.exe"
        self.source.write_bytes(b"sample")
        self.items = [(5, 101, 1041, b"dialog"), (24, 1, 1041, b"manifest")]
        sample = self.folder / "sample.res"
        write_res(sample, self.items[:1])
        self.target = dict(
            expected_size=6, expected_sha256=hashlib.sha256(b"sample").hexdigest(),
            res_sha256=hashlib.sha256(sample.read_bytes()).hexdigest(),
            manifest_sha256=hashlib.sha256(b"manifest").hexdigest(),
        )

    def extract(self):
        with patch("build_configtool.iter_resources", return_value=self.items):
            return prepare_resources(self.folder, self.target, self.source)

    def test_build_without_original(self):
        paths = self.extract()
        self.source.unlink()
        with patch("build_configtool.read_original", side_effect=AssertionError):
            self.assertEqual(prepare_resources(self.folder, self.target), paths)
        self.assertEqual(paths[1].read_bytes(), b"manifest")

    def test_missing_or_changed_cache(self):
        with self.assertRaises(FileNotFoundError):
            prepare_resources(self.folder, self.target)
        for index in (0, 1):
            paths = self.extract()
            paths[index].write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                prepare_resources(self.folder, self.target)

    def test_bad_original_is_not_parsed(self):
        self.source.write_bytes(b"badexe")
        with patch("build_configtool.iter_resources") as parse:
            with self.assertRaises(ValueError):
                prepare_resources(self.folder, self.target, self.source)
            parse.assert_not_called()

    def test_bad_extraction_keeps_cache(self):
        paths = self.extract()
        original = [p.read_bytes() for p in paths]
        self.items[0] = (5, 101, 1041, b"broken")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.extract()
        self.assertEqual([p.read_bytes() for p in paths], original)
        self.items.append(self.items[1])
        with self.assertRaisesRegex(ValueError, "RT_MANIFEST"):
            self.extract()
        self.assertEqual([p.read_bytes() for p in paths], original)


class CrtCacheTest(unittest.TestCase):
    def test_only_verified_copies_reach_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "private"
            cache = Path(tmp) / "cache"
            source.mkdir()
            cache.mkdir()
            files = {"a.lib": ("a", hashlib.sha256(b"A").hexdigest()),
                     "a.pdb": ("b", hashlib.sha256(b"B").hexdigest())}
            (cache / "a.lib").write_bytes(b"old")
            (source / "a").write_bytes(b"A")
            (source / "b").write_bytes(b"damaged")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                crt.publish(source, cache, files)
            self.assertEqual(list(cache.iterdir()), [cache / "a.lib"])
            self.assertEqual((cache / "a.lib").read_bytes(), b"old")
            (source / "b").write_bytes(b"B")
            crt.publish(source, cache, files)
            for name, (key, digest) in files.items():
                crt.verify(cache / name, digest)
                self.assertFalse((cache / name).samefile(source / key))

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
