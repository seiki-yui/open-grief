#include "InputDialog.h"

CInputDialog::CInputDialog()
{
}

CInputDialog::~CInputDialog()
{
}

bool CInputDialog::OnMessage(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* result)
{
    if (msg == WM_COMMAND)
    {
        WORD notify = HIWORD(wParam);
        if (notify == EN_SETFOCUS || notify == EN_KILLFOCUS)
        {
            HWND hCtrl = GetDlgItem(m_hWnd, LOWORD(wParam));
            SendMessageA(hCtrl, EM_SETSEL, 0, 0);
            InvalidateRect(hCtrl, NULL, TRUE);
            return true;
        }
    }
    return CNativeDialog::OnMessage(hWnd, msg, wParam, lParam, result);
}
