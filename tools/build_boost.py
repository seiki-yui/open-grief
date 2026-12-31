#!/usr/bin/env python3
"""使用原生 MSVC 10.0 RTM 编译 Boost 1.47.0 静态库（system + filesystem v3）。

用法：
    python tools/build_boost.py
"""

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
        [tc["boost_dir"], tc["msvc_include"], tc["winsdk_include"]]
    )
    env["LIB"] = ";".join([tc["msvc_lib"], tc["winsdk_lib"]])
    return env


def compile_and_archive(
    tc: dict, env: dict, obj_dir: str, sources: list[str], out_lib: str
) -> None:
    os.makedirs(obj_dir, exist_ok=True)
    os.makedirs(os.path.dirname(out_lib), exist_ok=True)
    cl = os.path.join(tc["msvc_bin"], "cl.exe")
    lib_exe = os.path.join(tc["msvc_bin"], "lib.exe")

    objs = []
    for src in sources:
        full_src = os.path.join(tc["boost_dir"], src)
        obj_name = os.path.splitext(os.path.basename(src))[0] + ".obj"
        obj_path = os.path.join(obj_dir, obj_name)
        cmd = [
            cl,
            "/nologo",
            "/c",
            "/MT",
            "/O2",
            "/EHs",
            "/GR",
            "/GS",
            "/DBOOST_ALL_NO_LIB",
            "/DNDEBUG",
            f"/I{tc['boost_dir']}",
            f"/Fo{obj_path}",
            full_src,
        ]
        print(f"编译: {src}")
        r = subprocess.run(cmd, env=env, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"编译失败: {src} (exit={r.returncode})")
        objs.append(obj_path)

    cmd_lib = [lib_exe, "/nologo", f"/OUT:{out_lib}", *objs]
    print(f"打包: {out_lib}")
    r = subprocess.run(cmd_lib, env=env, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"打包失败: {out_lib} (exit={r.returncode})")
    print(f"完成: {out_lib} ({os.path.getsize(out_lib)} 字节)")


def main() -> int:
    cfg = load_config()
    tc = cfg["toolchain"]
    if not os.path.isdir(tc["boost_dir"]):
        print(f"错误: 未找到 Boost 目录 {tc['boost_dir']}")
        return 1

    env = build_env(tc)
    stage_lib = tc["boost_lib"]
    build_root = os.path.join(ROOT, "build", "boost_1_47_0_beta1")

    system_srcs = ["libs/system/src/error_code.cpp"]
    fs_srcs = [
        "libs/filesystem/v3/src/codecvt_error_category.cpp",
        "libs/filesystem/v3/src/operations.cpp",
        "libs/filesystem/v3/src/path.cpp",
        "libs/filesystem/v3/src/path_traits.cpp",
        "libs/filesystem/v3/src/portability.cpp",
        "libs/filesystem/v3/src/unique_path.cpp",
        "libs/filesystem/v3/src/utf8_codecvt_facet.cpp",
        "libs/filesystem/v3/src/windows_file_codecvt.cpp",
    ]

    compile_and_archive(
        tc,
        env,
        os.path.join(build_root, "system"),
        system_srcs,
        os.path.join(stage_lib, "libboost_system-vc100-mt-s-1_47.lib"),
    )
    compile_and_archive(
        tc,
        env,
        os.path.join(build_root, "filesystem"),
        fs_srcs,
        os.path.join(stage_lib, "libboost_filesystem-vc100-mt-s-1_47.lib"),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
