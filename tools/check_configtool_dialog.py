#!/usr/bin/env python3
"""在 Windows 上用两个隔离副本比较原版和重建版的设置及存盘行为。

仅操作本次启动的测试进程。运行期间请保持手柄连接状态不变。
"""

import argparse
from contextlib import contextmanager, ExitStack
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
USER.FindWindowExW.argtypes = [wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR]
USER.FindWindowExW.restype = wt.HWND
USER.GetDlgCtrlID.argtypes = [wt.HWND]
USER.GetDlgCtrlID.restype = ct.c_int
USER.GetWindowLongW.argtypes = [wt.HWND, ct.c_int]
USER.GetWindowLongW.restype = wt.LONG
USER.GetWindow.argtypes = [wt.HWND, wt.UINT]
USER.GetWindow.restype = wt.HWND
USER.IsWindowEnabled.argtypes = [wt.HWND]
USER.IsWindowEnabled.restype = wt.BOOL
USER.IsWindowVisible.argtypes = [wt.HWND]
USER.IsWindowVisible.restype = wt.BOOL
USER.SendMessageTimeoutW.argtypes = [
    wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, wt.UINT, wt.UINT, ct.POINTER(ct.c_size_t)]
USER.SendMessageTimeoutW.restype = wt.LPARAM
USER.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
USER.PostMessageW.restype = wt.BOOL

WM_COMMAND, WM_HSCROLL, WM_GETTEXT = 0x111, 0x114, 0x0D
TBM_GETPOS, TBM_SETPOS = 0x0400, 0x0405
TBM_GETRANGEMIN, TBM_GETRANGEMAX, TB_THUMBTRACK = 0x0401, 0x0402, 5
BM_GETCHECK, BM_SETCHECK = 0x00F0, 0x00F1
TCM_GETITEMCOUNT, TCM_GETCURSEL, TCM_SETCURFOCUS = 0x1304, 0x130B, 0x1330
CB_GETCOUNT, CB_GETCURSEL = 0x0146, 0x0147
GWL_STYLE, WS_VISIBLE = -16, 0x10000000
PAD_COMBOS = (1007, 1008, 1009)
EDIT_IDS = (1038, *range(1050, 1076))
IDOK, IDCANCEL, IDDEFAULT, IDYES, IDNO = 1, 2, 3, 6, 7
VOLUME, LABEL, FULLSCREEN, TABS = 1001, 1014, 1008, 1076
GW_OWNER, MESSAGE_TEXT = 4, 0xffff
LIMIT = 10


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def owner(window):
    pid = wt.DWORD()
    USER.GetWindowThreadProcessId(window, ct.byref(pid))
    return pid.value


