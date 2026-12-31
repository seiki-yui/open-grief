#pragma once
#include "NativeWindow.h"

// 按键输入编辑框控件（对应原版 CInputEdit，大小 0x5C 字节）
class CInputEdit : public CNativeWindow
{
public:
    CInputEdit();
    virtual ~CInputEdit();

    int GetValue() const { return m_value; }
    int& GetValueRef() { return m_value; }
    void SetValue(int value) { m_value = value; }
    int GetDeviceType() const { return m_devType; }
    void SetDeviceType(int devType) { m_devType = devType; }

protected:
    bool OnPaint(WPARAM wParam, LPARAM lParam);
    bool OnEraseBkgnd(WPARAM wParam, LPARAM lParam);
    bool OnMouseClick(WPARAM wParam, LPARAM lParam);

    HBRUSH m_hBrushNormal;  // +0x48
    HBRUSH m_hBrushFocus;   // +0x4C
    HFONT m_hFont;          // +0x50
    int m_value;            // +0x54 (DIK 键码或手柄按键/轴索引，无效为 -1)
    int m_devType;          // +0x58 (0 = 键盘, 1 = 手柄，初始 -1)
};
