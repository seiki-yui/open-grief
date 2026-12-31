#include <windows.h>
#include <lmcons.h>
#include <stdio.h>
#include <string.h>
#include "NativeDialog.h"
#include "FilePath.h"
#include "InputState.h"

// 只链接到独立测试程序。失败时保留源码行号，不输出文件内容或用户名。
#define CHECK(condition) do { if (!(condition)) { fprintf(stderr, "line %d: %s\n", __LINE__, #condition); return false; } } while (0)

static LONG WINAPI TestFilter(EXCEPTION_POINTERS*)
{
    return EXCEPTION_CONTINUE_SEARCH;
}

// 直接构造输入快照，不枚举或获取本机设备。
static bool TestPadState()
{
    DIJOYSTATE state = { 0 };
    state.rgdwPOV[0] = 0xFFFFFFFF;
    CHECK(GetPadButtonState(NULL, 0x300) == 0);
    CHECK(GetPadButtonState(&state, -1) == 0);
    CHECK(GetPressedPadInput(-1) == -1 && GetPressedPadInput(0) == -1);
    CHECK(!g_input.IsPadInputPressed(0, 0x300));
    for (int i = 0; i < 32; ++i)
    {
        unsigned char value = static_cast<unsigned char>(0x80 + i);
        state.rgbButtons[i] = value;
        CHECK(GetPadButtonState(&state, i) == value);
        CHECK(GetPadButtonState(&state, 0x300 + i) == value);
    }
    CHECK(GetPadButtonState(&state, 0x20) == 0);
    CHECK(GetPadButtonState(&state, 0x210) == 0);
    CHECK(GetPadButtonState(&state, 0x320) == 0);
    CHECK(GetPadAxis(&state, 0x108) == 0.0f);

    LONG* const axes[] = { &state.lX, &state.lY, &state.lZ, &state.lRx, &state.lRy, &state.lRz };
    const int positive[] = { 0x200, 0x201, 0x202, 0x206, 0x207, 0x208 };
    const int negative[] = { 0x203, 0x204, 0x205, 0x209, 0x20A, 0x20B };
    const LONG values[] = { -1000, -501, -500, -499, 0, 499, 500, 501, 1000 };
    for (int axis = 0; axis < 6; ++axis)
    {
        for (size_t i = 0; i < _countof(values); ++i)
        {
            *axes[axis] = values[i];
            float delta = GetPadAxis(&state, 0x100 + axis) * 1000.0f - values[i];
            CHECK(delta > -0.001f && delta < 0.001f);
            for (int j = 0; j < 6; ++j)
            {
                CHECK(CheckPadInput(&state, positive[j]) == (j == axis && values[i] > 500));
                CHECK(CheckPadInput(&state, negative[j]) == (j == axis && values[i] < -500));
            }
        }
        *axes[axis] = 0;
    }

    // 方向帽以百分之一度表示，正上方为零。低 16 位全为 1 时居中。
    const struct { DWORD angle; int x; int y; } cases[] = {
        { 0, 0, -1 }, { 1, 1, -1 }, { 8999, 1, -1 }, { 9000, 1, 0 },
        { 9001, 1, 1 }, { 17999, 1, 1 }, { 18000, 0, 1 }, { 18001, -1, 1 },
        { 26999, -1, 1 }, { 27000, -1, 0 }, { 27001, -1, -1 }, { 35999, -1, -1 },
        { 0xFFFF, 0, 0 }, { 0x1234FFFF, 0, 0 }, { 0xFFFFFFFF, 0, 0 }
    };
    for (size_t i = 0; i < _countof(cases); ++i)
    {
        state.rgdwPOV[0] = cases[i].angle;
        CHECK(GetPadAxis(&state, 0x106) == cases[i].x);
        CHECK(GetPadAxis(&state, 0x107) == cases[i].y);
        CHECK(CheckPadInput(&state, 0x20C) == (cases[i].y < 0));
        CHECK(CheckPadInput(&state, 0x20D) == (cases[i].x > 0));
        CHECK(CheckPadInput(&state, 0x20E) == (cases[i].y > 0));
        CHECK(CheckPadInput(&state, 0x20F) == (cases[i].x < 0));
    }
    return true;
}

