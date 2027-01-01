#pragma once
#include "NativeWindow.h"
#include <cstring>

struct KeyNameEntry
{
    int code;
    char name[32];
};

extern KeyNameEntry g_KeyNameTable[111];
extern KeyNameEntry g_PadNameTable[50];

// 按键输入编辑框控件（对应原版 CInputEdit，大小 0x5C 字节）
class CInputEdit : public CNativeWindow
{
public:
    CInputEdit()
        : m_value(-1)
        , m_devType(-1)
    {
        m_hBrushNormal = CreateSolidBrush(RGB(255, 255, 255));
        m_hBrushFocus = CreateSolidBrush(RGB(255, 128, 128));
        // Shift-JIS: "ＭＳ ゴシック"
        m_hFont = CreateFontA(12, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
                              SHIFTJIS_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                              DEFAULT_QUALITY, DEFAULT_PITCH,
                              "\x82\x6c\x82\x72 \x83\x53\x83\x56\x83\x62\x83\x4e");
        RegisterMessage(WM_PAINT, &CInputEdit::OnPaint, this);
        RegisterMessage(WM_ERASEBKGND, &CInputEdit::OnEraseBkgnd, this);
        RegisterMessage(WM_DRAWITEM, &CInputEdit::OnEraseBkgnd, this);
        RegisterMessage(WM_LBUTTONDOWN, &CInputEdit::OnMouseClick, this);
        RegisterMessage(WM_RBUTTONDOWN, &CInputEdit::OnMouseClick, this);
        RegisterMessage(WM_LBUTTONDBLCLK, &CInputEdit::OnMouseClick, this);
    }

    virtual ~CInputEdit()
    {
        if (m_hBrushNormal != NULL) DeleteObject(m_hBrushNormal);
        if (m_hBrushFocus != NULL) DeleteObject(m_hBrushFocus);
        if (m_hFont != NULL) DeleteObject(m_hFont);
    }

    int GetValue() const { return m_value; }
    int& GetValueRef() { return m_value; }
    void SetValue(int value) { m_value = value; }
    int GetDeviceType() const { return m_devType; }
    void SetDeviceType(int devType) { m_devType = devType; }

protected:
    bool OnMouseClick(WPARAM wParam, LPARAM /*lParam*/)
    {
        SendMessageA(GetDlgItem(GetHandle(), LOWORD(wParam)), EM_SETSEL, 0, 0);
        SetFocus(GetHandle());
        InvalidateRect(GetHandle(), NULL, TRUE);
        return true;
    }

    bool OnPaint(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        HideCaret(GetHandle());
        PAINTSTRUCT ps;
        HDC hdc = BeginPaint(GetHandle(), &ps);
        if (hdc != NULL)
        {
            RECT rc;
            GetClientRect(GetHandle(), &rc);
            HWND hWnd = GetHandle();
            if (GetFocus() == hWnd)
            {
                FillRect(hdc, &rc, m_hBrushFocus);
            }
            else
            {
                FillRect(hdc, &rc, m_hBrushNormal);
            }

            const char* text = "#D/K";
            if (m_devType < 0)
            {
                for (unsigned int i = 0; i < 111; ++i)
                {
                    if (g_KeyNameTable[i].code == m_value) text = g_KeyNameTable[i].name;
                }
            }
            else
            {
                for (unsigned int i = 0; i < 50; ++i)
                {
                    if (g_PadNameTable[i].code == m_value) text = g_PadNameTable[i].name;
                }
            }
            if (m_value == -1) text = "";

            HGDIOBJ oldFont = SelectObject(hdc, m_hFont);
            SetBkMode(hdc, TRANSPARENT);
            rc.top += 2;
            DrawTextA(hdc, text, static_cast<int>(strlen(text)), &rc,
                      DT_CENTER | DT_VCENTER | DT_EDITCONTROL | DT_END_ELLIPSIS);
            SelectObject(hdc, oldFont);
            EndPaint(GetHandle(), &ps);
        }
        return true;
    }

    bool OnEraseBkgnd(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        return true;
    }

    HBRUSH m_hBrushNormal;  // +0x48
    HBRUSH m_hBrushFocus;   // +0x4C
    HFONT m_hFont;          // +0x50
    int m_value;            // +0x54 (DIK 键码或手柄按键/轴索引，无效为 -1)
    int m_devType;          // +0x58 (0 = 键盘, 1 = 手柄，初始 -1)
};
