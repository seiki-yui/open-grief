#!/usr/bin/env python3
"""从微软 VS2010 RTM 更新包离线提取两份 x86 静态库和配套符号，不运行安装程序。"""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "downloads" / "VS10-KB2542054-x86.exe"
PACKAGE_SHA256 = "8fdb2183bb7fe46959512b837e0ba9d40ee372b9e6bf281ed962d44a185502cd"
LIB_DIR = ROOT / "build" / "vc10-kb2542054" / "lib"
FILES = {
    "libcmt.lib": (
        "FL_libcmt_lib_7051_x86_ln.3643236F_FC70_11D3_A536_0090278A1BB8",
        "51038d6bb761c2900a48a8b44043a4a358fe98eca199b9bf85cec76c7e5e227b",
    ),
    "libcpmt.lib": (
        "FL_libcpmt_lib",
        "1ac1f6670ca5cfaebbcf2d9954abc540e7c84497ba2294d388b02ac53d75d914",
    ),
    "libcmt.pdb": (
        "FL_libcmt_pdb_11022_x86_ln.3643236F_FC70_11D3_A536_0090278A1BB8",
        "7274c3b4e50ff9529fb4e53ce6c466ffb5fbbd9ce959f248e12639128b9454ae",
    ),
    "libcpmt.pdb": (
        "FL_libcpmt_pdb",
        "b0e43e8548669690fb91a7bad2587df3cff2f0bfa2c11e178133454f168c3723",
    ),
}


def verify(path, expected):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"{path} 的 SHA-256 不符，实际为 {actual}")


def extract(tool, archive, folder, members):
    # 只解出列出的成员，抛弃压缩包内部路径。
    command = [tool, "e", "-y", "-r", f"-o{folder}", archive, *members]
    subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True)
    for name in members:
        if not (folder / name).is_file():
            raise FileNotFoundError(f"{archive} 中未找到 {name}")


def publish(source, destination, files):
    """缓存应继承目标目录权限。Windows 直接移动私有临时文件会保留原访问限制。"""
    with ExitStack() as cleanup:
        pending = []
        for name, (key, digest) in files.items():
            with tempfile.NamedTemporaryFile(dir=destination, prefix=name + ".", delete=False) as out:
                path = Path(out.name)
                cleanup.callback(path.unlink, missing_ok=True)
                with (source / key).open("rb") as src:
                    shutil.copyfileobj(src, out)
            verify(path, digest)
            pending.append((path, destination / name))
        for path, target in pending:
            path.replace(target)


def prepare(archive=ARCHIVE, seven_zip=None):
    if all((LIB_DIR / name).is_file() for name in FILES):
        for name, (_, digest) in FILES.items():
            verify(LIB_DIR / name, digest)
        return LIB_DIR

    if not archive.is_file():
        raise FileNotFoundError(f"缺少 {archive}，请按 docs/research/configtool.md 准备 KB2542054")
    verify(archive, PACKAGE_SHA256)
    if not seven_zip:
        with (ROOT / "config/project.toml").open("rb") as stream:
            seven_zip = shutil.which("7z.exe") or tomllib.load(stream)["toolchain"].get("seven_zip")
    if not seven_zip or not Path(seven_zip).is_file():
        raise FileNotFoundError("请用 --seven-zip 指定 7z.exe 的完整路径")

    print("正在离线提取 KB2542054 中的 x86 静态库")
    LIB_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LIB_DIR.parent) as tmp:
        folder = Path(tmp)
        patch = "VS10-KB2542054.msp"
        extract(seven_zip, archive, folder, [patch])
        extract(seven_zip, folder / patch, folder, ["QFE.cab"])
        extract(seven_zip, folder / "QFE.cab", folder, [key for key, _ in FILES.values()])
        publish(folder, LIB_DIR, FILES)
    return LIB_DIR


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE, help="微软原始更新包路径")
    parser.add_argument("--seven-zip", type=Path, help="7z.exe 完整路径")
    args = parser.parse_args()
    try:
        print(f"已核对 KB2542054 的两份 x86 静态库，目录为 {prepare(args.archive, args.seven_zip)}")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"准备运行库失败，{exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
