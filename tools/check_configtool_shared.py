#!/usr/bin/env python3
"""独立链接并验证 ConfigTool 中未直接调用的共享接口。"""

from pathlib import Path
import subprocess
import tempfile

from build_configtool import ROOT, SHARED_LIBRARIES, build_env, load_config
import prepare_vc10_crt


def run():
    cfg = load_config()
    tc = cfg["toolchain"]
    root = Path(ROOT)
    build = root / "build"
    libraries = [build / "obj_configtool" / name for name in SHARED_LIBRARIES]
    if not all(path.is_file() for path in libraries):
        raise FileNotFoundError("请先运行 tools/build_configtool.py 构建共享库")
    env = build_env(tc)
    env["LIB"] = str(prepare_vc10_crt.prepare()) + ";" + env["LIB"]
    tests = root / "tools" / "tests" / "configtool_shared.cpp"
    headers = root / cfg["target"]["config_tool"]["src_dir"]
    with tempfile.TemporaryDirectory(dir=build) as tmp:
        folder = Path(tmp)
        exe = folder / "shared.exe"
        resource = folder / "shared.res"
        subprocess.run([
            Path(tc["winsdk_bin"]) / "rc.exe", "/nologo", f"/fo{resource}", tests.with_suffix(".rc"),
        ], cwd=folder, env=env, check=True)
        subprocess.run([
            Path(tc["msvc_bin"]) / "cl.exe", "/nologo", "/MT", "/O2", "/arch:SSE2", "/fp:fast",
            "/Oy-", "/GL", "/EHsc", "/W3", "/DNDEBUG", "/D_WINDOWS", "/DWIN32",
            f"/I{headers}", tests, resource, *libraries, "kernel32.lib", "user32.lib", "gdi32.lib",
            "comdlg32.lib", "advapi32.lib", "ole32.lib", "/link", "/LTCG", "/INCREMENTAL:NO",
            "/OPT:REF", "/OPT:ICF", f"/OUT:{exe}",
        ], cwd=folder, env=env, check=True)
        subprocess.run([exe], cwd=folder, timeout=20, check=True)
        if (folder / "probe.bin").read_bytes() != b"OpenGrief\0":
            raise ValueError("写入测试文件的内容不符")
    print("共享接口测试通过，已检查手柄输入快照、路径和文件读写、用户名、异常处理器恢复、"
          "窗口生命周期和子类化、命令与通知分派、非模态对话框登记和打开/保存取消行为。")


if __name__ == "__main__":
    try:
        run()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"共享接口测试失败，{error}")
        raise SystemExit(1)