class Dialog:
    def __init__(self, proc, *, startup_error=False):
        self.proc = proc
        # 重复启动的提示框没有所属主窗口。
        self.hwnd = None if startup_error else self.find(VOLUME, FULLSCREEN, TABS, IDOK)

    def find(self, *controls, modal=False):
        found = []

        @WNDENUMPROC
        def visit(window, _):
            if (owner(window) == self.proc.pid
                    and (not modal or (USER.GetWindow(window, GW_OWNER) == self.hwnd
                                       and USER.IsWindowVisible(window) and USER.IsWindowEnabled(window)))
                    and all(USER.GetDlgItem(window, i) for i in controls)):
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

    def send(self, control, message, wparam=0, lparam=0, *, parent=None):
        parent = parent or self.hwnd
        window = USER.GetDlgItem(parent, control) if control else parent
        require(window and owner(window) == self.proc.pid, f"控件 {control} 不属于本次测试")
        result = ct.c_size_t()
        if not USER.SendMessageTimeoutW(window, message, wparam, lparam, 2, 3000, ct.byref(result)):
            raise RuntimeError(f"控件 {control} 消息 {message:#x} 没有响应")
        return result.value

    def command(self, cmd):
        button = USER.GetDlgItem(self.hwnd, cmd)
        require(button and owner(self.hwnd) == self.proc.pid and owner(button) == self.proc.pid,
                f"找不到本次测试的主窗口按钮 {cmd}")
        # 主窗口的命令可能打开模态框，需由测试端继续处理，不能同步等待返回。
        require(USER.PostMessageW(self.hwnd, WM_COMMAND, cmd, button), f"按钮 {cmd} 消息发送失败")

    def dismiss(self, box, cmd):
        button = USER.GetDlgItem(box, cmd)
        require(button and owner(button) == self.proc.pid and USER.GetWindow(box, GW_OWNER) == self.hwnd
                and USER.IsWindowVisible(button) and USER.IsWindowEnabled(button),
                f"本次测试的提示框按钮 {cmd} 不可操作")
        self.send(0, WM_COMMAND, cmd, button, parent=box)
        # EndDialog 在处理函数返回后才销毁窗口。连续提示或取消退出时均需等待。
        deadline = time.monotonic() + LIMIT
        while owner(box) == self.proc.pid:
            require(time.monotonic() < deadline, f"点击按钮 {cmd} 后提示框未关闭")
            time.sleep(0.02)

    def acknowledge_error(self):
        box = self.find(MESSAGE_TEXT, modal=True)
        if self.hwnd:
            require(not USER.IsWindowEnabled(self.hwnd), "提示框出现时主窗口未禁用")
        text = []
        for control in (0, MESSAGE_TEXT):
            buf = ct.create_unicode_buffer(256)
            n = self.send(control, WM_GETTEXT, len(buf), ct.addressof(buf), parent=box)
            require(0 < n < len(buf) - 1, "提示框标题或正文为空或被截断")
            text.append(buf.value)
        # 本机单按钮 MessageBox 的“确定”编号是 2。只操作本次提示框中唯一的按钮。
        buttons = [i for i in (IDOK, IDCANCEL) if USER.GetDlgItem(box, i)]
        require(len(buttons) == 1, "提示框的确认按钮不唯一")
        self.dismiss(box, buttons[0])
        return tuple(text)

    def cancel(self, discard):
        self.command(IDCANCEL)
        confirm = self.find(IDYES, IDNO, modal=True)
        self.dismiss(confirm, IDYES if discard else IDNO)

    def state(self):
        label = ct.create_unicode_buffer(32)
        self.send(LABEL, WM_GETTEXT, len(label), ct.addressof(label))
        return (self.send(VOLUME, TBM_GETPOS), self.send(FULLSCREEN, BM_GETCHECK),
                self.send(TABS, TCM_GETITEMCOUNT), self.send(TABS, TCM_GETCURSEL), label.value)

    def wait_for(self, volume, full, tab=0):
        expected = (volume, full, 2, tab, str(volume))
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

    def children(self, parent, name):
        require(parent and owner(parent) == self.proc.pid, "父窗口不属于本次测试")
        result = []
        child = None
        while child := USER.FindWindowExW(parent, child, name, None):
            require(owner(child) == self.proc.pid and child not in result, "子窗口归属或枚举顺序异常")
            result.append(child)
        return result

    def pages(self):
        tabs = USER.GetDlgItem(self.hwnd, TABS)
        pages = self.children(tabs, "#32770")
        require(len(pages) == 2, "输入标签下应有两个子对话框")
        by_combos = {}
        for page in pages:
            edits = self.children(page, "Edit")
            require(tuple(sorted(map(USER.GetDlgCtrlID, edits))) == EDIT_IDS, "键位编辑框的数量或编号不符")
            combos = self.children(page, "ComboBox")
            by_combos[tuple(sorted(map(USER.GetDlgCtrlID, combos)))] = page
        require(set(by_combos) == {(), PAD_COMBOS}, "键盘页或手柄页的设备选择框不符")
        return by_combos[()], by_combos[PAD_COMBOS]

    def check_pages(self, pages, selected, choices):
        require(self.pages() == pages, "切换标签后输入页被替换")
        # 隐藏的测试主窗口会影响 IsWindowVisible，分别检查两个子窗口自身的可见标志。
        visible = tuple(bool(USER.GetWindowLongW(page, GWL_STYLE) & WS_VISIBLE) for page in pages)
        require(visible == (selected == 0, selected == 1), f"选中标签 {selected} 时输入页可见状态为 {visible}")
        counts = tuple(ct.c_int(self.send(i, CB_GETCOUNT, parent=pages[1])).value for i in PAD_COMBOS)
        require(counts[0] >= 0 and len(set(counts)) == 1, f"三名玩家的设备数量异常 {counts}")
        current = tuple(ct.c_int(self.send(i, CB_GETCURSEL, parent=pages[1])).value for i in PAD_COMBOS)
        expected = tuple(i if i < counts[0] else -1 for i in choices)
        require(current == expected, f"设备选择预期 {expected}，实际 {current}")
        return visible, counts, current


