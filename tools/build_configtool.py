#!/usr/bin/env python3
"""使用原生 MSVC 10.0 RTM + Boost 1.47.0 编译链接 ConfigTool.exe 并自动比对。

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
    obj_dir = os.path.join(ROOT, "build", "obj_configtool")
    out_exe = os.path.join(ROOT, "build", "ConfigTool.exe")
    os.makedirs(obj_dir, exist_ok=True)

    # 若 .res 不存在，自动从原版 .rsrc 提取
    if not os.path.exists(res_path):
        r = subprocess.run(
            [sys.executable, os.path.join(ROOT, "tools", "rsrc.py"), orig_exe, res_path],
            text=True,
        )
        if r.returncode != 0:
            return r.returncode

    src_dir = os.path.join(ROOT, tcfg["src_dir"])
    sources = sorted(glob.glob(os.path.join(src_dir, "*.cpp")))
    if not sources:
        print(f"错误: {src_dir} 下没有找到 .cpp 源文件")
        return 1

    cl = os.path.join(tc["msvc_bin"], "cl.exe")
    link = os.path.join(tc["msvc_bin"], "link.exe")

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
            "/GL",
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
        "/SUBSYSTEM:WINDOWS",
        "/OPT:REF",
        "/OPT:ICF",
        "/DYNAMICBASE",
        "/NXCOMPAT",
        "/TSAWARE",
        f"/OUT:{out_exe}",
        *objs,
        res_path,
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

    print("\n=== 自动执行逐字节比对 ===")
    cmp_rc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "compare_exe.py"), orig_exe, out_exe],
        text=True,
    ).returncode
    # 即使尚未逐字节一致，构建本身仍视为成功并打印 diff 供迭代
    print(f"(compare_exe 返回码: {cmp_rc})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
