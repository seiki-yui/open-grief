#include "NativeDialog.h"

CNativeDialog* CNativeDialog::s_pendingDialog = NULL;

CNativeDialog::CNativeDialog()
{
    m_hWnd = NULL;
    m_prevWndProc = NULL;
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
    if (m_hWnd == NULL)
    {
        s_pendingDialog = this;
        m_hWnd = CreateDialogParamA(hInstance, templateName, hParent, DialogProc, 0);
        if (IsWindow(m_hWnd) == TRUE)
        {
            GetWindowMap().insert(std::make_pair(m_hWnd, this));
        }
    }
    return m_hWnd;
}

INT_PTR CALLBACK CNativeDialog::DialogProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam)
{
    std::map<HWND, CNativeWindow*>& wmap = GetWindowMap();
    std::map<HWND, CNativeWindow*>::iterator it = wmap.find(hWnd);
    if (it != wmap.end())
    {
        LRESULT result = 0;
        bool handled = it->second->OnMessage(hWnd, msg, wParam, lParam, &result);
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
            it->second->m_hBrush != NULL)
        {
            return reinterpret_cast<LRESULT>(it->second->m_hBrush);
        }
        return result;
    }

    if (msg == WM_INITDIALOG)
    {
        if (s_pendingDialog != NULL)
        {
            CNativeDialog* dlg = s_pendingDialog;
            wmap.insert(std::make_pair(hWnd, dlg));
            s_pendingDialog->m_hWnd = hWnd;
            s_pendingDialog = NULL;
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

bool CNativeDialog::OnMessage(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* result)
{
    return CNativeWindow::OnMessage(hWnd, msg, wParam, lParam, result);
}
