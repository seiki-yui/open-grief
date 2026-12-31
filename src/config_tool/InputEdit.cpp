#include "InputDialog.h"
#include <imm.h>
#include <cstring>

struct KeyNameEntry
{
    int code;
    char name[32];
};

// 27 个按键编辑框控件 ID 顺序（P1-P3 各 9 键）
const int g_EditCtrlIds[27] = {
    1038, 1050, 1051, 1052, 1053, 1054, 1055, 1056, 1057, 1058, 1060, 1062, 1064, 1066, 1068, 1070, 1072, 1074, 1059, 1061, 1063, 1065, 1067, 1069, 1071, 1073, 1075
};

// 键盘 DIK 键码显示名表（精确提取自原版 0x00445B18，含 111 项，保留原版拼写 "Delele"）
static KeyNameEntry g_KeyNameTable[111] = {
    { 0x001, "ESC" },
    { 0x002, "1" },
    { 0x003, "2" },
    { 0x004, "3" },
    { 0x005, "4" },
    { 0x006, "5" },
    { 0x007, "6" },
    { 0x008, "7" },
    { 0x009, "8" },
    { 0x00A, "9" },
    { 0x00B, "0" },
    { 0x00C, "-" },
    { 0x00D, "=" },
    { 0x00E, "Back" },
    { 0x00F, "TAB" },
    { 0x010, "Q" },
    { 0x011, "W" },
    { 0x012, "E" },
    { 0x013, "R" },
    { 0x014, "T" },
    { 0x015, "Y" },
    { 0x016, "U" },
    { 0x017, "I" },
    { 0x018, "O" },
    { 0x019, "P" },
    { 0x01A, "[" },
    { 0x01B, "]" },
    { 0x01C, "Enter" },
    { 0x01D, "L-Ctrl" },
    { 0x01E, "A" },
    { 0x01F, "S" },
    { 0x020, "D" },
    { 0x021, "F" },
    { 0x022, "G" },
    { 0x023, "H" },
    { 0x024, "J" },
    { 0x025, "K" },
    { 0x026, "L" },
    { 0x027, ";" },
    { 0x028, "'" },
    { 0x029, "`" },
    { 0x02A, "L-Shift" },
    { 0x02B, "\\" },
    { 0x02C, "Z" },
    { 0x02D, "X" },
    { 0x02E, "C" },
    { 0x02F, "V" },
    { 0x030, "B" },
    { 0x031, "N" },
    { 0x032, "M" },
    { 0x033, "," },
    { 0x034, "." },
    { 0x035, "/" },
    { 0x036, "R-Shift" },
    { 0x037, "*" },
    { 0x038, "L-Menu" },
    { 0x039, "Space" },
    { 0x03B, "F1" },
    { 0x03C, "F2" },
    { 0x03D, "F3" },
    { 0x03E, "F4" },
    { 0x03F, "F5" },
    { 0x040, "F6" },
    { 0x041, "F7" },
    { 0x042, "F8" },
    { 0x043, "F9" },
    { 0x044, "F10" },
    { 0x045, "NumLock" },
    { 0x046, "ScrollLock" },
    { 0x047, "7" },
    { 0x048, "8" },
    { 0x049, "9" },
    { 0x04A, "-" },
    { 0x04B, "4" },
    { 0x04C, "5" },
    { 0x04D, "6" },
    { 0x04E, "+" },
    { 0x04F, "1" },
    { 0x050, "2" },
    { 0x051, "3" },
    { 0x052, "0" },
    { 0x053, "." },
    { 0x057, "F11" },
    { 0x058, "F12" },
    { 0x064, "F13" },
    { 0x065, "F14" },
    { 0x066, "F15" },
    { 0x07D, "\\" },
    { 0x08D, "=" },
    { 0x092, ":" },
    { 0x09C, "NumpadEnter" },
    { 0x09D, "R-Ctrl" },
    { 0x0B5, "/" },
    { 0x0B8, "R-Menu" },
    { 0x0C8, "\x81\xaa" },
    { 0x0C9, "PageUp" },
    { 0x0CB, "\x81\xa9" },
    { 0x0CD, "\x81\xa8" },
    { 0x0CF, "END" },
    { 0x0D0, "\x81\xab" },
    { 0x0D1, "PageDown" },
    { 0x0D2, "Insert" },
    { 0x0D3, "Delele" },
    { 0x0DB, "L-Win" },
    { 0x0DC, "R-Win" },
    { 0x0C5, "Pause" },
    { 0x0C7, "Home" },
    { 0x091, "@" },
    { 0x096, "AX" },
    { 0x079, "\x95\xcf\x8a\xb7" },
    { 0x07B, "\x96\xb3\x95\xcf\x8a\xb7" },
};

