#include "InputEdit.h"
#include <imm.h>

CInputEdit::CInputEdit()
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
    RegisterMessage(WM_PAINT, std::tr1::bind(&CInputEdit::OnPaint, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterMessage(WM_ERASEBKGND, std::tr1::bind(&CInputEdit::OnEraseBkgnd, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
}

CInputEdit::~CInputEdit()
{
    if (m_hBrushNormal != NULL)
    {
        DeleteObject(m_hBrushNormal);
    }
    if (m_hBrushFocus != NULL)
    {
        DeleteObject(m_hBrushFocus);
    }
    if (m_hFont != NULL)
    {
        DeleteObject(m_hFont);
    }
}

bool CInputEdit::OnPaint(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    return false;
}

bool CInputEdit::OnEraseBkgnd(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    return true;
}
