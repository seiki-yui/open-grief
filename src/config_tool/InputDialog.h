#pragma once
#include "NativeWindow.h"
#include "InputEdit.h"
#include <map>

// 27 个按键编辑框控件 ID（对应原版 0x004471C0）
extern const int g_EditCtrlIds[27];

// 按键配置子对话框（ID 103 键盘页 / ID 104 手柄页，对应原版 CInputDialog）
class CInputDialog : public CNativeDialog
{
public:
    static const int kTotalBindings = 27;  // P1-P3 各 9 键

    CInputDialog();
    virtual ~CInputDialog();

    virtual bool OnMessage(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* result);

    CInputEdit& GetEdit(int index) { return m_edits[index]; }
    int GetSelectedGamepad(HWND edit);

    typedef std::map<HWND, CInputEdit*> EditMap;
    EditMap& GetEditMap() { return m_hwndToEdit; }

protected:
    bool OnInitDialog(WPARAM wParam, LPARAM lParam);

    HBRUSH m_hBrushWhite;                     // +0x48
    HBRUSH m_hBrushRed;                       // +0x4C
    CInputEdit m_edits[kTotalBindings];       // +0x50 (27 * 0x5C = 0x9B4)
    std::map<int, CInputEdit*> m_idToEdit;    // +0xA04
    EditMap m_hwndToEdit;                     // +0xA14
};
