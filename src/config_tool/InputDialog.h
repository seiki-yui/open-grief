#pragma once
#include "NativeWindow.h"
#include "InputEdit.h"

// 按键配置子对话框（ID 103 键盘页 / ID 104 手柄页，对应原版 CInputDialog）
class CInputDialog : public CNativeDialog
{
public:
    static const int kTotalBindings = 27;  // P1-P3 各 9 键

    CInputDialog();
    virtual ~CInputDialog();

    virtual bool OnMessage(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* result);

    CInputEdit& GetEdit(int index) { return m_edits[index]; }

protected:
    CInputEdit m_edits[kTotalBindings];
};
