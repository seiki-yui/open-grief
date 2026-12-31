#!/usr/bin/env python3
"""在 Windows 上用两个隔离副本比较原版和重建版的设置及存盘行为。

仅操作本次启动的测试进程。运行期间请保持手柄连接状态不变。
"""

import ctypes as ct
from ctypes import wintypes as wt
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import time

from build_configtool import load_config, ROOT


USER = ct.WinDLL("user32", use_last_error=True)
WNDENUMPROC = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
USER.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
USER.EnumWindows.restype = wt.BOOL
USER.GetWindowThreadProcessId.argtypes = [wt.HWND, ct.POINTER(wt.DWORD)]
USER.GetWindowThreadProcessId.restype = wt.DWORD
USER.GetDlgItem.argtypes = [wt.HWND, ct.c_int]
USER.GetDlgItem.restype = wt.HWND
USER.IsWindowEnabled.argtypes = [wt.HWND]
USER.IsWindowEnabled.restype = wt.BOOL
USER.SendMessageTimeoutW.argtypes = [
    wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, wt.UINT, wt.UINT, ct.POINTER(ct.c_size_t)]
USER.SendMessageTimeoutW.restype = wt.LPARAM
USER.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
USER.PostMessageW.restype = wt.BOOL

WM_COMMAND, WM_HSCROLL, WM_GETTEXT = 0x111, 0x114, 0x0D
TBM_GETPOS, TBM_SETPOS = 0x0400, 0x0405
BM_GETCHECK, BM_SETCHECK = 0x00F0, 0x00F1
TCM_GETITEMCOUNT, TCM_GETCURSEL = 0x1304, 0x130B
IDOK, IDCANCEL, IDDEFAULT, IDYES, IDNO = 1, 2, 3, 6, 7
VOLUME, LABEL, FULLSCREEN, TABS = 1001, 1014, 1008, 1076
LIMIT = 10


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def owner(window):
    pid = wt.DWORD()
    USER.GetWindowThreadProcessId(window, ct.byref(pid))
    return pid.value


class Dialog:
    def __init__(self, proc):
        self.proc = proc
        self.hwnd = self.find(VOLUME, FULLSCREEN, TABS, IDOK)

    def find(self, *controls):
        found = []

        @WNDENUMPROC
        def visit(window, _):
            if owner(window) == self.proc.pid and all(USER.GetDlgItem(window, i) for i in controls):
                found.append(window)
            return True

        deadline = time.monotonic() + LIMIT
        while time.monotonic() < deadline:
            require(self.proc.poll() is None, f"对话框提前退出，返回码 {self.proc.returncode}")
            USER.EnumWindows(visit, 0)
            if found:
                return found[0]
            time.sleep(0.04)
        raise RuntimeError(f"在测试进程中找不到控件 {controls}")

    def send(self, control, message, wparam=0, lparam=0):
        window = USER.GetDlgItem(self.hwnd, control) if control else self.hwnd
        require(window and owner(window) == self.proc.pid, f"控件 {control} 不属于本次测试")
        result = ct.c_size_t()
        if not USER.SendMessageTimeoutW(window, message, wparam, lparam, 2, 3000, ct.byref(result)):
            raise RuntimeError(f"控件 {control} 消息 {message:#x} 没有响应")
        return result.value

    def command(self, cmd, window=None):
        target = window or self.hwnd
        button = USER.GetDlgItem(target, cmd)
        require(button and owner(target) == self.proc.pid and owner(button) == self.proc.pid,
                f"找不到本次测试的按钮 {cmd}")
        require(USER.PostMessageW(target, WM_COMMAND, cmd, button), f"按钮 {cmd} 消息发送失败")

    def state(self):
        label = ct.create_unicode_buffer(32)
        self.send(LABEL, WM_GETTEXT, len(label), ct.addressof(label))
        return (self.send(VOLUME, TBM_GETPOS), self.send(FULLSCREEN, BM_GETCHECK),
                self.send(TABS, TCM_GETITEMCOUNT), self.send(TABS, TCM_GETCURSEL), label.value)

    def wait_for(self, volume, full):
        expected = (volume, full, 2, 0, str(volume))
        deadline = time.monotonic() + LIMIT
        while time.monotonic() < deadline:
            state = self.state()
            if state == expected and USER.IsWindowEnabled(self.hwnd):
                return state
            time.sleep(0.05)
        raise RuntimeError(f"预期 {expected}，实际 {state}")

    def change(self, volume, full):
        self.send(VOLUME, TBM_SETPOS, 1, volume)
        self.send(FULLSCREEN, BM_SETCHECK, full)
        self.send(0, WM_HSCROLL)
        return self.wait_for(volume, full)


def read_files(directory):
    return tuple((directory / name).read_bytes() if (directory / name).exists() else None
                 for name in ("config.dat", "keyconfig.dat"))


