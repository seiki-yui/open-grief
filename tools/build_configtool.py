#!/usr/bin/env python3
"""使用原生 MSVC 10.0 RTM + Boost 1.47.0 beta 1 编译链接 ConfigTool.exe 并自动比对。

用法：
    python tools/build_configtool.py
"""

import argparse
from contextlib import contextmanager, ExitStack
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import tomllib

import build_boost
from compare_exe import compare_exe
import prepare_vc10_crt
from rsrc import iter_resources, write_res

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config", "project.toml")
# 两组共享组件的归档方式仍为假设。由原生链接器按符号依赖选入对象。
SHARED_LIBRARIES = {
    "Common.lib": ("DirectInput", "FilePath"),
    "NativeUI.lib": ("NativeDialog", "NativeWindow"),
}


def load_config() -> dict:
    with open(CONFIG_PATH, "rb") as f:
        return tomllib.load(f)


def read_original(path, target):
    data = Path(path).read_bytes()
    if len(data) != target["expected_size"] or hashlib.sha256(data).hexdigest() != target["expected_sha256"]:
        raise ValueError(f"{path} 的大小或 SHA-256 与原版 ConfigTool 不符")
    return data


def prepare_resources(folder, target, original=None):
    """从已核对的原件提取一次。独立构建只接受两份摘要都正确的本机资源。"""
    folder = Path(folder)
    res = folder / "ConfigTool.res"
    manifest = folder / "ConfigTool.manifest"

    def verify(path, key):
        if hashlib.sha256(path.read_bytes()).hexdigest() != target[key]:
            raise ValueError(f"本地资源 {path.name} 的 SHA-256 不符，请用已验证的原版重新提取")

    if original is None:
        if not (res.is_file() and manifest.is_file()):
            raise FileNotFoundError("缺少 ConfigTool.res 或 ConfigTool.manifest，首次构建需提供原版 ConfigTool.exe")
        verify(res, "res_sha256")
        verify(manifest, "manifest_sha256")
    else:
        items = list(iter_resources(read_original(original, target)))
        manifests = [raw for typ, _, _, raw in items if typ == 24]
        if len(manifests) != 1:
            raise ValueError("原版应只含一个 RT_MANIFEST")
        # 让缓存继承 build 目录权限。Windows 上从私有临时目录移动出来的文件
        # 会保留原来的访问限制，导致换一个构建账户后无法读取。
        with ExitStack() as cleanup:
            def staging_file(name):
                fd, tmp = tempfile.mkstemp(dir=folder, prefix=name + ".")
                os.close(fd)
                path = Path(tmp)
                cleanup.callback(path.unlink, missing_ok=True)
                return path

            temp_res = staging_file(res.name)
            temp_manifest = staging_file(manifest.name)
            write_res(temp_res, (item for item in items if item[0] != 24))
            temp_manifest.write_bytes(manifests[0])
            verify(temp_res, "res_sha256")
            verify(temp_manifest, "manifest_sha256")
            temp_res.replace(res)
            temp_manifest.replace(manifest)
    return res, manifest


def build_env(tc: dict) -> dict:
    env = os.environ.copy()
    env["PATH"] = ";".join(
        [tc["msvc_bin"], tc["msvc_ide"], tc["winsdk_bin"], env.get("PATH", "")]
    )
    env["INCLUDE"] = ";".join(
        [tc["boost_dir"], tc["dxsdk_include"], tc["msvc_include"], tc["winsdk_include"]]
    )
    env["LIB"] = ";".join(
        [os.path.join(ROOT, tc["boost_lib"]), tc["dxsdk_lib"], tc["msvc_lib"], tc["winsdk_lib"]]
    )
    return env