static bool TestPaths()
{
    const char text[] = "OpenGrief";
    char path[MAX_PATH];
    CHECK(GetFullPath("probe.bin", path, sizeof(path)));
    CHECK(!GetFullPath("probe.bin", path, 1));
    CHECK(GetFullPath("probe.bin", path, sizeof(path)));
    CHECK(SaveBinaryFile(path, text, sizeof(text)));
    CHECK(!SaveBinaryFile("missing\\probe.bin", text, sizeof(text)));
    char directory[MAX_PATH];
    GetDirectoryName(path, directory, sizeof(directory));
    CHECK(std::string(directory) + "probe.bin" == path);
    CHECK(CreateDirectoryA("folder.bin", NULL));
    std::string absolute = path;
    for (size_t i = 0; i < absolute.size(); ++i)
    {
        if (absolute[i] == '\\') absolute[i] = '/';
    }
    std::string normalized = ".\\folder.bin/../probe.bin";
    GetFullPath(normalized);
    CHECK(normalized == absolute);
    GetFullPath(normalized);
    CHECK(normalized == absolute);
    normalized = path;
    GetFullPath(normalized);
    CHECK(normalized == absolute);
    std::vector<std::string> files;
    CHECK(GetFileList("*.bin", files));
    CHECK(files.size() == 1 && files[0] == "probe.bin");
    CHECK(!GetFileList("missing\\*.bin", files));
    CHECK(files.size() == 1);

    g_modulePath.Initialize(NULL, GetModuleHandleA(NULL));
    std::string relative;
    g_modulePath.GetRelativePath(path, relative);
    CHECK(relative == "probe.bin");
    g_modulePath.GetRelativePath(".\\probe.bin", path, sizeof(path));
    CHECK(strcmp(path, "probe.bin") == 0);
    CHECK(SetCurrentDirectoryA("folder.bin"));
    SetModuleDirectory();
    CHECK(GetFileAttributesA("probe.bin") != INVALID_FILE_ATTRIBUTES);

    char name[UNLEN + 1];
    DWORD size = sizeof(name);
    CHECK(GetUserNameA(name, &size));
    CHECK(GetUserNameString() == name);
    LPTOP_LEVEL_EXCEPTION_FILTER previous = SetExceptionHandler(TestFilter);
    CHECK(SetExceptionHandler(previous) == TestFilter);
    return true;
}

static int commandCalls;
static int doubleClickCalls;
static int notifyCalls;

static bool OnCommand(WPARAM wParam, LPARAM lParam)
{
    ++commandCalls;
    return wParam == MAKEWPARAM(42, BN_CLICKED) && lParam == 123;
}

static bool OnDoubleClick(WPARAM wParam, LPARAM lParam)
{
    ++doubleClickCalls;
    return wParam == MAKEWPARAM(42, BN_DOUBLECLICKED) && lParam == 456;
}

class TestCommandWindow : public CNativeWindow
{
public:
    TestCommandWindow() : clicks(0), doubleClicks(0) {}

    bool OnClick(WPARAM wParam, LPARAM lParam)
    {
        ++clicks;
        return wParam == MAKEWPARAM(43, BN_CLICKED) && lParam == 123;
    }

    bool OnDoubleClick(WPARAM wParam, LPARAM lParam)
    {
        ++doubleClicks;
        return wParam == MAKEWPARAM(43, BN_DOUBLECLICKED) && lParam == 456;
    }

    int clicks;
    int doubleClicks;
};

static bool OnNotify(NMHDR* header)
{
    ++notifyCalls;
    return header->idFrom == 42 && header->code == 7;
}

