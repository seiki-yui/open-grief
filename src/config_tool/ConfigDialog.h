#pragma once
#include "NativeWindow.h"
#include "InputDialog.h"

// 游戏设置主对话框（ID 101，对应原版 CConfigDialog）
class CConfigDialog : public CNativeDialog
{
public:
    CConfigDialog();

protected:
    bool OnInitDialog(WPARAM wParam, LPARAM lParam);
    void ResetKeyDefaults();
    bool OnTabChange(NMHDR* pnm);
    void FocusNextEdit(HWND hCurrent);
    bool OnTimer(WPARAM wParam, LPARAM lParam);
    bool OnHScroll(WPARAM wParam, LPARAM lParam);
    bool OnDefault(WPARAM wParam, LPARAM lParam);
    bool OnOK(WPARAM wParam, LPARAM lParam);
    bool OnCancel(WPARAM wParam, LPARAM lParam);
    bool OnClose(WPARAM wParam, LPARAM lParam);
    bool OnDestroy(WPARAM wParam, LPARAM lParam);

    HWND m_hTab;                 // +0x48
    CInputDialog m_keyDialog;    // +0x4C
    CInputDialog m_padDialog;    // +0xA70
    HWND m_hPadCombo[3];         // +0x1494
    bool m_waitRelease;          // +0x14A0
};
