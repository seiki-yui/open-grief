#pragma once
#include <windows.h>
#include <commctrl.h>
#include "ConfigData.h"
#include <boost/lexical_cast.hpp>
#include "DirectInput.h"
#include "InputDialog.h"

// 游戏设置主对话框（ID 101，对应原版 CConfigDialog）
class CConfigDialog : public CNativeDialog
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
};