def read_files(directory):
    return tuple((directory / name).read_bytes() if (directory / name).exists() else None
                 for name in ("config.dat", "keyconfig.dat"))


@contextmanager
def launch(exe, *, cwd=None, args=("/NoMutex",), startup_error=False):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    proc = subprocess.Popen([str(exe), *args], cwd=cwd or exe.parent, startupinfo=startup,
                            stdin=subprocess.DEVNULL)
    try:
        yield Dialog(proc, startup_error=startup_error)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=LIMIT)


def exercise(exe, scenario, initial, final):
    before = read_files(exe.parent)
    with launch(exe) as dialog:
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
            dialog.cancel(cancel)
            if not cancel:
                dialog.wait_for(*final)
                require(before == read_files(exe.parent), "拒绝退出时提前保存了设置")
        if not cancel:
            dialog.command(IDOK)
        code = dialog.proc.wait(timeout=LIMIT)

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


def exercise_directory(exe, defaults, existing):
    """启动目录和程序目录不同时，两个设置文件都应在程序目录中读写。"""
    with tempfile.TemporaryDirectory(prefix="start-", dir=exe.parent.parent) as tmp:
        work = Path(tmp) / "working directory"
        program = Path(tmp) / "program directory"
        work.mkdir()
        program.mkdir()
        copy = program / exe.name
        copy.write_bytes(exe.read_bytes())

        # 启动目录中始终有两份合法但内容不同的设置，能检测错误读取和错误写入。
        other, other_keys = map(bytearray, defaults)
        struct.pack_into("<i", other, 4, 13)
        struct.pack_into("<i", other, 28, 1)
        struct.pack_into("<i", other_keys, 9 * 4, 31)
        (work / "config.dat").write_bytes(other)
        (work / "keyconfig.dat").write_bytes(other_keys)

        config, keys = map(bytearray, defaults)
        if existing:
            struct.pack_into("<3i", config, 4, 72, 35, 86)
            struct.pack_into("<i", config, 28, 1)
            struct.pack_into("<i", keys, 9 * 4, 17)
            struct.pack_into("<i", keys, (30 + 18 + 4) * 4, 0x306)
            (program / "config.dat").write_bytes(config)
            (program / "keyconfig.dat").write_bytes(keys)
        before = read_files(program)
        with launch(copy, cwd=work) as dialog:
            state = dialog.wait_for(72, 1) if existing else dialog.wait_for(100, 0)
            final = dialog.change(42, 0) if existing else dialog.change(67, 1)
            require(read_files(program) == before, "确认前程序目录中的文件发生变化")
            dialog.command(IDOK)
            code = dialog.proc.wait(timeout=LIMIT)
        require(code == 0, f"进程返回码 {code}")
        require(read_files(work) == (other, other_keys), "改写了启动目录中的文件")
        struct.pack_into("<i", config, 4, final[0])
        struct.pack_into("<i", config, 28, final[1])
        after = read_files(program)
        require(after == (config, keys), "程序目录中的设置或按键与预期不同")
        return state, final, code, after


