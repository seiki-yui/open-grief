#include "NativeWindow.h"



CNativeDialog* CNativeDialog::s_pendingDialog = NULL;



std::map<HWND, CNativeWindow*>& CNativeWindow::GetWindowMap()

{

    static std::map<HWND, CNativeWindow*> s_windowMap;

    return s_windowMap;

}



CNativeWindow::CNativeWindow()

    : m_hWnd(NULL)

    , m_prevWndProc(NULL)

    , m_dlgCode(0x84)

    , m_notifyResult(0)

    , m_hBrush(NULL)

{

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



void CNativeWindow::RegisterMessage(UINT msg, const MsgHandler& handler)

{

    m_msgHandlers[msg] = handler;

}



void CNativeWindow::RegisterCommand(UINT id, const MsgHandler& handler)

{

    m_cmdHandlers[id] = handler;

}



void CNativeWindow::RegisterNotify(UINT id, UINT code, const NotifyHandler& handler)

{

    m_notifyMap[id][code] = handler;

}



bool CNativeWindow::OnMessage(HWND /*hWnd*/, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* /*result*/)

{

    bool handled = false;

    if (msg == WM_COMMAND)

    {

        std::map<UINT, MsgHandler>::iterator it = m_cmdHandlers.find(LOWORD(wParam));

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

            std::map<UINT, NotifyHandler>::iterator it2 = it->second.find(pnm->code);

            if (it2 != it->second.end())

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



bool CNativeWindow::Subclass(HWND hWnd)

{

    if (m_hWnd != NULL)

    {

        return false;

    }

    m_hWnd = hWnd;

    GetWindowMap()[hWnd] = this;

    m_prevWndProc = reinterpret_cast<WNDPROC>(

        SetWindowLongA(hWnd, GWL_WNDPROC, reinterpret_cast<LONG>(WindowProc)));

    return true;

}



bool CNativeWindow::Unsubclass()

{

    if (m_prevWndProc == NULL)

    {

        return false;

    }

    std::map<HWND, CNativeWindow*>& wmap = GetWindowMap();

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



LRESULT CALLBACK CNativeWindow::WindowProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam)

{

    LRESULT result = 0;

    if (msg == WM_SYSCOMMAND)

    {

        if (wParam == SC_MINIMIZE)

        {

            SetFocus(NULL);

        }

    }

    else if ((msg == WM_ACTIVATE || msg == WM_SHOWWINDOW) && wParam == 0)

    {

        SetFocus(NULL);

    }



    std::map<HWND, CNativeWindow*>& wmap = GetWindowMap();

    std::map<HWND, CNativeWindow*>::iterator it = wmap.find(hWnd);

    if (it == wmap.end())

    {

        return DefWindowProcA(hWnd, msg, wParam, lParam);

    }



    CNativeWindow* self = it->second;

    WNDPROC prev = self->m_prevWndProc;

    bool handled = self->OnMessage(hWnd, msg, wParam, lParam, &result);



    if (msg == WM_DESTROY)

    {

        self->Unsubclass();

    }

    else if (msg == WM_GETDLGCODE)

    {

        return self->m_dlgCode;

    }

    else if (handled && msg == WM_NOTIFY)

    {

        return self->m_notifyResult;

    }

    else if ((msg == WM_CTLCOLORDLG || msg == WM_CTLCOLORSTATIC || msg == WM_CTLCOLOREDIT) &&

             self->m_hBrush != NULL)

    {

        return reinterpret_cast<LRESULT>(self->m_hBrush);

    }



    if (!handled)

    {

        if (prev != NULL)

        {

            return CallWindowProcA(prev, hWnd, msg, wParam, lParam);

        }

        return DefWindowProcA(hWnd, msg, wParam, lParam);

    }

    return (msg != WM_CREATE) ? result : 0;

}



CNativeDialog::CNativeDialog()

{

}



CNativeDialog::~CNativeDialog()

{

}



INT_PTR CNativeDialog::DoModal(HINSTANCE hInstance, LPCTSTR templateName, HWND hParent)

{

    if (m_hWnd != NULL)

    {

        return -1;

    }

    s_pendingDialog = this;

    return DialogBoxParamA(hInstance, templateName, hParent, DialogProc, 0);

}



HWND CNativeDialog::CreateModeless(HINSTANCE hInstance, LPCTSTR templateName, HWND hParent)

{

    if (m_hWnd != NULL)

    {

        return NULL;

    }

    s_pendingDialog = this;

    return CreateDialogParamA(hInstance, templateName, hParent, DialogProc, 0);

}



INT_PTR CALLBACK CNativeDialog::DialogProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam)

{

    std::map<HWND, CNativeWindow*>& wmap = GetWindowMap();

    std::map<HWND, CNativeWindow*>::iterator it = wmap.find(hWnd);

    if (it == wmap.end())

    {

        if (msg == WM_INITDIALOG)

        {

            if (s_pendingDialog != NULL)

            {

                CNativeDialog* dlg = s_pendingDialog;

                s_pendingDialog = NULL;

                wmap[hWnd] = dlg;

                dlg->m_hWnd = hWnd;

                std::map<UINT, MsgHandler>::iterator mit = dlg->m_msgHandlers.find(WM_INITDIALOG);

                if (mit != dlg->m_msgHandlers.end())

                {

                    mit->second(wParam, lParam);

                }

            }

            return TRUE;

        }

        return FALSE;

    }



    LRESULT result = 0;

    CNativeWindow* self = it->second;

    bool handled = self->OnMessage(hWnd, msg, wParam, lParam, &result);

    if (handled && result == 0)

    {

        result = 1;

    }

    if (msg == WM_DESTROY)

    {

        wmap.erase(it);

        return result;

    }

    if ((msg == WM_CTLCOLORDLG || msg == WM_CTLCOLORSTATIC || msg == WM_CTLCOLOREDIT) &&

        self->m_hBrush != NULL)

    {

        return reinterpret_cast<LRESULT>(self->m_hBrush);

    }

    return result;

}

