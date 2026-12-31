#!/usr/bin/env python3
"""使用原生 MSVC 10.0 RTM + Boost 1.47.0 beta 1 编译链接 ConfigTool.exe 并自动比对。

用法：
    python tools/build_configtool.py
"""

import argparse
import glob
import os
import subprocess
import sys
import tomllib

import prepare_vc10_crt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config", "project.toml")


def load_config() -> dict:
    with open(CONFIG_PATH, "rb") as f:
        return tomllib.load(f)


def build_env(tc: dict) -> dict:
    env = os.environ.copy()
    env["PATH"] = ";".join(
        [tc["msvc_bin"], tc["msvc_ide"], tc["winsdk_bin"], env.get("PATH", "")]
    )
    env["INCLUDE"] = ";".join(
        [tc["boost_dir"], tc["dxsdk_include"], tc["msvc_include"], tc["winsdk_include"]]
    )
    env["LIB"] = ";".join(
        [tc["boost_lib"], tc["dxsdk_lib"], tc["msvc_lib"], tc["winsdk_lib"]]
    )
    return env


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-crt", action="store_true", help="仅供对照，改用 SDK 自带的 RTM 初版运行库")
    args = parser.parse_args()
    cfg = load_config()
    tc = cfg["toolchain"]
    tcfg = cfg["target"]["config_tool"]
    env = build_env(tc)
    if args.sdk_crt:
        print("正在使用未更新的 SDK 运行库，结果仅供对照")
    else:
        try:
            crt = prepare_vc10_crt.prepare()
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            print(f"准备运行库失败，{exc}")
            return 1
        env["LIB"] = str(crt) + ";" + env["LIB"]
        print(f"运行库: {crt}")

    orig_exe = os.path.join(ROOT, tcfg["original_exe"])
    res_path = os.path.join(ROOT, "build", "ConfigTool.res")
    manifest_path = os.path.join(ROOT, "build", "ConfigTool.manifest")
    obj_dir = os.path.join(ROOT, "build", "obj_configtool")
    out_exe = os.path.join(ROOT, "build", "ConfigTool.exe")
    os.makedirs(obj_dir, exist_ok=True)

    # 提取不含 RT_MANIFEST 的 .res 与独立的 .manifest（还原 link + mt.exe 原生流程）
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "rsrc.py"), "--no-manifest", orig_exe, res_path],
        text=True,
    )
    if r.returncode != 0:
        return r.returncode
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "rsrc.py"), "--extract-manifest", orig_exe, manifest_path],
        text=True,
    )
    if r.returncode != 0:
        return r.returncode

    src_dir = os.path.join(ROOT, tcfg["src_dir"])
    # 配置读写和三个控件类随主对话框编译。四个共享组件由原生链接器按引用选入。
    ordered_names = [
        "ConfigDialog.cpp",
        "DirectInput.cpp",
        "FilePath.cpp",
        "NativeDialog.cpp",
        "NativeWindow.cpp",
    ]
    sources = [os.path.join(src_dir, n) for n in ordered_names]
    for s in sources:
        if not os.path.exists(s):
            print(f"错误: 缺少源文件 {s}")
            return 1

    cl = os.path.join(tc["msvc_bin"], "cl.exe")
    lib = os.path.join(tc["msvc_bin"], "lib.exe")
    link = os.path.join(tc["msvc_bin"], "link.exe")
    mt = os.path.join(tc["winsdk_bin"], "mt.exe")

    # 清理旧 .obj 避免合并/重命名 TU 后残留
    for old_obj in glob.glob(os.path.join(obj_dir, "*.obj")):
        os.remove(old_obj)

    objs = []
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
        objs.append(obj)

    shared = os.path.join(obj_dir, "Common.lib")
    print(f"归档: {os.path.relpath(shared, ROOT)}")
    r = subprocess.run([lib, "/nologo", "/LTCG", f"/OUT:{shared}", *objs[1:]], env=env)
    if r.returncode != 0:
        return r.returncode

    cmd_link = [
        link,
        "/nologo",
        "/LTCG",
        "/DEBUG",
        "/INCREMENTAL:NO",
        f"/PDB:{os.path.join(ROOT, 'build', 'ConfigTool.pdb')}",
        # 仅指定原生 CodeView 记录的路径，实际 PDB 仍保存在 build 目录。
        f"/PDBALTPATH:{tcfg['pdb_path']}",
        "/MANIFEST:NO",
        "/SUBSYSTEM:WINDOWS",
        "/OPT:REF",
        "/OPT:ICF",
        "/DYNAMICBASE",
        "/NXCOMPAT",
        "/TSAWARE",
        f"/MAP:{os.path.join(ROOT, 'build', 'ConfigTool.map')}",
        f"/OUT:{out_exe}",
        objs[0],
        shared,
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

    print("\n=== 自动执行逐字节比对 ===")
    cmp_rc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "compare_exe.py"), orig_exe, out_exe],
        text=True,
    ).returncode
    # 返回 1 表示尚未逐字节一致，其他错误须中止本次验证。
    print(f"(compare_exe 返回码: {cmp_rc})")
    return 0 if cmp_rc in (0, 1) else cmp_rc


if __name__ == "__main__":
    raise SystemExit(main())