def exercise_single_instance(exe):
    """通过两个测试进程验证重复启动提示和命令行参数，退出时不保存设置。"""
    before = read_files(exe.parent)
    results = []
    with launch(exe, args=()) as first:
        initial = first.wait_for(100, 0)
        for args in ((), ("/nomutex",), ("/NoMutex", "extra")):
            with launch(exe, args=args, startup_error=True) as second:
                message = second.acknowledge_error()
                code = second.proc.wait(timeout=LIMIT)
            require(message[0] == "Error" and code == 0xffffffff,
                    f"重复启动 {args} 返回码 {code}，标题 {message[0]!r}")
            require(not results or results[0] == message, f"重复启动 {args} 时提示不同")
            results.append(message)
            first.wait_for(100, 0)
            require(before == read_files(exe.parent), f"重复启动 {args} 时改写了设置文件")
        with launch(exe) as second:
            require(second.wait_for(100, 0) == initial, "第二个窗口的初始设置不同")
            second.cancel(True)
            require(second.proc.wait(timeout=LIMIT) == 0, "第二个窗口退出失败")
        first.wait_for(100, 0)
        first.cancel(True)
        require(first.proc.wait(timeout=LIMIT) == 0, "第一个窗口退出失败")
    # 首个进程退出后，不传任何参数应能再次打开主窗口。
    with launch(exe, args=()) as reopened:
        reopened.wait_for(100, 0)
        reopened.cancel(True)
        require(reopened.proc.wait(timeout=LIMIT) == 0, "重新打开的窗口退出失败")
    require(before == read_files(exe.parent), "重复启动或取消退出改写了设置文件")
    return results


def exercise_limits(exe, defaults, volume, full, discard):
    """只改完整的整数，不改载荷长度。直接确认或取消，不手动调整控件。"""
    config, keys = map(bytearray, defaults)
    struct.pack_into("<3i", config, 4, volume, 57, 29)
    struct.pack_into("<i", config, 28, full)
    struct.pack_into("<i", keys, 9 * 4, 17)
    exe.with_name("config.dat").write_bytes(config)
    exe.with_name("keyconfig.dat").write_bytes(keys)
    with launch(exe) as dialog:
        state = dialog.wait_for(max(0, min(100, volume)), int(full != 0))
        require(read_files(exe.parent) == (config, keys), "载入设置时提前改写了文件")
        if discard:
            dialog.cancel(True)
        else:
            dialog.command(IDOK)
        code = dialog.proc.wait(timeout=LIMIT)
    require(code == 0, f"进程返回码 {code}")
    if not discard:
        struct.pack_into("<i", config, 4, state[0])
        struct.pack_into("<i", config, 28, state[1])
    after = read_files(exe.parent)
    require(after == (config, keys), "关闭后主音量、全屏标志或其他设置与预期不符")
    return state, after