// 手柄按键/轴显示名表（精确提取自原版 0x00446AB8，含 50 项）
static KeyNameEntry g_PadNameTable[50] = {
    { 0x300, "\x83{\x83^\x83\x93""0" },
    { 0x301, "\x83{\x83^\x83\x93""1" },
    { 0x302, "\x83{\x83^\x83\x93""2" },
    { 0x303, "\x83{\x83^\x83\x93""3" },
    { 0x304, "\x83{\x83^\x83\x93""4" },
    { 0x305, "\x83{\x83^\x83\x93""5" },
    { 0x306, "\x83{\x83^\x83\x93""6" },
    { 0x307, "\x83{\x83^\x83\x93""7" },
    { 0x308, "\x83{\x83^\x83\x93""8" },
    { 0x309, "\x83{\x83^\x83\x93""9" },
    { 0x30A, "\x83{\x83^\x83\x93""10" },
    { 0x30B, "\x83{\x83^\x83\x93""11" },
    { 0x30C, "\x83{\x83^\x83\x93""12" },
    { 0x30D, "\x83{\x83^\x83\x93""13" },
    { 0x30E, "\x83{\x83^\x83\x93""14" },
    { 0x30F, "\x83{\x83^\x83\x93""15" },
    { 0x310, "\x83{\x83^\x83\x93""16" },
    { 0x200, "PadX+" },
    { 0x201, "PadY+" },
    { 0x202, "PadZ+" },
    { 0x203, "PadX-" },
    { 0x204, "PadY-" },
    { 0x205, "PadZ-" },
    { 0x206, "PadRX+" },
    { 0x207, "PadRY+" },
    { 0x208, "PadRZ+" },
    { 0x209, "PadRX-" },
    { 0x20A, "PadRY-" },
    { 0x20B, "PadRZ-" },
    { 0x20C, "Pad\x81\xaa" },
    { 0x20D, "Pad\x81\xa8" },
    { 0x20E, "Pad\x81\xab" },
    { 0x20F, "Pad\x81\xa9" },
    { 0x211, "PadSX+" },
    { 0x212, "PadSY+" },
    { 0x213, "PadSZ+" },
    { 0x214, "PadSX-" },
    { 0x215, "PadSY-" },
    { 0x216, "PadSZ-" },
    { 0x100, "X\x8e\xb2" },
    { 0x101, "Y\x8e\xb2" },
    { 0x102, "Z\x8e\xb2" },
    { 0x103, "rX\x8e\xb2" },
    { 0x104, "rY\x8e\xb2" },
    { 0x105, "rZ\x8e\xb2" },
    { 0x106, "POV_X" },
    { 0x107, "POV_Y" },
    { 0x108, "sX\x8e\xb2" },
    { 0x109, "sY\x8e\xb2" },
    { 0x10A, "sZ\x8e\xb2" },
};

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
    RegisterMessage(WM_PAINT, &CInputEdit::OnPaint, this);
    RegisterMessage(WM_ERASEBKGND, &CInputEdit::OnEraseBkgnd, this);
    RegisterMessage(WM_DRAWITEM, &CInputEdit::OnEraseBkgnd, this);
    RegisterMessage(WM_LBUTTONDOWN, &CInputEdit::OnMouseClick, this);
    RegisterMessage(WM_RBUTTONDOWN, &CInputEdit::OnMouseClick, this);
    RegisterMessage(WM_LBUTTONDBLCLK, &CInputEdit::OnMouseClick, this);
}

CInputEdit::~CInputEdit()
{
    if (m_hBrushNormal != NULL) DeleteObject(m_hBrushNormal);
    if (m_hBrushFocus != NULL) DeleteObject(m_hBrushFocus);
    if (m_hFont != NULL) DeleteObject(m_hFont);
}

bool CInputEdit::OnPaint(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    HideCaret(m_hWnd);
    PAINTSTRUCT ps;
    HDC hdc = BeginPaint(m_hWnd, &ps);
    if (hdc != NULL)
    {
        RECT rc;
        GetClientRect(m_hWnd, &rc);
        HWND hWnd = m_hWnd;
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
        EndPaint(m_hWnd, &ps);
    }
    return true;
}

bool CInputEdit::OnEraseBkgnd(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    return true;
}

bool CInputEdit::OnMouseClick(WPARAM wParam, LPARAM /*lParam*/)
{
    SendMessageA(GetDlgItem(m_hWnd, LOWORD(wParam)), EM_SETSEL, 0, 0);
    SetFocus(m_hWnd);
    InvalidateRect(m_hWnd, NULL, TRUE);
    return true;
}

CInputDialog::CInputDialog()
{
    m_hBrushWhite = CreateSolidBrush(RGB(255, 255, 255));
    m_hBrushRed = CreateSolidBrush(RGB(255, 0, 0));
    RegisterMessage(WM_INITDIALOG, &CInputDialog::OnInitDialog, this);
}

CInputDialog::~CInputDialog()
{
    if (m_hBrushWhite != NULL) DeleteObject(m_hBrushWhite);
    if (m_hBrushRed != NULL) DeleteObject(m_hBrushRed);
}

bool CInputDialog::OnInitDialog(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    ImmAssociateContext(m_hWnd, NULL);
    for (unsigned int i = 0; i < kTotalBindings; ++i)
    {
        m_edits[i].Subclass(GetDlgItem(m_hWnd, g_EditCtrlIds[i]));
        m_idToEdit[g_EditCtrlIds[i]] = &m_edits[i];
        m_hwndToEdit[GetDlgItem(m_hWnd, g_EditCtrlIds[i])] = &m_edits[i];
        ImmAssociateContext(m_edits[i].GetHandle(), NULL);
    }
    return true;
}

CInputEdit* CInputDialog::FindEditByHwnd(HWND hWnd)
{
    std::map<HWND, CInputEdit*>::iterator it = m_hwndToEdit.find(hWnd);
    if (it != m_hwndToEdit.end()) return it->second;
    return NULL;
}

bool CInputDialog::OnMessage(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* result)
{
    if (msg == WM_COMMAND)
    {
        WORD notify = HIWORD(wParam);
        if (notify == EN_SETFOCUS || notify == EN_KILLFOCUS)
        {
            SendMessageA(GetDlgItem(m_hWnd, LOWORD(wParam)), EM_SETSEL, 0, 0);
            InvalidateRect(GetDlgItem(m_hWnd, LOWORD(wParam)), NULL, TRUE);
            return true;
        }
    }
    return CNativeDialog::OnMessage(hWnd, msg, wParam, lParam, result);
}
