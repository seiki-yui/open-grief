#include "NativeWindow.h"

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

LRESULT CALLBACK CNativeWindow::WindowProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam)
{
    LRESULT result = 0;
    if ((msg == WM_SYSCOMMAND && wParam == SC_MINIMIZE) ||
        (msg == WM_ACTIVATE && wParam == 0) ||
        (msg == WM_SHOWWINDOW && wParam == 0))
    {
        SetFocus(NULL);
    }

    std::map<HWND, CNativeWindow*>& wmap = GetWindowMap();
    std::map<HWND, CNativeWindow*>::iterator it = wmap.find(hWnd);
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
    std::map<HWND, CNativeWindow*> wmap = GetWindowMap();
    std::map<HWND, CNativeWindow*>::iterator it = wmap.find(m_hWnd);
    if (it != wmap.end())
    {
        wmap.erase(it);
    }
    SetWindowLongA(m_hWnd, GWL_WNDPROC, reinterpret_cast<LONG>(m_prevWndProc));
    m_prevWndProc = NULL;
    m_hWnd = NULL;
    return true;
}

std::map<HWND, CNativeWindow*>& CNativeWindow::GetWindowMap()
{
    static std::map<HWND, CNativeWindow*> s_windowMap;
    return s_windowMap;
}