def exercise_volume(exe, defaults):
    """同一次打开中来回移动音量滑块，检查数字显示和保存范围。"""
    config, keys = map(bytearray, defaults)
    struct.pack_into("<3i", config, 4, 73, 41, 86)
    struct.pack_into("<i", config, 28, 1)
    struct.pack_into("<i", keys, 9 * 4, 17)
    exe.with_name("config.dat").write_bytes(config)
    exe.with_name("keyconfig.dat").write_bytes(keys)
    with launch(exe) as dialog:
        dialog.wait_for(73, 1)
        slider = USER.GetDlgItem(dialog.hwnd, VOLUME)
        require(slider and owner(slider) == dialog.proc.pid, "找不到本次测试的音量滑块")
        limits = tuple(dialog.send(VOLUME, msg) for msg in (TBM_GETRANGEMIN, TBM_GETRANGEMAX))
        require(limits == (0, 100), f"音量范围异常 {limits}")
        # 设置滑块位置本身不会发出拖动通知。只向本次主窗口发送相应的消息。
        for volume in (*range(101), *range(99, -1, -1)):
            dialog.send(VOLUME, TBM_SETPOS, 1, volume)
            dialog.send(0, WM_HSCROLL, (volume << 16) | TB_THUMBTRACK, slider)
            dialog.wait_for(volume, 1)
            require(read_files(exe.parent) == (config, keys), f"音量移到 {volume} 时提前保存了设置")
        dialog.command(IDOK)
        code = dialog.proc.wait(timeout=LIMIT)
    require(code == 0, f"进程返回码 {code}")
    struct.pack_into("<i", config, 4, 0)
    after = read_files(exe.parent)
    require(after == (config, keys), "音量往返后存盘结果与仅改变主音量的预期不符")
    return after


def exercise_tabs(exe, defaults, reset):
    """切换时验证真正显示的子对话框，在手柄页保存或恢复默认后保存。"""
    config, keys = map(bytearray, defaults)
    struct.pack_into("<i", config, 4, 54)
    struct.pack_into("<i", keys, 9 * 4, 17)
    struct.pack_into("<i", keys, (30 + 18 + 4) * 4, 0x306)
    struct.pack_into("<3i", keys, 108, 2, -1, 1)
    exe.with_name("config.dat").write_bytes(config)
    exe.with_name("keyconfig.dat").write_bytes(keys)
    observations = []
    with launch(exe) as dialog:
        dialog.wait_for(54, 0)
        pages = dialog.pages()
        # 原版在载入时将负选择改为第一个手柄。超出本机设备数量则没有选中项。
        for tab in (0, 1, 0, 1):
            if observations:
                # 让标签控件自行通知主窗口，避免只改变选中项而遗漏 OnTabChange。
                dialog.send(TABS, TCM_SETCURFOCUS, tab)
            dialog.wait_for(54, 0, tab)
            observations.append(dialog.check_pages(pages, tab, (2, 0, 1)))
        if reset:
            dialog.command(IDDEFAULT)
            dialog.wait_for(100, 0, 1)
            observations.append(dialog.check_pages(pages, 1, (0, 1, 2)))
        require(read_files(exe.parent) == (config, keys), "切换标签或恢复默认时提前保存了设置")
        dialog.command(IDOK)
        code = dialog.proc.wait(timeout=LIMIT)
    after = read_files(exe.parent)
    require(code == 0, f"进程返回码 {code}")
    struct.pack_into("<3i", keys, 108, *observations[-1][2])
    require(after == (defaults if reset else (config, keys)), "手柄页保存的主设置、选择或键位不符")
    return observations, code, after


