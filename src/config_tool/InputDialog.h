#pragma once
#include "NativeDialog.h"
#include "InputState.h"
#include "InputEdit.h"
#include <imm.h>
#include <commctrl.h>
#include <map>

extern int g_EditCtrlIds[27];
static const int g_PadComboIds[3] = { 1007, 1008, 1009 };

// 按键配置子对话框（ID 103 键盘页 / ID 104 手柄页，对应原版 CInputDialog）
class CInputDialog : public CNativeDialog
{
public:
    static const int kTotalBindings = 27;  // P1-P3 各 9 键

    CInputDialog()
    {
        m_hBrushWhite = CreateSolidBrush(RGB(255, 255, 255));
        m_hBrushRed = CreateSolidBrush(RGB(255, 0, 0));
        RegisterMessage(WM_INITDIALOG, &CInputDialog::OnInitDialog, this);
    }

    ~CInputDialog()
    {
        if (m_hBrushWhite != NULL) DeleteObject(m_hBrushWhite);
        if (m_hBrushRed != NULL) DeleteObject(m_hBrushRed);
    }

    CInputEdit& GetEdit(int index) { return m_edits[index]; }
    int GetSelectedGamepad(HWND edit)
    {
        HMENU id = GetMenu(edit);
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            if (reinterpret_cast<HMENU>(g_EditCtrlIds[i]) == id)
            {
                return static_cast<int>(SendMessageA(
                    GetDlgItem(GetHandle(), g_PadComboIds[i / 9]), CB_GETCURSEL, 0, 0));
            }
        }
        return -1;
    }

    typedef std::map<HWND, CInputEdit*> EditMap;
    EditMap& GetEditMap() { return m_hwndToEdit; }

protected:
    bool OnInitDialog(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        ImmAssociateContext(GetHandle(), NULL);
        for (unsigned int i = 0; i < kTotalBindings; ++i)
        {
            m_edits[i].Subclass(GetDlgItem(GetHandle(), g_EditCtrlIds[i]));
            m_idToEdit[g_EditCtrlIds[i]] = &m_edits[i];
            m_hwndToEdit[GetDlgItem(GetHandle(), g_EditCtrlIds[i])] = &m_edits[i];
            ImmAssociateContext(m_edits[i].GetHandle(), NULL);
        }
        return true;
    }

public:
    virtual bool OnMessage(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* result)
    {
        if (msg == WM_COMMAND)
        {
            WORD notify = HIWORD(wParam);
            if (notify == EN_SETFOCUS || notify == EN_KILLFOCUS)
            {
                SendMessageA(GetDlgItem(GetHandle(), LOWORD(wParam)), EM_SETSEL, 0, 0);
                InvalidateRect(GetDlgItem(GetHandle(), LOWORD(wParam)), NULL, TRUE);
                return true;
            }
        }
        return CNativeDialog::OnMessage(hWnd, msg, wParam, lParam, result);
    }

protected:
    HBRUSH m_hBrushWhite;                     // +0x48
    HBRUSH m_hBrushRed;                       // +0x4C
    CInputEdit m_edits[kTotalBindings];       // +0x50 (27 * 0x5C = 0x9B4)
    std::map<int, CInputEdit*> m_idToEdit;    // +0xA04
    EditMap m_hwndToEdit;                     // +0xA14
};