def exercise(exe, scenario, initial, final):
    before = read_files(exe.parent)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    proc = subprocess.Popen([str(exe), "/NoMutex"], cwd=exe.parent, startupinfo=startup,
                            stdin=subprocess.DEVNULL)
    try:
        dialog = Dialog(proc)
        start = dialog.wait_for(*initial)
        if scenario == "reset":
            dialog.command(IDDEFAULT)
            end = dialog.wait_for(*final)
        elif scenario == "first":
            end = start
        else:
            end = dialog.change(*final)
        cancel = scenario == "cancel"
        if cancel or scenario == "resume":
            dialog.command(IDCANCEL)
            confirm = dialog.find(IDYES, IDNO)
            dialog.command(IDYES if cancel else IDNO, confirm)
            if not cancel:
                dialog.wait_for(*final)
                require(before == read_files(exe.parent), "拒绝退出时提前保存了设置")
        if not cancel:
            dialog.command(IDOK)
        code = proc.wait(timeout=LIMIT)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=LIMIT)

    after = read_files(exe.parent)
    require(code == 0, f"进程返回码 {code}")
    if cancel:
        require(before == after, "取消时改写了设置文件")
    else:
        config, bindings = after
        require(config and len(config) == 64 and struct.unpack_from("<I", config)[0] == 60,
                "config.dat 长度或头部与预期不符")
        require(bindings and len(bindings) == 228, "keyconfig.dat 长度与预期不符")
        require((struct.unpack_from("<i", config, 4)[0], struct.unpack_from("<i", config, 28)[0]) == final,
                "音量或全屏设置未正确保存")
        if scenario not in ("first", "reset"):
            expected = bytearray(before[0])
            struct.pack_into("<i", expected, 4, final[0])
            struct.pack_into("<i", expected, 28, final[1])
            require(config == expected, "修改音量和全屏时改写了其他字段")
            # 中间三个 int 保存本机可用手柄的选择，原版会依设备数量调整它们。
            require(bindings[:108] == before[1][:108] and bindings[120:] == before[1][120:],
                    "键盘或手柄的按键映射发生变化")
    return start, end, code, after


def compare():
    root = Path(ROOT)
    target = load_config()["target"]["config_tool"]
    source = root / target["original_exe"]
    original = source.read_bytes()
    require(hashlib.sha256(original).hexdigest() == target["expected_sha256"], "原版校验失败")
    rebuilt = (root / "build/ConfigTool.exe").read_bytes()
    supplied = source.with_name("keyconfig.dat").read_bytes()
    require(len(supplied) == 228, "随附 keyconfig.dat 长度与预期不符")
    cases = [
        ("first", (100, 0), (100, 0)),
        ("supplied", (100, 0), (37, 1)),
        ("cancel", (37, 1), (82, 0)),
        ("resume", (37, 1), (28, 0)),
        ("min", (28, 0), (0, 0)),
        ("max", (0, 0), (100, 1)),
        ("custom", (66, 0), (63, 1)),
        ("reset", (63, 1), (100, 0)),
    ]
    with tempfile.TemporaryDirectory(prefix="dialog-", dir=root / "build") as tmp:
        programs = []
        for name, content in (("original", original), ("rebuilt", rebuilt)):
            exe = Path(tmp) / name / "ConfigTool.exe"
            exe.parent.mkdir()
            exe.write_bytes(content)
            programs.append(exe)
        for scenario, initial, final in cases:
            run = []
            for exe in programs:
                if scenario == "supplied":
                    exe.with_name("keyconfig.dat").write_bytes(supplied)
                elif scenario == "custom":
                    # 保留原版生成的字体与未知字段，修改三路音量、P2 键盘及 P3 手柄。
                    config, bindings = map(bytearray, read_files(exe.parent))
                    struct.pack_into("<iii", config, 4, 66, 41, 73)
                    struct.pack_into("<i", config, 28, 0)
                    struct.pack_into("<4i", bindings, 9 * 4, 17, 31, 30, 32)
                    struct.pack_into("<2i", bindings, (30 + 18 + 4) * 4, 0x306, 0x307)
                    exe.with_name("config.dat").write_bytes(config)
                    exe.with_name("keyconfig.dat").write_bytes(bindings)
                try:
                    run.append(exercise(exe, scenario, initial, final))
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    raise RuntimeError(f"{scenario} / {exe.parent.name}，{error}") from error
            require(run[0] == run[1], f"{scenario} 两个版本的控件状态或文件不同")
            if scenario == "first":
                defaults = run[0][-1]
            if scenario == "reset":
                require(run[0][-1] == defaults, "恢复默认后的文件与首次保存不同")
            saved = initial if scenario == "cancel" else final
            print(f"{scenario:8s} 存盘音量 {saved[0]:3d}，全屏 {saved[1]}，控件及两个文件一致", flush=True)


if __name__ == "__main__":
    compare()