def exercise_prefix(exe, defaults, payload_size, key_size):
    """只提供整字段组成的前缀。主设置的标头与实际载荷等长。"""
    config, keys = map(bytearray, defaults)
    struct.pack_into("<3i", config, 4, 62, 39, 71)
    struct.pack_into("<2i", config, 24, 45, 1)
    # 在各玩家区域留下不同的值，区分读取已有字段与沿用默认值。
    struct.pack_into("<2i", keys, 0, 17, 31)
    struct.pack_into("<i", keys, 9 * 4, 31)
    struct.pack_into("<i", keys, 26 * 4, 32)
    struct.pack_into("<3i", keys, 108, 2, -1, 1)
    struct.pack_into("<i", keys, 120, 0x306)
    struct.pack_into("<i", keys, 120 + 8 * 4, 0x307)
    payload = config[4:4 + payload_size]
    before = (struct.pack("<i", len(payload)) + payload, keys[:key_size])
    exe.with_name("config.dat").write_bytes(before[0])
    exe.with_name("keyconfig.dat").write_bytes(before[1])

    expected_config, expected_keys = map(bytearray, defaults)
    expected_config[4:4 + payload_size] = payload
    expected_keys[:key_size] = before[1]
    # 设备选择按三个独立的 int 载入。未提供的编号沿用 0、1、2，负数选择首项。
    choices = tuple(choice if key_size >= 112 + 4 * i else i
                    for i, choice in enumerate((2, 0, 1)))
    with launch(exe) as dialog:
        state = dialog.wait_for(62, int(payload_size >= 28))
        pages = dialog.check_pages(dialog.pages(), 0, choices)
        require(read_files(exe.parent) == before, "只载入部分设置时提前改写了文件")
        dialog.command(IDOK)
        code = dialog.proc.wait(timeout=LIMIT)
    require(code == 0, f"进程返回码 {code}")
    struct.pack_into("<3i", expected_keys, 108, *pages[2])
    after = read_files(exe.parent)
    require(after[0] == expected_config, "已有主设置字段、默认值或输出长度不符")
    require(after[1] == expected_keys, "已有键位、默认键位或设备选择不符")
    return state, pages, code, after


def exercise_busy(exe, defaults, busy):
    """仅占用临时副本。两个文件均预置非默认值，使单独写入任一个都可观测。"""
    config, keys = map(bytearray, defaults)
    struct.pack_into("<i", config, 4, 64)
    struct.pack_into("<i", config, 28, 1)
    struct.pack_into("<i", keys, 9 * 4, 17)
    exe.with_name("config.dat").write_bytes(config)
    exe.with_name("keyconfig.dat").write_bytes(keys)
    before = read_files(exe.parent)
    require(all(a != b for a, b in zip(before, defaults)), "保存失败的测试样本未区分初始值与默认值")
    alerts = []
    with launch(exe) as dialog:
        start = dialog.wait_for(64, 1)
        dialog.command(IDDEFAULT)
        end = dialog.wait_for(100, 0)
        with ExitStack() as files:
            for name in busy:
                # 写入端使用独占打开。保持只读句柄即可模拟文件占用，无需更改权限。
                files.enter_context(exe.with_name(name).open("rb"))
            dialog.command(IDOK)
            for _ in busy:
                alerts.append(dialog.acknowledge_error())
            if "config.dat" in busy:
                require(dialog.wait_for(100, 0) == end, "主设置保存失败后窗口或编辑状态变化")
            else:
                dialog.proc.wait(timeout=LIMIT)
            partial = read_files(exe.parent)
            expected = tuple(before[i] if name in busy else defaults[i]
                             for i, name in enumerate(("config.dat", "keyconfig.dat")))
            require(partial == expected, "保存失败后两个文件的部分写入结果不符")
        if len(busy) == 2:
            dialog.cancel(True)
        elif "config.dat" in busy:
            dialog.command(IDOK)
        code = dialog.proc.wait(timeout=LIMIT)
    after = read_files(exe.parent)
    require(code == 0, f"进程返回码 {code}")
    require(after == (defaults if busy == ("config.dat",) else partial), "重试或放弃后的文件内容不符")
    return start, end, alerts, partial, code, after