static bool TestDispatch(HINSTANCE instance, const char* className, HWND first)
{
    TestCommandWindow window;
    CHECK(window.Create(instance, className, "dispatch", WS_OVERLAPPEDWINDOW, 320, 240, SW_HIDE));
    HWND handle = window.GetHandle();
    window.RegisterCommand(42, OnCommand);
    window.RegisterNotify(42, 7, OnNotify);
    LRESULT result = 0;
    CHECK(window.OnMessage(handle, WM_COMMAND, MAKEWPARAM(42, BN_CLICKED), 123, &result));
    CHECK(!window.OnMessage(handle, WM_COMMAND, MAKEWPARAM(42, BN_DOUBLECLICKED), 123, &result));
    CHECK(!window.OnMessage(handle, WM_COMMAND, MAKEWPARAM(43, BN_CLICKED), 123, &result));
    CHECK(commandCalls == 1);

    // 相同控件的不同通知应共存。普通回调和成员函数都要保留完整的 wParam。
    window.RegisterCommand(42, BN_DOUBLECLICKED, OnDoubleClick);
    CHECK(window.OnMessage(handle, WM_COMMAND, MAKEWPARAM(42, BN_DOUBLECLICKED), 456, &result));
    CHECK(!window.OnMessage(handle, WM_COMMAND, MAKEWPARAM(42, BN_SETFOCUS), 123, &result));
    CHECK(commandCalls == 1 && doubleClickCalls == 1);
    CHECK(window.RegisterCommand(43, &TestCommandWindow::OnClick, &window));
    CHECK(window.RegisterCommand(43, BN_DOUBLECLICKED, &TestCommandWindow::OnDoubleClick, &window));
    CHECK(window.OnMessage(handle, WM_COMMAND, MAKEWPARAM(43, BN_CLICKED), 123, &result));
    CHECK(window.OnMessage(handle, WM_COMMAND, MAKEWPARAM(43, BN_DOUBLECLICKED), 456, &result));
    CHECK(!window.OnMessage(handle, WM_COMMAND, MAKEWPARAM(43, BN_SETFOCUS), 123, &result));
    CHECK(window.clicks == 1 && window.doubleClicks == 1);

    NMHDR header = { handle, 42, 7 };
    LPARAM data = reinterpret_cast<LPARAM>(&header);
    CHECK(window.OnMessage(handle, WM_NOTIFY, 42, data, &result));
    header.idFrom = 43;
    CHECK(!window.OnMessage(handle, WM_NOTIFY, 43, data, &result));
    header.idFrom = 42;
    header.code = 8;
    CHECK(!window.OnMessage(handle, WM_NOTIFY, 42, data, &result));
    CHECK(notifyCalls == 1);

    // 移除映射后窗口仍存在，消息不再转交给它，另一扇窗口的映射应保留。
    SendMessageA(handle, WM_COMMAND, MAKEWPARAM(42, BN_CLICKED), 123);
    CHECK(commandCalls == 2);
    CNativeWindow::RemoveWindow(handle);
    CNativeWindow::RemoveWindow(handle);
    CHECK(IsWindow(handle));
    CHECK(CNativeWindow::GetWindowMap().count(handle) == 0);
    CHECK(CNativeWindow::GetWindowMap().count(first) == 1);
    // 另一对象不能覆盖已登记的窗口，移除后的窗口可以重新登记。
    CNativeWindow* original = CNativeWindow::GetWindowMap().find(first)->second;
    CNativeWindow::AddWindow(first, &window);
    CHECK(CNativeWindow::GetWindowMap().find(first)->second == original);
    SendMessageA(handle, WM_COMMAND, MAKEWPARAM(42, BN_CLICKED), 123);
    CHECK(commandCalls == 2);
    CNativeWindow::AddWindow(handle, &window);
    SendMessageA(handle, WM_COMMAND, MAKEWPARAM(42, BN_CLICKED), 123);
    CHECK(commandCalls == 3 && doubleClickCalls == 1);
    CHECK(window.clicks == 1 && window.doubleClicks == 1);
    return true;
}

