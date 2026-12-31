#!/usr/bin/env python3
"""Windows 原生 Ghidra 12.2 无头分析与符号表初始化驱动脚本。

用法：
    python tools/analyze_ghidra.py config_tool
    python tools/analyze_ghidra.py config_tool --reanalyze
"""

import csv
import os
import subprocess
import sys
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config", "project.toml")


def load_config() -> dict:
    with open(CONFIG_PATH, "rb") as f:
        return tomllib.load(f)


def classify_zone(target: str, addr: int) -> str:
    """按初步逆向疆域划分函数所属区域。"""
    if target == "config_tool":
        if addr < 0x0040AB00:
            return "app"
        if addr < 0x0040DB00:
            return "boost"
        return "crt"
    if target == "griefsyndrome":
        if addr < 0x00518000:
            return "game_engine"
        if addr < 0x0052B000:
            return "libpng_zlib"
        if addr < 0x00550000:
            return "squirrel"
        if addr < 0x005AA000:
            return "bullet"
        return "crt_ogg"
    return "unknown"


def generate_symbols_csv(target: str, funcs_csv: str, symbols_csv: str) -> None:
    """由导出的函数 CSV 生成初始符号表（不覆盖已存在文件）。"""
    if os.path.exists(symbols_csv):
        print(f"提示: {symbols_csv} 已存在，跳过自动覆盖")
        return

    os.makedirs(os.path.dirname(symbols_csv), exist_ok=True)
    rows = []
    with open(funcs_csv, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            addr_int = int(row["address"], 16)
            zone = classify_zone(target, addr_int)
            rows.append(
                {
                    "address": row["address"],
                    "size": row["size"],
                    "zone": zone,
                    "name": row["name"],
                    "mangled": "",
                    "status": "todo",
                }
            )
    with open(symbols_csv, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(
            f, fieldnames=["address", "size", "zone", "name", "mangled", "status"]
        )
        writer.writeheader()
        writer.writerows(rows)
    print(f"已生成初始符号表: {symbols_csv} ({len(rows)} 行)")


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python tools/analyze_ghidra.py <target> [--reanalyze]")
        return 1

    target = sys.argv[1]
    reanalyze = "--reanalyze" in sys.argv[2:]

    cfg = load_config()
    if target not in cfg["target"]:
        print(f"错误: project.toml 中未找到目标 [target.{target}]")
        return 1

    tcfg = cfg["target"][target]
    gh = cfg["ghidra"]
    headless = gh["analyze_headless"]
    proj_dir = os.path.join(ROOT, gh["project_dir"])
    os.makedirs(proj_dir, exist_ok=True)

    exe_key = "original_exe" if "original_exe" in tcfg else "original_exe_11"
    exe_path = os.path.join(ROOT, tcfg[exe_key])
    script_dir = os.path.join(ROOT, "tools", "ghidra")

    proj_name = target
    funcs_csv = os.path.join(ROOT, "build", f"{target}_functions.csv")
    decomp_dir = os.path.join(ROOT, "build", "decomp", target)
    symbols_csv = os.path.join(ROOT, tcfg["symbols_csv"])

    if target == "config_tool":
        decomp_range = ["0x00401000", "0x0040E6B7"]
    else:
        decomp_range = ["0x00401000", "0x00518000"]

    gpr_path = os.path.join(proj_dir, f"{proj_name}.gpr")
    cmd = [headless, proj_dir, proj_name]
    if os.path.exists(gpr_path) and not reanalyze:
        cmd += ["-process", os.path.basename(exe_path), "-noanalysis"]
    else:
        cmd += ["-import", exe_path, "-overwrite"]

    cmd += [
        "-scriptPath",
        script_dir,
        "-postScript",
        "ExportFunctions.java",
        funcs_csv,
        "-postScript",
        "Decompile.java",
        decomp_dir,
        *decomp_range,
        "-log",
        os.path.join(ROOT, "build", f"ghidra_{target}.log"),
    ]

    print("执行 Ghidra 无头分析:", " ".join(cmd))
    # 关键: 传入 stdin=subprocess.DEVNULL 防止 analyzeHeadless.bat 末尾 pause 挂起
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, text=True)
    if proc.returncode != 0:
        print(f"Ghidra 分析返回非零退出码: {proc.returncode}")
        return proc.returncode

    if not os.path.exists(funcs_csv):
        print(f"错误: 未找到导出的函数表 {funcs_csv}")
        return 1

    generate_symbols_csv(target, funcs_csv, symbols_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