def compare(*, single_instance=False):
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
        if single_instance:
            run = []
            for exe in programs:
                try:
                    run.append(exercise_single_instance(exe))
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    raise RuntimeError(f"单实例 / {exe.parent.name}，{error}") from error
            require(run[0] == run[1], "两个版本的重复启动提示不同")
            print("三次重复启动提示一致，/NoMutex 可打开第二个窗口，全部退出后正常重开", flush=True)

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
                expected = struct.pack("<8i32s", 60, 100, 100, 100, 0, 0, 50, 0, "梅明朝".encode("cp932"))
                require(defaults[0] == expected, "首次保存的默认主设置不符")
                require(defaults[1][:108] == supplied[:108] and defaults[1][120:] == supplied[120:],
                        "默认键位与随附文件的按键映射不同")
            if scenario == "reset":
                require(run[0][-1] == defaults, "恢复默认后的文件与首次保存不同")
            saved = initial if scenario == "cancel" else final
            print(f"{scenario:8s} 存盘音量 {saved[0]:3d}，全屏 {saved[1]}，控件及两个文件一致", flush=True)

        # 256 的低字节为零，-2 的最低位为零，两者都应勾选全屏。
        for volume, full, discard in ((-1, 256, True), (-1, 256, False), (101, -2, False)):
            action = "取消" if discard else "保存"
            case = f"载入音量 {volume}、全屏 {full} 后直接{action}"
            run = []
            for exe in programs:
                try:
                    run.append(exercise_limits(exe, defaults, volume, full, discard))
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    raise RuntimeError(f"{case} / {exe.parent.name}，{error}") from error
            require(run[0] == run[1], f"{case} 时两个版本的控件或文件不同")
            state = run[0][0]
            print(f"{case}，控件显示 {state[0]} 和 {state[1]}，两个文件一致", flush=True)

        run = []
        for exe in programs:
            try:
                run.append(exercise_volume(exe, defaults))
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                raise RuntimeError(f"音量往返 / {exe.parent.name}，{error}") from error
        require(run[0] == run[1], "音量往返时两个版本的文件不同")
        print("音量 0–100 往返，201 次显示正确，保存后只有主音量变化", flush=True)

        for reset in (False, True):
            action = "恢复默认后保存" if reset else "直接保存"
            run = []
            for exe in programs:
                try:
                    run.append(exercise_tabs(exe, defaults, reset))
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    raise RuntimeError(f"手柄页{action} / {exe.parent.name}，{error}") from error
            require(run[0] == run[1], f"手柄页{action}时两个版本的控件或文件不同")
            print(f"手柄页{action}，两个输入页、设备选择及两个文件一致", flush=True)

        for payload_size, key_size in ((4, 8), (8, 36), (12, 108), (20, 112), (24, 120), (28, 156)):
            case = f"主设置载荷 {payload_size} B，键位文件 {key_size} B"
            run = []
            for exe in programs:
                try:
                    run.append(exercise_prefix(exe, defaults, payload_size, key_size))
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    raise RuntimeError(f"{case} / {exe.parent.name}，{error}") from error
            require(run[0] == run[1], f"{case} 时两个版本的控件或文件不同")
            print(f"{case}，已有字段、补齐的默认值及两个文件一致", flush=True)

        for existing in (False, True):
            case = "程序目录已有设置" if existing else "程序目录首次保存"
            run = []
            for exe in programs:
                try:
                    run.append(exercise_directory(exe, defaults, existing))
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    raise RuntimeError(f"{case} / {exe.parent.name}，{error}") from error
            require(run[0] == run[1], f"{case} 时，两个版本的控件或文件不同")
            print(f"{case}，从其他目录启动时均只读写程序目录中的设置", flush=True)

        messages = []
        for busy in (("keyconfig.dat",), ("config.dat",), ("keyconfig.dat", "config.dat")):
            run = []
            for exe in programs:
                try:
                    run.append(exercise_busy(exe, defaults, busy))
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    raise RuntimeError(f"占用 {busy} / {exe.parent.name}，{error}") from error
            require(run[0] == run[1], f"占用 {busy} 时，两个版本的错误提示、控件状态或文件不同")
            alerts = run[0][2]
            if len(busy) == 1:
                messages.extend(alerts)
            else:
                require(messages[0] != messages[1] and alerts == messages, "两个文件的错误提示或顺序不符")
            print(f"占用 {'、'.join(busy)} 时，错误提示、窗口状态及两个文件一致", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--single-instance", action="store_true",
                        help="另外测试原版单实例限制，运行期间请勿启动游戏或其他配置工具")
    compare(single_instance=parser.parse_args().single_instance)
