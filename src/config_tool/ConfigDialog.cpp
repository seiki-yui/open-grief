#include "ConfigDialog.h"
#include "FileIO.h"
#include "DirectInput.h"
#include <commctrl.h>
#include <objbase.h>
#include <imm.h>
#include <boost/lexical_cast.hpp>
#include <boost/filesystem.hpp>
#include <boost/exception_ptr.hpp>

static const int g_PadComboIds[3] = { 1007, 1008, 1009 };
static CConfigDialog g_ConfigDialog;

CConfigDialog::CConfigDialog()
    : m_hTab(NULL)
    , m_waitRelease(false)
{
    m_hPadCombo[0] = NULL;
    m_hPadCombo[1] = NULL;
    m_hPadCombo[2] = NULL;

    RegisterMessage(WM_INITDIALOG, std::tr1::bind(&CConfigDialog::OnInitDialog, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterMessage(WM_CLOSE, std::tr1::bind(&CConfigDialog::OnClose, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterMessage(WM_DESTROY, std::tr1::bind(&CConfigDialog::OnDestroy, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterMessage(WM_TIMER, std::tr1::bind(&CConfigDialog::OnTimer, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterMessage(WM_HSCROLL, std::tr1::bind(&CConfigDialog::OnHScroll, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterCommand(IDABORT, std::tr1::bind(&CConfigDialog::OnDefault, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterCommand(IDOK, std::tr1::bind(&CConfigDialog::OnOK, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterCommand(IDCANCEL, std::tr1::bind(&CConfigDialog::OnCancel, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterNotify(1076, TCN_SELCHANGE, std::tr1::bind(&CConfigDialog::OnTabChange, this,
                   std::tr1::placeholders::_1));
}

CConfigDialog::~CConfigDialog()
{
}

void CConfigDialog::ResetKeyDefaults()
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

void CConfigDialog::FocusNextEdit(HWND hCurrent)
{
    int curId = reinterpret_cast<int>(GetMenu(hCurrent));
    for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
    {
        if (g_EditCtrlIds[i] == curId)
        {
            HWND hCur = GetDlgItem(GetParent(hCurrent), curId);
            int nextId = g_EditCtrlIds[(i + 1) % CInputDialog::kTotalBindings];
            HWND hNext = GetDlgItem(GetParent(hCurrent), nextId);
            SetFocus(hNext);
            InvalidateRect(hCur, NULL, FALSE);
            InvalidateRect(hNext, NULL, FALSE);
        }
    }
}

bool CConfigDialog::OnInitDialog(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    ImmAssociateContext(m_hWnd, NULL);
    m_hTab = GetDlgItem(m_hWnd, 1076);

    TCITEMA item;
    memset(&item, 0, sizeof(item));
    item.mask = TCIF_TEXT;
    // Shift-JIS: "キーボード" / "ゲームパッド"
    item.pszText = const_cast<LPSTR>("\x83\x4c\x81\x5b\x83\x7b\x81\x5b\x83\x68");
    SendMessageA(m_hTab, TCM_INSERTITEMA, 0, reinterpret_cast<LPARAM>(&item));
    item.pszText = const_cast<LPSTR>("\x83\x51\x81\x5b\x83\x80\x83\x70\x83\x62\x83\x68");
    SendMessageA(m_hTab, TCM_INSERTITEMA, 1, reinterpret_cast<LPARAM>(&item));

    RECT rc;
    GetClientRect(m_hTab, &rc);
    SendMessageA(m_hTab, TCM_ADJUSTRECT, FALSE, reinterpret_cast<LPARAM>(&rc));

    HINSTANCE hInst = reinterpret_cast<HINSTANCE>(GetWindowLongA(m_hWnd, GWL_HINSTANCE));
    HWND hKey = m_keyDialog.CreateModeless(hInst, MAKEINTRESOURCEA(103), m_hTab);
    if (IsWindow(hKey))
    {
        ShowWindow(hKey, SW_SHOW);
    }
    MoveWindow(hKey, rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top, TRUE);

    HWND hPad = m_padDialog.CreateModeless(hInst, MAKEINTRESOURCEA(104), m_hTab);
    if (IsWindow(hPad))
    {
        ShowWindow(hPad, SW_HIDE);
    }
    MoveWindow(hPad, rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top, TRUE);

    for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
    {
        m_padDialog.GetEdit(i).SetDeviceType(1);
    }

    SendDlgItemMessageA(m_hWnd, 1001, TBM_SETRANGEMAX, FALSE, 100);
    SendDlgItemMessageA(m_hWnd, 1001, TBM_SETRANGEMIN, FALSE, 0);
    ResetKeyDefaults();
    LoadConfigFile();
    SendDlgItemMessageA(m_hWnd, 1001, TBM_SETPOS, TRUE, g_Config.masterVolume);
    PostMessageA(m_hWnd, WM_HSCROLL, 0, 0);
    CheckDlgButton(m_hWnd, 1008, g_Config.fullScreen != 0 ? BST_CHECKED : BST_UNCHECKED);

    int padSel[3] = { 0, 1, 2 };
    CFileReader reader;
    if (reader.Open("keyconfig.dat"))
    {
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            int val = -1;
            if (!reader.Read(&val, sizeof(val)))
            {
                break;
            }
            m_keyDialog.GetEdit(i).SetValue(val);
        }
        reader.Read(&padSel[0], sizeof(int));
        reader.Read(&padSel[1], sizeof(int));
        reader.Read(&padSel[2], sizeof(int));
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            int val = -1;
            if (!reader.Read(&val, sizeof(val)))
            {
                break;
            }
            m_padDialog.GetEdit(i).SetValue(val);
        }
        reader.Close();
    }

    InitDirectInput(m_hWnd, hInst);
    InitKeyboard();
    EnumGamepads();

    for (int p = 0; p < 3; ++p)
    {
        m_hPadCombo[p] = GetDlgItem(m_padDialog.GetHandle(), g_PadComboIds[p]);
        for (int j = 0; j < GetGamepadCount(); ++j)
        {
            std::string name = GetGamepadName(j);
            SendMessageA(m_hPadCombo[p], CB_INSERTSTRING, j, reinterpret_cast<LPARAM>(name.c_str()));
        }
        SendMessageA(m_hPadCombo[p], CB_SETCURSEL, padSel[p] < 0 ? 0 : padSel[p], 0);
    }

    SetTimer(m_hWnd, 0, 10, NULL);
    return true;
}

bool CConfigDialog::OnClose(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    // Shift-JIS: "変更を保存せずに終了します。\nよろしいですか？" / "確認"
    if (MessageBoxA(m_hWnd,
            "\x95\xcf\x8d\x58\x82\xf0\x95\xdb\x91\xb6\x82\xb9\x82\xb8\x82\xc9\x8f\x49\x97\xb9\x82\xb5\x82\xdc\x82\xb7\x81\x42\n\x82\xe6\x82\xeb\x82\xb5\x82\xa2\x82\xc5\x82\xb7\x82\xa9\x81\x48",
            "\x8a\x6d\x94\x46",
            MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2) == IDYES)
    {
        EndDialog(m_hWnd, 1);
    }
    return true;
}

bool CConfigDialog::OnDestroy(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    KillTimer(m_hWnd, 0);
    ReleaseDirectInput();
    return true;
}

bool CConfigDialog::OnTimer(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    UpdateKeyboard();
    UpdateGamepads();

    const unsigned char* keys = GetKeyStateBuffer();
    if (m_waitRelease)
    {
        for (int i = 0; i < 256; ++i)
        {
            if ((keys[i] & 0x80) != 0)
            {
                return true;
            }
        }
        for (int p = 0; p < GetGamepadCount(); ++p)
        {
            if (GetPressedPadInput(p) >= 0)
            {
                return true;
            }
        }
    }
    m_waitRelease = false;

    HWND hFocus = GetFocus();
    CInputEdit* pKeyEdit = m_keyDialog.FindEditByHwnd(hFocus);
    if (pKeyEdit != NULL)
    {
        for (int i = 0; i < 256; ++i)
        {
            if (i == 0x94 || i == 0x3A || i == 0x70)
            {
                continue;
            }
            if ((keys[DIK_ESCAPE] & 0x80) != 0)
            {
                pKeyEdit->SetValue(-1);
                pKeyEdit->SetDeviceType(-1);
                FocusNextEdit(pKeyEdit->GetHandle());
                m_waitRelease = true;
                return true;
            }
            if ((keys[i] & 0x80) != 0)
            {
                pKeyEdit->SetValue(i);
                pKeyEdit->SetDeviceType(-1);
                FocusNextEdit(pKeyEdit->GetHandle());
                m_waitRelease = true;
                return true;
            }
        }
    }

    CInputEdit* pPadEdit = m_padDialog.FindEditByHwnd(hFocus);
    if (pPadEdit != NULL)
    {
        int curId = reinterpret_cast<int>(GetMenu(pPadEdit->GetHandle()));
        int padSel = -1;
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            if (g_EditCtrlIds[i] == curId)
            {
                HWND hCombo = GetDlgItem(m_padDialog.GetHandle(), g_PadComboIds[i / 9]);
                padSel = static_cast<int>(SendMessageA(hCombo, CB_GETCURSEL, 0, 0));
                break;
            }
        }
        if ((keys[DIK_ESCAPE] & 0x80) != 0 || GetAsyncKeyState(VK_ESCAPE) < 0)
        {
            pPadEdit->SetValue(-1);
            pPadEdit->SetDeviceType(1);
            FocusNextEdit(pPadEdit->GetHandle());
            m_waitRelease = true;
        }
        else
        {
            int btn = GetPressedPadInput(padSel);
            if (btn >= 0)
            {
                pPadEdit->SetValue(btn);
                pPadEdit->SetDeviceType(padSel);
                FocusNextEdit(pPadEdit->GetHandle());
                m_waitRelease = true;
            }
        }
    }
    return true;
}

bool CConfigDialog::OnHScroll(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    int pos = static_cast<int>(SendDlgItemMessageA(m_hWnd, 1001, TBM_GETPOS, 0, 0));
    std::string text = boost::lexical_cast<std::string>(pos);
    SetDlgItemTextA(m_hWnd, 1014, text.c_str());
    return true;
}

bool CConfigDialog::OnDefault(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    ResetConfigDefaults();
    SendDlgItemMessageA(m_hWnd, 1001, TBM_SETPOS, TRUE, g_Config.masterVolume);
    PostMessageA(m_hWnd, WM_HSCROLL, 0, 0);
    CheckDlgButton(m_hWnd, 1008, g_Config.fullScreen != 0 ? BST_CHECKED : BST_UNCHECKED);
    ResetKeyDefaults();
    InvalidateRect(m_padDialog.GetHandle(), NULL, FALSE);
    InvalidateRect(m_keyDialog.GetHandle(), NULL, FALSE);
    SendMessageA(GetDlgItem(m_padDialog.GetHandle(), g_PadComboIds[0]), CB_SETCURSEL, 0, 0);
    SendMessageA(GetDlgItem(m_padDialog.GetHandle(), g_PadComboIds[1]), CB_SETCURSEL, 1, 0);
    SendMessageA(GetDlgItem(m_padDialog.GetHandle(), g_PadComboIds[2]), CB_SETCURSEL, 2, 0);
    return true;
}

bool CConfigDialog::OnOK(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    CFileWriter writer;
    if (!writer.Open("keyconfig.dat"))
    {
        // Shift-JIS: "ボタン設定ファイルの書出しに失敗しました。" / "エラー"
        MessageBoxA(m_hWnd,
            "\x83\x7b\x83\x5e\x83\x93\x90\xdd\x92\xe8\x83\x74\x83\x40\x83\x43\x83\x8b\x82\xcc\x8f\x91\x8f\x6f\x82\xb5\x82\xc9\x8e\xb8\x94\x73\x82\xb5\x82\xdc\x82\xb5\x82\xbd\x81\x42",
            "\x83\x47\x83\x89\x81\x5b", MB_ICONERROR);
    }
    else
    {
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            int val = m_keyDialog.GetEdit(i).GetValue();
            if (!writer.Write(&val, sizeof(val)))
            {
                break;
            }
        }
        for (int p = 0; p < 3; ++p)
        {
            LRESULT sel = SendMessageA(GetDlgItem(m_padDialog.GetHandle(), g_PadComboIds[p]), CB_GETCURSEL, 0, 0);
            int idx = static_cast<int>(sel);
            writer.Write(&idx, sizeof(idx));
        }
        for (int i = 0; i < CInputDialog::kTotalBindings; ++i)
        {
            int val = m_padDialog.GetEdit(i).GetValue();
            if (!writer.Write(&val, sizeof(val)))
            {
                break;
            }
        }
        writer.Close();
    }

    g_Config.masterVolume = static_cast<int>(SendDlgItemMessageA(m_hWnd, 1001, TBM_GETPOS, 0, 0));
    g_Config.fullScreen = (IsDlgButtonChecked(m_hWnd, 1008) != 0) ? 1 : 0;
    if (!SaveConfigFile())
    {
        // Shift-JIS: "設定ファイルの書出しに失敗しました。" / "エラー"
        MessageBoxA(m_hWnd,
            "\x90\xdd\x92\xe8\x83\x74\x83\x40\x83\x43\x83\x8b\x82\xcc\x8f\x91\x8f\x6f\x82\xb5\x82\xc9\x8e\xb8\x94\x73\x82\xb5\x82\xdc\x82\xb5\x82\xbd\x81\x42",
            "\x83\x47\x83\x89\x81\x5b", MB_ICONERROR);
    }
    else
    {
        EndDialog(m_hWnd, 0);
    }
    return true;
}

bool CConfigDialog::OnCancel(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    PostMessageA(m_hWnd, WM_CLOSE, 0, 0);
    return true;
}

bool CConfigDialog::OnTabChange(NMHDR* /*pnm*/)
{
    switch (SendMessageA(m_hTab, TCM_GETCURSEL, 0, 0))
    {
    case 0:
        if (IsWindow(m_keyDialog.GetHandle())) ShowWindow(m_keyDialog.GetHandle(), SW_SHOW);
        if (IsWindow(m_padDialog.GetHandle())) ShowWindow(m_padDialog.GetHandle(), SW_HIDE);
        break;
    case 1:
        if (IsWindow(m_keyDialog.GetHandle())) ShowWindow(m_keyDialog.GetHandle(), SW_HIDE);
        if (IsWindow(m_padDialog.GetHandle())) ShowWindow(m_padDialog.GetHandle(), SW_SHOW);
        break;
    }
    return true;
}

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
            return 0;
        }
    }

    std::string exePath;
    exePath.resize(520, '\0');
    GetModuleFileNameA(NULL, &exePath[0], static_cast<DWORD>(exePath.size()));
    size_t pos = exePath.rfind('\\');
    if (pos == std::string::npos)
    {
        // Shift-JIS: "カレントディレクトリの取得に失敗しました" / "エラー"
        MessageBoxA(NULL,
            "\x83\x4a\x83\x8c\x83\x93\x83\x67\x83\x66\x83\x42\x83\x8c\x83\x4e\x83\x67\x83\x8a\x82\xcc\x8e\xe6\x93\xbe\x82\xc9\x8e\xb8\x94\x73\x82\xb5\x82\xdc\x82\xb5\x82\xbd",
            "\x83\x47\x83\x89\x81\x5b", MB_ICONERROR);
        return 0;
    }

    exePath = exePath.substr(0, pos);
    SetCurrentDirectoryA(exePath.c_str());
    CoInitialize(NULL);

    if (g_ConfigDialog.GetHandle() == NULL)
    {
        g_ConfigDialog.DoModal(hInstance, MAKEINTRESOURCEA(101), NULL);
    }
    return 0;
}