static bool TestWindow()
{
    HINSTANCE instance = GetModuleHandleA(NULL);
    const char className[] = "OpenGriefSharedWindowTest";
    CHECK(CNativeWindow::RegisterWindow(instance, className, MAKEINTRESOURCEA(1)));
    HWND handle = NULL;
    {
        CNativeWindow window;
        CHECK(window.Create(instance, className, "test", WS_OVERLAPPEDWINDOW, 320, 240, SW_HIDE));
        handle = window.GetHandle();
        CHECK(IsWindow(handle));
        CHECK(CNativeWindow::GetWindowMap().find(handle) != CNativeWindow::GetWindowMap().end());
        CHECK(!window.Create(instance, className, "second", WS_OVERLAPPEDWINDOW, 320, 240, SW_HIDE));
        window.SetTitle("new title");
        char title[32];
        CHECK(GetWindowTextA(handle, title, sizeof(title)) == 9);
        CHECK(strcmp(title, "new title") == 0);
        SIZE extent = window.GetTextSize(title);
        CHECK(extent.cx > 0 && extent.cy > 0);
        window.Center();
        RECT rect;
        CHECK(GetWindowRect(handle, &rect));
        CHECK(rect.left == (GetSystemMetrics(SM_CXSCREEN) - (rect.right - rect.left)) / 2);
        CHECK(rect.top == (GetSystemMetrics(SM_CYSCREEN) - (rect.bottom - rect.top)) / 2);
        CHECK(!IsWindowVisible(handle));
        CHECK(TestDispatch(instance, className, handle));
    }
    CHECK(!IsWindow(handle));
    CHECK(CNativeWindow::GetWindowMap().find(handle) == CNativeWindow::GetWindowMap().end());
    CHECK(UnregisterClassA(className, instance));
    return true;
}

class TestDialog : public CNativeDialog
{
public:
    TestDialog() : calls(0), registered(false), replacement(NULL) {}

    bool OnInit(WPARAM, LPARAM)
    {
        ++calls;
        std::map<HWND, CNativeWindow*>& windows = GetWindowMap();
        std::map<HWND, CNativeWindow*>::iterator it = windows.find(GetHandle());
        registered = it != windows.end() && it->second == this;
        if (registered && replacement != NULL)
        {
            RemoveWindow(GetHandle());
            AddWindow(GetHandle(), replacement);
        }
        return true;
    }

    int calls;
    bool registered;
    CNativeWindow* replacement;
};

static bool TestModeless(bool replace)
{
    HINSTANCE instance = GetModuleHandleA(NULL);
    CNativeWindow other;
    TestDialog dialog;
    if (replace) dialog.replacement = &other;
    CHECK(dialog.RegisterMessage(WM_INITDIALOG, &TestDialog::OnInit, &dialog));
    HWND handle = dialog.CreateModeless(instance, MAKEINTRESOURCEA(101), NULL);
    CHECK(IsWindow(handle) && dialog.GetHandle() == handle);
    CHECK(dialog.registered && dialog.calls == 1);
    CHECK(dialog.CreateModeless(instance, MAKEINTRESOURCEA(101), NULL) == handle);
    CHECK(dialog.calls == 1);
    // 初始化回调若更换了登记对象，CreateModeless 返回前的再次登记应保留该对象。
    std::map<HWND, CNativeWindow*>& windows = CNativeWindow::GetWindowMap();
    CHECK(windows.count(handle) == 1);
    CHECK(windows.find(handle)->second == (replace ? &other : &dialog));
    CHECK(DestroyWindow(handle));
    CHECK(windows.count(handle) == 0);
    return true;
}

// 定时器运行于测试进程的主线程。仅取消它自己打开的文件对话框。
static bool cancelled;

static void CALLBACK CancelDialog(HWND, UINT, UINT_PTR timer, DWORD)
{
    HWND window = GetActiveWindow();
    char name[32];
    if (window && GetWindowThreadProcessId(window, NULL) == GetCurrentThreadId() &&
        GetClassNameA(window, name, sizeof(name)) && strcmp(name, "#32770") == 0)
    {
        cancelled = PostMessageA(window, WM_COMMAND, IDCANCEL, 0) != FALSE;
        KillTimer(NULL, timer);
    }
}

static bool TestBrowse(bool save)
{
    char path[MAX_PATH] = "";
    cancelled = false;
    UINT_PTR timer = SetTimer(NULL, 0, 100, CancelDialog);
    CHECK(timer != 0);
    bool selected = BrowseFile(NULL, "Binary\0*.bin\0", path, sizeof(path), save);
    KillTimer(NULL, timer);
    CHECK(cancelled && !selected);
    CHECK(path[0] == '\0');
    return true;
}

int main()
{
    return TestPadState() && TestPaths() && TestWindow() && TestModeless(false) &&
           TestModeless(true) && TestBrowse(false) && TestBrowse(true) ? 0 : 1;
}
