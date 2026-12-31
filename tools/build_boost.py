#!/usr/bin/env python3
"""使用原生 MSVC 10.0 RTM 编译 Boost 1.47.0 beta 1 静态库（system + filesystem v3）。

用法：
    python tools/build_boost.py
"""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config", "project.toml")
SOURCES = {
    "system": ["libs/system/src/error_code.cpp"],
    "filesystem": [
        "libs/filesystem/v3/src/codecvt_error_category.cpp",
        "libs/filesystem/v3/src/operations.cpp",
        "libs/filesystem/v3/src/path.cpp",
        "libs/filesystem/v3/src/path_traits.cpp",
        "libs/filesystem/v3/src/portability.cpp",
        "libs/filesystem/v3/src/unique_path.cpp",
        "libs/filesystem/v3/src/utf8_codecvt_facet.cpp",
        "libs/filesystem/v3/src/windows_file_codecvt.cpp",
    ],
}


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
            # 调试符号保存在对象内，静态库不再依赖单独的编译 PDB。
            "/Z7",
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


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def prepare(tc, *, rebuild=False):
    """首次构建或输入、归档变化时重编两库。外部 Boost 头文件变动后可显式重编。"""
    if not os.path.isdir(tc["boost_dir"]):
        raise FileNotFoundError(f"未找到 Boost 目录 {tc['boost_dir']}")

    folder = Path(ROOT) / tc["boost_lib"]
    outputs = {k: folder / f"libboost_{k}-vc100-mt-s-1_47.lib" for k in SOURCES}
    stamp = folder / "build.json"
    inputs = {"script": digest(__file__), "root": tc["boost_dir"], "compiler": tc["msvc_bin"]}
    for sources in SOURCES.values():
        for src in sources:
            inputs[src] = digest(Path(tc["boost_dir"]) / src)

    def manifest():
        return json.dumps({"inputs": inputs, "outputs": {k: digest(p) for k, p in outputs.items()}},
                          sort_keys=True, indent=2) + "\n"

    if (not rebuild and stamp.is_file() and all(p.is_file() for p in outputs.values())
            and stamp.read_bytes() == manifest().encode("utf-8")):
        return folder

    stamp.unlink(missing_ok=True)
    env = build_env(tc)
    build_root = os.path.join(ROOT, "build", "boost_1_47_0_beta1")
    for k, originals in SOURCES.items():
        compile_and_archive(tc, env, os.path.join(build_root, k), originals, str(outputs[k]))
    stamp.write_bytes(manifest().encode("utf-8"))
    return folder


def main() -> int:
    try:
        print(f"已生成 Boost 静态库，目录为 {prepare(load_config()['toolchain'], rebuild=True)}")
    except (OSError, RuntimeError) as error:
        print(f"构建 Boost 失败，{error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
