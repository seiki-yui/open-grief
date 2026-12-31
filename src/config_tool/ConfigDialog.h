#pragma once
#include "NativeWindow.h"
#include "InputDialog.h"

// 游戏设置主对话框（ID 101，对应原版 CConfigDialog）
class CConfigDialog : public CNativeDialog
{
public:
    CConfigDialog();
    virtual ~CConfigDialog();

protected:
    bool OnInitDialog(WPARAM wParam, LPARAM lParam);
    bool OnOK(WPARAM wParam, LPARAM lParam);
    bool OnCancel(WPARAM wParam, LPARAM lParam);
    bool OnDefault(WPARAM wParam, LPARAM lParam);
    bool OnTabChange(NMHDR* pnm);

    CInputDialog m_keyDialog;
    CInputDialog m_padDialog;
};