@contextmanager
def boost_include(source, original=None):
    """仅在明确选择复现路径时创建临时联接，所有清理均为非递归操作。"""
    if original is None:
        yield source
        return
    source = Path(source).resolve(strict=True)
    alias = Path(original)
    if not alias.is_absolute() or ".." in alias.parts:
        raise ValueError("原版 Boost 路径必须为绝对目录")
    if os.path.lexists(alias):
        if not alias.samefile(source):
            raise ValueError(f"{alias} 已被其他目录占用，不会替换")
        yield str(alias)
        return

    import _winapi

    with ExitStack() as cleanup:
        for parent in reversed(alias.parents):
            if not os.path.lexists(parent):
                parent.mkdir()
                cleanup.callback(parent.rmdir)
            elif parent.is_symlink() or parent.is_junction() or not parent.is_dir():
                raise ValueError(f"原版路径的父目录不可用，{parent}")
        _winapi.CreateJunction(str(source), str(alias))
        try:
            if not alias.is_junction() or not alias.samefile(source):
                raise ValueError(f"无法确认 {alias} 指向已配置的 Boost")
            yield str(alias)
        finally:
            if alias.is_junction() and alias.samefile(source):
                alias.rmdir()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-crt", action="store_true", help="仅供对照，改用 SDK 自带的 RTM 初版运行库")
    parser.add_argument("--original-boost-path", action="store_true",
                        help=r"通过临时目录联接使用原版头文件路径 C:\home\lib\boost")
    parser.add_argument("--cached-resources", action="store_true",
                        help="仅用已校验的本机资源独立构建，不访问原版 EXE 或进行比对")
    args = parser.parse_args()
    cfg = load_config()
    tc = cfg["toolchain"]
    tcfg = cfg["target"]["config_tool"]
    alias = tcfg["boost_include"] if args.original_boost_path else None
    try:
        # 头文件路径的证据仅来自应用程序。两个静态库仍按本机源码路径编译。
        print(f"Boost 静态库: {build_boost.prepare(tc)}")
        with boost_include(tc["boost_dir"], alias) as include:
            print(f"Boost 头文件: {include}")
            return build(dict(tc, boost_dir=include), tcfg, args.sdk_crt, args.cached_resources)
    except (OSError, RuntimeError, ValueError, struct.error, subprocess.CalledProcessError) as exc:
        print(f"构建失败，{exc}")
        return 1


def link_command(tc, tcfg, folder, main_obj, libraries, res_path, *, fold=True):
    """正式链接和临时折叠对照共用一套参数及依赖顺序。"""
    return [
        os.path.join(tc["msvc_bin"], "link.exe"),
        "/nologo",
        "/LTCG",
        "/DEBUG",
        "/INCREMENTAL:NO",
        f"/PDB:{os.path.join(folder, 'ConfigTool.pdb')}",
        # 仅指定原生 CodeView 记录的路径，真实调试文件保存在各自的输出目录。
        f"/PDBALTPATH:{tcfg['pdb_path']}",
        "/MANIFEST:NO",
        "/SUBSYSTEM:WINDOWS",
        "/OPT:REF",
        "/OPT:ICF" if fold else "/OPT:NOICF",
        "/DYNAMICBASE",
        "/NXCOMPAT",
        "/TSAWARE",
        f"/MAP:{os.path.join(folder, 'ConfigTool.map')}",
        f"/OUT:{os.path.join(folder, 'ConfigTool.exe')}",
        main_obj,
        *libraries,
        # VS2010 Win32 项目的默认依赖。额外依赖由对应组件声明。
        "kernel32.lib",
        "user32.lib",
        "gdi32.lib",
        "winspool.lib",
        "comdlg32.lib",
        "advapi32.lib",
        "shell32.lib",
        "ole32.lib",
        "oleaut32.lib",
        "uuid.lib",
        "odbc32.lib",
        "odbccp32.lib",
        res_path,
    ]


