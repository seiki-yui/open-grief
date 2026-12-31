#!/usr/bin/env python3
"""使用原生 MSVC 10.0 RTM + Boost 1.47.0 beta 1 编译链接 ConfigTool.exe 并自动比对。

用法：
    python tools/build_configtool.py
"""

import glob
import os
import subprocess
import sys
import tomllib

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
    cfg = load_config()
    tc = cfg["toolchain"]
    tcfg = cfg["target"]["config_tool"]
    env = build_env(tc)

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
    # 配置读写和三个控件类随主对话框编译。共享模块的顺序依据原版函数分组与初始化表推断。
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

    cmd_link = [
        link,
        "/nologo",
        "/LTCG",
        "/DEBUG",
        "/INCREMENTAL:NO",
        f"/PDB:{os.path.join(ROOT, 'build', 'ConfigTool.pdb')}",
        "/MANIFEST:NO",
        "/SUBSYSTEM:WINDOWS",
        "/OPT:REF",
        "/OPT:ICF",
        "/DYNAMICBASE",
        "/NXCOMPAT",
        "/TSAWARE",
        f"/MAP:{os.path.join(ROOT, 'build', 'ConfigTool.map')}",
        f"/OUT:{out_exe}",
        *objs,
        res_path,
        # DirectInput.h 通过 MSVC 的默认库指令引入 dinput8.lib 和 dxguid.lib。
        "kernel32.lib",
        "user32.lib",
        "gdi32.lib",
        "ole32.lib",
        "imm32.lib",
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
