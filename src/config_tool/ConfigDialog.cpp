#include <windows.h>
#include <objbase.h>
#include <cstring>
#include <map>
#include <boost/filesystem.hpp>
#include <boost/exception_ptr.hpp>
// 共享头文件的依赖按静态对象间距推断，窗口的成员回调仍使用 std::tr1::bind。
#include <boost/bind.hpp>
#include <commctrl.h>
#include "ConfigData.h"
#include <boost/lexical_cast.hpp>
#include "DirectInput.h"
#include "InputDialog.h"

#pragma comment(lib, "imm32.lib")

// 全局配置数据（对应原版 0x00448798）
ConfigData g_Config;

// 键盘 DIK 键码显示名表（精确提取自原版 0x00445B18，含 111 项，保留原版拼写 "Delele"）
KeyNameEntry g_KeyNameTable[111] = {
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
KeyNameEntry g_PadNameTable[50] = {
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

// 27 个按键编辑框控件 ID 顺序（P1-P3 各 9 键）
int g_EditCtrlIds[27] = {
    1038, 1050, 1051, 1052, 1053, 1054, 1055, 1056, 1057,
    1058, 1060, 1062, 1064, 1066, 1068, 1070, 1072, 1074,
    1059, 1061, 1063, 1065, 1067, 1069, 1071, 1073, 1075
};

// 游戏设置主对话框（ID 101，对应原版 CConfigDialog）
static class CConfigDialog : public CNativeDialog
{
public:
    CConfigDialog()
    {
        m_waitRelease = false;

        RegisterMessage(WM_INITDIALOG, &CConfigDialog::OnInitDialog, this);
        RegisterMessage(WM_CLOSE, &CConfigDialog::OnClose, this);
        RegisterMessage(WM_DESTROY, &CConfigDialog::OnDestroy, this);
        RegisterMessage(WM_TIMER, &CConfigDialog::OnTimer, this);
        RegisterMessage(WM_HSCROLL, &CConfigDialog::OnHScroll, this);
        RegisterCommand(IDABORT, &CConfigDialog::OnDefault, this);
        RegisterCommand(IDOK, &CConfigDialog::OnOK, this);
        RegisterCommand(IDCANCEL, &CConfigDialog::OnCancel, this);
        RegisterNotify(1076, TCN_SELCHANGE, &CConfigDialog::OnTabChange, this);
    }

protected:
    bool OnInitDialog(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        ImmAssociateContext(GetHandle(), NULL);
        m_hTab = GetDlgItem(GetHandle(), 1076);

        TCITEMA item;
        item.mask = TCIF_TEXT;
        // Shift-JIS: "キーボード" / "ゲームパッド"
        item.pszText = const_cast<LPSTR>("\x83\x4c\x81\x5b\x83\x7b\x81\x5b\x83\x68");
        SendMessageA(m_hTab, TCM_INSERTITEMA, 0, reinterpret_cast<LPARAM>(&item));
        item.pszText = const_cast<LPSTR>("\x83\x51\x81\x5b\x83\x80\x83\x70\x83\x62\x83\x68");
        SendMessageA(m_hTab, TCM_INSERTITEMA, 1, reinterpret_cast<LPARAM>(&item));

        RECT rc;
        GetClientRect(m_hTab, &rc);
        SendMessageA(m_hTab, TCM_ADJUSTRECT, FALSE, reinterpret_cast<LPARAM>(&rc));

        m_keyDialog.CreateModeless(
            reinterpret_cast<HINSTANCE>(GetWindowLongA(GetHandle(), GWL_HINSTANCE)),
            MAKEINTRESOURCEA(103), m_hTab);
        m_keyDialog.Show(SW_SHOW);
        MoveWindow(m_keyDialog.GetHandle(), rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top, TRUE);

        m_padDialog.CreateModeless(
            reinterpret_cast<HINSTANCE>(GetWindowLongA(GetHandle(), GWL_HINSTANCE)),
            MAKEINTRESOURCEA(104), m_hTab);
        m_padDialog.Show(SW_HIDE);
        MoveWindow(m_padDialog.GetHandle(), rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top, TRUE);

        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            m_padDialog.GetEdit(i).SetDeviceType(1);
        }

        SendDlgItemMessageA(GetHandle(), 1001, TBM_SETRANGEMAX, FALSE, 100);
        SendDlgItemMessageA(GetHandle(), 1001, TBM_SETRANGEMIN, FALSE, 0);
        ResetKeyDefaults();
        LoadConfigFile();
        SendDlgItemMessageA(GetHandle(), 1001, TBM_SETPOS, TRUE, g_Config.masterVolume);
        PostMessageA(GetHandle(), WM_HSCROLL, 0, 0);
        CheckDlgButton(GetHandle(), 1008, g_Config.fullScreen != 0 ? BST_CHECKED : BST_UNCHECKED);

        CFileReader reader;
        int padSel[3] = { 0, 1, 2 };
        if (reader.Open("keyconfig.dat"))
        {
            for (unsigned int i = 0; i < CInputDialog::kTotalBindings; ++i)
            {
                if (!reader.ReadData(&m_keyDialog.GetEdit(i).GetValueRef(), sizeof(int)))
                {
                    break;
                }
            }
            reader.ReadData(&padSel[0], sizeof(int));
            reader.ReadData(&padSel[1], sizeof(int));
            reader.ReadData(&padSel[2], sizeof(int));
            for (unsigned int i = 0; i < CInputDialog::kTotalBindings; ++i)
            {
                if (!reader.ReadData(&m_padDialog.GetEdit(i).GetValueRef(), sizeof(int)))
                {
                    break;
                }
            }
            reader.Close();
        }

        g_input.InitDirectInput(GetHandle(), reinterpret_cast<HINSTANCE>(GetWindowLongA(GetHandle(), GWL_HINSTANCE)));
        g_input.InitKeyboard();
        g_input.EnumGamepads();

        m_hPadCombo[0] = GetDlgItem(m_padDialog.GetHandle(), 1007);
        m_hPadCombo[1] = GetDlgItem(m_padDialog.GetHandle(), 1008);
        m_hPadCombo[2] = GetDlgItem(m_padDialog.GetHandle(), 1009);
        for (int p = 0; p < 3; ++p)
        {
            for (int j = 0; j < g_input.GetGamepadCount(); ++j)
            {
                SendMessageA(m_hPadCombo[p], CB_INSERTSTRING, j, reinterpret_cast<LPARAM>(g_input.GetGamepadName(j).c_str()));
            }
            SendMessageA(m_hPadCombo[p], CB_SETCURSEL, padSel[p] < 0 ? 0 : padSel[p], 0);
        }

        SetTimer(GetHandle(), 0, 10, NULL);
        return true;
    }

    void ResetKeyDefaults()
    {
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            m_keyDialog.GetEdit(i).SetDeviceType(-1);
            m_keyDialog.GetEdit(i).SetValue(-1);
            m_padDialog.GetEdit(i).SetDeviceType(1);
            m_padDialog.GetEdit(i).SetValue(-1);
        }
        // P1 默认键盘（方向键 + Z/X/C/A/Q）
        m_keyDialog.GetEdit(0).SetValue(200);   // DIK_UP
        m_keyDialog.GetEdit(1).SetValue(208);   // DIK_DOWN
        m_keyDialog.GetEdit(2).SetValue(203);   // DIK_LEFT
        m_keyDialog.GetEdit(3).SetValue(205);   // DIK_RIGHT
        m_keyDialog.GetEdit(4).SetValue(44);    // DIK_Z
        m_keyDialog.GetEdit(5).SetValue(45);    // DIK_X
        m_keyDialog.GetEdit(6).SetValue(46);    // DIK_C
        m_keyDialog.GetEdit(7).SetValue(30);    // DIK_A
        m_keyDialog.GetEdit(8).SetValue(16);    // DIK_Q
        // P1 默认手柄（POV 方向 + Button 0..4）
        m_padDialog.GetEdit(0).SetValue(0x20C);
        m_padDialog.GetEdit(1).SetValue(0x20E);
        m_padDialog.GetEdit(2).SetValue(0x20F);
        m_padDialog.GetEdit(3).SetValue(0x20D);
        m_padDialog.GetEdit(4).SetValue(0x300);
        m_padDialog.GetEdit(5).SetValue(0x301);
        m_padDialog.GetEdit(6).SetValue(0x302);
        m_padDialog.GetEdit(7).SetValue(0x303);
        m_padDialog.GetEdit(8).SetValue(0x304);
    }

    bool OnTabChange(NMHDR* /*pnm*/)
    {
        switch (SendMessageA(m_hTab, TCM_GETCURSEL, 0, 0))
        {
        case 0:
            m_keyDialog.Show(SW_SHOW);
            m_padDialog.Show(SW_HIDE);
            break;
        case 1:
            m_keyDialog.Show(SW_HIDE);
            m_padDialog.Show(SW_SHOW);
            break;
        }
        return true;
    }

    void FocusNextEdit(HWND hCurrent)
    {
        HMENU curId = GetMenu(hCurrent);
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            if (reinterpret_cast<HMENU>(g_EditCtrlIds[i]) == curId)
            {
                HWND hCur = GetDlgItem(GetParent(hCurrent), g_EditCtrlIds[i]);
                HWND hNext = GetDlgItem(GetParent(hCurrent), g_EditCtrlIds[(i + 1) % CInputDialog::kTotalBindings]);
                SetFocus(hNext);
                InvalidateRect(hCur, NULL, FALSE);
                InvalidateRect(hNext, NULL, FALSE);
            }
        }
    }

    // 对应 OnTimer 中唯一按下标访问的三项手柄选择框编号。
    int GetSelectedGamepad(HWND edit)
    {
        static const int padComboIds[3] = { 1007, 1008, 1009 };
        HMENU id = GetMenu(edit);
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            if (reinterpret_cast<HMENU>(g_EditCtrlIds[i]) == id)
            {
                return static_cast<int>(SendMessageA(
                    GetDlgItem(m_padDialog.GetHandle(), padComboIds[i / 9]), CB_GETCURSEL, 0, 0));
            }
        }
        return -1;
    }

    bool OnTimer(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        g_input.UpdateKeyboard();
        g_input.UpdateGamepads();

        if (m_waitRelease)
        {
            for (int i = 0; i < 256; ++i)
            {
                if (g_input.IsKeyPressed(static_cast<unsigned char>(i)))
                {
                    return true;
                }
            }
            for (int p = 0; p < g_input.GetGamepadCount(); ++p)
            {
                if (GetPressedPadInput(p) >= 0)
                {
                    return false;
                }
            }
        }
        m_waitRelease = false;

        CInputDialog::EditMap::iterator keyEdit = m_keyDialog.GetEditMap().find(GetFocus());
        if (keyEdit != m_keyDialog.GetEditMap().end())
        {
            for (int i = 0; i < 256; ++i)
            {
                if (i == 0x94 || i == 0x3A || i == 0x70)
                {
                    continue;
                }
                if (g_input.IsKeyPressed(DIK_ESCAPE))
                {
                    keyEdit->second->SetValue(-1);
                    keyEdit->second->SetDeviceType(-1);
                    FocusNextEdit(keyEdit->second->GetHandle());
                    m_waitRelease = true;
                    return true;
                }
                if (g_input.IsKeyPressed(static_cast<unsigned char>(i)))
                {
                    keyEdit->second->SetValue(i);
                    keyEdit->second->SetDeviceType(-1);
                    FocusNextEdit(keyEdit->second->GetHandle());
                    m_waitRelease = true;
                    return true;
                }
            }
        }

        CInputDialog::EditMap::iterator padEdit = m_padDialog.GetEditMap().find(GetFocus());
        if (padEdit != m_padDialog.GetEditMap().end())
        {
            int padSel = GetSelectedGamepad(padEdit->second->GetHandle());
            if (!g_input.IsKeyPressed(DIK_ESCAPE) && GetAsyncKeyState(VK_ESCAPE) >= 0)
            {
                int btn = GetPressedPadInput(padSel);
                if (btn >= 0)
                {
                    padEdit->second->SetValue(btn);
                    padEdit->second->SetDeviceType(padSel);
                    FocusNextEdit(padEdit->second->GetHandle());
                    m_waitRelease = true;
                    return true;
                }
            }
            else
            {
                padEdit->second->SetValue(-1);
                padEdit->second->SetDeviceType(1);
                FocusNextEdit(padEdit->second->GetHandle());
                m_waitRelease = true;
                return true;
            }
        }
        return true;
    }

    bool OnHScroll(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        int pos = static_cast<int>(SendDlgItemMessageA(GetHandle(), 1001, TBM_GETPOS, 0, 0));
        try
        {
            SetDlgItemTextA(GetHandle(), 1014, boost::lexical_cast<std::string>(pos).c_str());
        }
        catch (...)
        {
        }
        return true;
    }

    bool OnDefault(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        ResetConfigDefaults();
        SendDlgItemMessageA(GetHandle(), 1001, TBM_SETPOS, TRUE, g_Config.masterVolume);
        PostMessageA(GetHandle(), WM_HSCROLL, 0, 0);
        CheckDlgButton(GetHandle(), 1008, g_Config.fullScreen != 0 ? BST_CHECKED : BST_UNCHECKED);
        ResetKeyDefaults();
        InvalidateRect(m_padDialog.GetHandle(), NULL, FALSE);
        InvalidateRect(m_keyDialog.GetHandle(), NULL, FALSE);
        SendMessageA(GetDlgItem(m_padDialog.GetHandle(), 1007), CB_SETCURSEL, 0, 0);
        SendMessageA(GetDlgItem(m_padDialog.GetHandle(), 1008), CB_SETCURSEL, 1, 0);
        SendMessageA(GetDlgItem(m_padDialog.GetHandle(), 1009), CB_SETCURSEL, 2, 0);
        return true;
    }

    bool OnOK(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        CFileWriter writer;
        if (writer.Open("keyconfig.dat"))
        {
            for (unsigned int i = 0; i < CInputDialog::kTotalBindings; ++i)
            {
                if (!writer.WriteData(&m_keyDialog.GetEdit(i).GetValueRef(), sizeof(int)))
                {
                    break;
                }
            }
            int pad0 = static_cast<int>(SendMessageA(GetDlgItem(m_padDialog.GetHandle(), 1007), CB_GETCURSEL, 0, 0));
            writer.WriteData(&pad0, sizeof(pad0));
            int pad1 = static_cast<int>(SendMessageA(GetDlgItem(m_padDialog.GetHandle(), 1008), CB_GETCURSEL, 0, 0));
            writer.WriteData(&pad1, sizeof(pad1));
            int pad2 = static_cast<int>(SendMessageA(GetDlgItem(m_padDialog.GetHandle(), 1009), CB_GETCURSEL, 0, 0));
            writer.WriteData(&pad2, sizeof(pad2));
            for (unsigned int i = 0; i < CInputDialog::kTotalBindings; ++i)
            {
                if (!writer.WriteData(&m_padDialog.GetEdit(i).GetValueRef(), sizeof(int)))
                {
                    break;
                }
            }
            writer.Close();
        }
        else
        {
            // Shift-JIS: "ボタン設定ファイルの書出しに失敗しました。" / "エラー"
            MessageBoxA(GetHandle(),
                "\x83\x7b\x83\x5e\x83\x93\x90\xdd\x92\xe8\x83\x74\x83\x40\x83\x43\x83\x8b\x82\xcc\x8f\x91\x8f\x6f\x82\xb5\x82\xc9\x8e\xb8\x94\x73\x82\xb5\x82\xdc\x82\xb5\x82\xbd\x81\x42",
                "\x83\x47\x83\x89\x81\x5b", MB_ICONERROR);
        }

        g_Config.masterVolume = static_cast<int>(SendDlgItemMessageA(GetHandle(), 1001, TBM_GETPOS, 0, 0));
        g_Config.fullScreen = IsDlgButtonChecked(GetHandle(), 1008) & 1;
        if (!SaveConfigFile())
        {
            // Shift-JIS: "設定ファイルの書出しに失敗しました。" / "エラー"
            MessageBoxA(GetHandle(),
                "\x90\xdd\x92\xe8\x83\x74\x83\x40\x83\x43\x83\x8b\x82\xcc\x8f\x91\x8f\x6f\x82\xb5\x82\xc9\x8e\xb8\x94\x73\x82\xb5\x82\xdc\x82\xb5\x82\xbd\x81\x42",
                "\x83\x47\x83\x89\x81\x5b", MB_ICONERROR);
        }
        else
        {
            EndDialog(GetHandle(), 0);
        }
        return true;
    }

    bool OnCancel(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        PostMessageA(GetHandle(), WM_CLOSE, 0, 0);
        return true;
    }

    bool OnClose(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        // Shift-JIS: "変更を保存せずに終了します。\nよろしいですか？" / "確認"
        if (MessageBoxA(GetHandle(),
                "\x95\xcf\x8d\x58\x82\xf0\x95\xdb\x91\xb6\x82\xb9\x82\xb8\x82\xc9\x8f\x49\x97\xb9\x82\xb5\x82\xdc\x82\xb7\x81\x42\n\x82\xe6\x82\xeb\x82\xb5\x82\xa2\x82\xc5\x82\xb7\x82\xa9\x81\x48",
                "\x8a\x6d\x94\x46",
                MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2) == IDYES)
        {
            EndDialog(GetHandle(), 1);
        }
        return true;
    }

    bool OnDestroy(WPARAM /*wParam*/, LPARAM /*lParam*/)
    {
        KillTimer(GetHandle(), 0);
        g_input.ReleaseDirectInput();
        return true;
    }

    HWND m_hTab;                 // +0x48
    CInputDialog m_keyDialog;    // +0x4C
    CInputDialog m_padDialog;    // +0xA70
    HWND m_hPadCombo[3];         // +0x1494
    bool m_waitRelease;          // +0x14A0
} s_ConfigDlg;

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE /*hPrevInstance*/, LPSTR lpCmdLine, int /*nCmdShow*/)
{
    if (strcmp(lpCmdLine, "/NoMutex") != 0)
    {
        HANDLE hMutex = CreateMutexA(NULL, FALSE, "GriefSyndrome");
        if (GetLastError() == ERROR_ALREADY_EXISTS)
        {
            CloseHandle(hMutex);
            // Shift-JIS: "「ゲーム本体」もしくは「ゲーム設定」が既に起動しています。"
            MessageBoxA(NULL,
                "\x81\x75\x83\x51\x81\x5b\x83\x80\x96\x7b\x91\xcc\x81\x76\x82\xe0\x82\xb5\x82\xad\x82\xcd\x81\x75\x83\x51\x81\x5b\x83\x80\x90\xdd\x92\xe8\x81\x76\x82\xaa\x8a\xf9\x82\xc9\x8b\x4e\x93\xae\x82\xb5\x82\xc4\x82\xa2\x82\xdc\x82\xb7\x81\x42",
                "Error", MB_ICONERROR);
            return -1;
        }
    }

    std::string exePath;
    exePath.resize(MAX_PATH * 2);
    GetModuleFileNameA(NULL, &exePath[0], static_cast<DWORD>(exePath.size()));
    size_t pos = exePath.rfind("\\");
    if (pos == std::string::npos)
    {
        // Shift-JIS: "カレントディレクトリの取得に失敗しました" / "エラー"
        MessageBoxA(NULL,
            "\x83\x4a\x83\x8c\x83\x93\x83\x67\x83\x66\x83\x42\x83\x8c\x83\x4e\x83\x67\x83\x8a\x82\xcc\x8e\xe6\x93\xbe\x82\xc9\x8e\xb8\x94\x73\x82\xb5\x82\xdc\x82\xb5\x82\xbd",
            "\x83\x47\x83\x89\x81\x5b", MB_ICONERROR);
        return -1;
    }

    exePath = exePath.substr(0, pos);
    SetCurrentDirectoryA(exePath.c_str());
    CoInitialize(NULL);

    if (s_ConfigDlg.GetHandle() == NULL)
    {
        s_ConfigDlg.DoModal(hInstance, MAKEINTRESOURCEA(101), NULL);
    }
    return 0;
}
