#include "NativeWindow.h"
#include <cstring>

CNativeWindow::CNativeWindow()
{
    m_hWnd = NULL;
    m_prevWndProc = NULL;
    m_dlgCode = 0x84;
    m_notifyResult = 0;
    m_hBrush = NULL;
}

CNativeWindow::~CNativeWindow()
{
    if (IsWindow(m_hWnd))
    {
        DestroyWindow(m_hWnd);
    }
    if (m_hBrush != NULL)
    {
        DeleteObject(m_hBrush);
        m_hBrush = NULL;
    }
}

bool CNativeWindow::Subclass(HWND hWnd)
{
    m_hWnd = hWnd;
    GetWindowMap()[m_hWnd] = this;
    m_prevWndProc = reinterpret_cast<WNDPROC>(GetWindowLongA(m_hWnd, GWL_WNDPROC));
    SetWindowLongA(m_hWnd, GWL_WNDPROC, reinterpret_cast<LONG>(SubclassProc));
    return true;
}

LRESULT CALLBACK CNativeWindow::WindowProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam)
{
    LRESULT result = 0;
    if ((msg == WM_SYSCOMMAND && wParam == SC_MINIMIZE) ||
        (msg == WM_ACTIVATE && wParam == 0) ||
        (msg == WM_SHOWWINDOW && wParam == 0))
    {
        SetFocus(NULL);
    }

    WindowMap& wmap = GetWindowMap();
    WindowMap::iterator it = wmap.find(hWnd);
    bool handled = false;
    if (it != wmap.end())
    {
        WNDPROC prev = it->second->m_prevWndProc;
        it->second->m_notifyResult = 0;
        handled = it->second->OnMessage(hWnd, msg, wParam, lParam, &result);

        it = wmap.find(hWnd);
        if (it != wmap.end())
        {
            if (msg == WM_DESTROY)
            {
                it->second->Unsubclass();
                wmap.erase(it);
            }
            else if (msg == WM_GETDLGCODE)
            {
                return it->second->m_dlgCode;
            }
            else if (handled && msg == WM_NOTIFY)
            {
                return it->second->m_notifyResult;
            }
            else if ((msg == WM_CTLCOLORDLG || msg == WM_CTLCOLORSTATIC || msg == WM_CTLCOLOREDIT) &&
                     it->second->m_hBrush != NULL)
            {
                return reinterpret_cast<LRESULT>(it->second->m_hBrush);
            }

            if (!handled && prev != NULL)
            {
                return CallWindowProcA(prev, hWnd, msg, wParam, lParam);
            }
        }
    }

    if (!handled)
    {
        return DefWindowProcA(hWnd, msg, wParam, lParam);
    }
    return (msg != WM_CREATE) ? result : 0;
}

LRESULT CALLBACK CNativeWindow::SubclassProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam)
{
    return WindowProc(hWnd, msg, wParam, lParam);
}

bool CNativeWindow::OnMessage(HWND /*hWnd*/, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* /*result*/)
{
    bool handled = false;
    if (msg == WM_COMMAND)
    {
        std::map<UINT, MsgHandler>::iterator it = m_cmdHandlers.find(wParam);
        if (it != m_cmdHandlers.end())
        {
            handled = it->second(wParam, lParam);
        }
    }
    else if (msg == WM_NOTIFY)
    {
        NMHDR* pnm = reinterpret_cast<NMHDR*>(lParam);
        std::map<UINT, std::map<UINT, NotifyHandler> >::iterator it = m_notifyMap.find(pnm->idFrom);
        if (it != m_notifyMap.end())
        {
            std::map<UINT, NotifyHandler>& handlers = it->second;
            std::map<UINT, NotifyHandler>::iterator it2 = handlers.find(pnm->code);
            if (it2 != handlers.end())
            {
                handled = it2->second(pnm);
            }
        }
    }

    std::map<UINT, MsgHandler>::iterator mit = m_msgHandlers.find(msg);
    if (mit != m_msgHandlers.end())
    {
        return mit->second(wParam, lParam);
    }
    return handled;
}

bool CNativeWindow::Unsubclass()
{
    if (m_prevWndProc == NULL)
    {
        return false;
    }
    WindowMap wmap = GetWindowMap();
    WindowMap::iterator it = wmap.find(m_hWnd);
    if (it != wmap.end())
    {
        wmap.erase(it);
    }
    SetWindowLongA(m_hWnd, GWL_WNDPROC, reinterpret_cast<LONG>(m_prevWndProc));
    m_prevWndProc = NULL;
    m_hWnd = NULL;
    return true;
}

CNativeWindow::WindowMap& CNativeWindow::GetWindowMap()
{
    static WindowMap s_windowMap;
    return s_windowMap;
}

void CNativeWindow::AddWindow(HWND hWnd, CNativeWindow* window)
{
    GetWindowMap().insert(std::pair<HWND, CNativeWindow*>(hWnd, window));
}

void CNativeWindow::Show(int cmd)
{
    if (IsWindow(m_hWnd))
    {
        ShowWindow(m_hWnd, cmd);
    }
}

// 窗口类注册与创建参数参照同版本程序的 Win32 初始化流程。注册一次后可复用该类。
bool CNativeWindow::RegisterWindow(HINSTANCE instance, LPCSTR className, LPCSTR icon)
{
    WNDCLASSEXA wc = { 0 };
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = WindowProc;
    wc.hInstance = instance;
    wc.hIcon = LoadIconA(instance, icon);
    wc.hIconSm = LoadIconA(instance, icon);
    wc.hCursor = LoadCursorA(NULL, IDC_ARROW);
    wc.hbrBackground = static_cast<HBRUSH>(GetStockObject(BLACK_BRUSH));
    wc.lpszClassName = className;
    return RegisterClassExA(&wc) != 0;
}

bool CNativeWindow::Create(HINSTANCE instance, LPCSTR className, LPCSTR title,
                           DWORD style, int width, int height, int cmdShow)
{
    if (IsWindow(m_hWnd))
    {
        return false;
    }
    m_hWnd = CreateWindowExA(WS_EX_APPWINDOW, className, title, style,
                             CW_USEDEFAULT, CW_USEDEFAULT, width, height,
                             NULL, NULL, instance, NULL);
    if (m_hWnd == NULL)
    {
        return false;
    }
    AddWindow(m_hWnd, this);
    ShowWindow(m_hWnd, cmdShow);
    UpdateWindow(m_hWnd);
    return true;
}

// 下面三个辅助操作依据共享窗口代码的系统依赖推断。
void CNativeWindow::Center()
{
    RECT rect;
    if (GetWindowRect(m_hWnd, &rect))
    {
        int x = (GetSystemMetrics(SM_CXSCREEN) - (rect.right - rect.left)) / 2;
        int y = (GetSystemMetrics(SM_CYSCREEN) - (rect.bottom - rect.top)) / 2;
        SetWindowPos(m_hWnd, NULL, x, y, 0, 0, SWP_NOZORDER | SWP_NOSIZE | SWP_NOACTIVATE);
    }
}

void CNativeWindow::SetTitle(LPCSTR title)
{
    SetWindowTextA(m_hWnd, title);
}

SIZE CNativeWindow::GetTextSize(LPCSTR text)
{
    SIZE size = { 0, 0 };
    HDC dc = GetDC(m_hWnd);
    if (dc != NULL)
    {
        GetTextExtentPoint32A(dc, text, static_cast<int>(strlen(text)), &size);
        ReleaseDC(m_hWnd, dc);
    }
    return size;
}