def build(tc, tcfg, sdk_crt=False, cached_resources=False):
    env = build_env(tc)
    if sdk_crt:
        print("正在使用未更新的 SDK 运行库，结果仅供对照")
    else:
        crt = prepare_vc10_crt.prepare()
        env["LIB"] = str(crt) + ";" + env["LIB"]
        print(f"运行库: {crt}")

    orig_exe = None
    if not cached_resources:
        orig_exe = next((p for p in (Path(ROOT) / tcfg[key] for key in ("original_exe", "original_exe_10"))
                         if p.is_file()), None)
    obj_dir = os.path.join(ROOT, "build", "obj_configtool")
    out_exe = os.path.join(ROOT, "build", "ConfigTool.exe")
    os.makedirs(obj_dir, exist_ok=True)

    res_path, manifest_path = prepare_resources(Path(ROOT) / "build", tcfg, orig_exe)
    print(f"资源已核验，来自 {orig_exe or '本机缓存'}")

    src_dir = os.path.join(ROOT, tcfg["src_dir"])
    # 配置读写和三个控件类随主对话框编译。四个共享组件由原生链接器按引用选入。
    units = ["ConfigDialog", *(unit for group in SHARED_LIBRARIES.values() for unit in group)]
    sources = [os.path.join(src_dir, n + ".cpp") for n in units]
    for s in sources:
        if not os.path.exists(s):
            print(f"错误: 缺少源文件 {s}")
            return 1

    cl = os.path.join(tc["msvc_bin"], "cl.exe")
    lib = os.path.join(tc["msvc_bin"], "lib.exe")
    mt = os.path.join(tc["winsdk_bin"], "mt.exe")

    # 只向归档器和链接器传递本轮成功编译的对象。
    objs = {}
    for src in sources:
        name = os.path.splitext(os.path.basename(src))[0]
        obj = os.path.join(obj_dir, name + ".obj")
        cmd = [
            cl,
            "/nologo",
            "/c",
            "/MT",
            "/O2",
            "/arch:SSE2",
            "/fp:fast",
            "/Oi",
            "/Oy-",
            "/GL",
            "/Zi",
            f"/Fd{os.path.join(obj_dir, 'vc100.pdb')}",
            "/Gy",
            "/GR",
            "/EHsc",
            "/GS",
            "/W3",
            "/DWIN32",
            "/DNDEBUG",
            "/D_WINDOWS",
            f"/Fo{obj}",
            src,
        ]
        print(f"编译: {os.path.relpath(src, ROOT)}")
        r = subprocess.run(cmd, env=env, text=True)
        if r.returncode != 0:
            return r.returncode
        objs[name] = obj

    libraries = []
    for filename, members in SHARED_LIBRARIES.items():
        shared = os.path.join(obj_dir, filename)
        print(f"归档: {os.path.relpath(shared, ROOT)}")
        r = subprocess.run([lib, "/nologo", "/LTCG", f"/OUT:{shared}",
                            *(objs[name] for name in members)], env=env)
        if r.returncode != 0:
            return r.returncode
        libraries.append(shared)

    cmd_link = link_command(tc, tcfg, os.path.dirname(out_exe), objs["ConfigDialog"], libraries, res_path)
    print(f"链接: {os.path.relpath(out_exe, ROOT)}")
    r = subprocess.run(cmd_link, env=env, text=True)
    if r.returncode != 0:
        return r.returncode

    # 使用 Windows SDK 7.1 mt.exe 嵌入 Manifest，还原原版 .rsrc 头部版本与尾部填充
    print(f"嵌入 Manifest: {os.path.relpath(manifest_path, ROOT)}")
    r = subprocess.run(
        [mt, "-nologo", "-manifest", manifest_path, f"-outputresource:{out_exe};1"],
        env=env,
        text=True,
    )
    if r.returncode != 0:
        return r.returncode

    if orig_exe is None:
        print("独立构建完成，未执行原版比对。")
        return 0
    print("\n=== 自动执行逐字节比对 ===")
    cmp_rc = compare_exe(orig_exe, out_exe)
    # 返回 1 表示尚未逐字节一致，其他错误须中止本次验证。
    print(f"(compare_exe 返回码: {cmp_rc})")
    return 0 if cmp_rc in (0, 1) else cmp_rc


if __name__ == "__main__":
    raise SystemExit(main())
