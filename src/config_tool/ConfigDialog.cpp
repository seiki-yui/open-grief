#include "ConfigDialog.h"
#include "FileIO.h"
#include <commctrl.h>
#include <objbase.h>
#include <boost/filesystem.hpp>
#include <boost/exception/detail/exception_ptr.hpp>

CConfigDialog::CConfigDialog()
{
    RegisterMessage(WM_INITDIALOG, std::tr1::bind(&CConfigDialog::OnInitDialog, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterCommand(IDOK, std::tr1::bind(&CConfigDialog::OnOK, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterCommand(IDCANCEL, std::tr1::bind(&CConfigDialog::OnCancel, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterCommand(IDABORT, std::tr1::bind(&CConfigDialog::OnDefault, this,
                    std::tr1::placeholders::_1, std::tr1::placeholders::_2));
    RegisterNotify(1076, TCN_SELCHANGE, std::tr1::bind(&CConfigDialog::OnTabChange, this,
                   std::tr1::placeholders::_1));
}

CConfigDialog::~CConfigDialog()
{
}

bool CConfigDialog::OnInitDialog(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    LoadConfigFile();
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
            LRESULT sel = SendMessageA(GetDlgItem(m_padDialog.GetHandle(), 1007 + p), CB_GETCURSEL, 0, 0);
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
    EndDialog(m_hWnd, IDCANCEL);
    return true;
}

bool CConfigDialog::OnDefault(WPARAM /*wParam*/, LPARAM /*lParam*/)
{
    ResetConfigDefaults();
    SendDlgItemMessageA(m_hWnd, 1001, TBM_SETPOS, TRUE, g_Config.masterVolume);
    PostMessageA(m_hWnd, WM_HSCROLL, 0, 0);
    CheckDlgButton(m_hWnd, 1008, g_Config.fullScreen != 0 ? BST_CHECKED : BST_UNCHECKED);
    return true;
}

bool CConfigDialog::OnTabChange(NMHDR* /*pnm*/)
{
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

    std::string exePath(520, '\0');
    DWORD len = GetModuleFileNameA(NULL, &exePath[0], static_cast<DWORD>(exePath.size()));
    size_t pos = exePath.find_last_of("\\/");
    if (pos == std::string::npos || len == 0)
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

    static CConfigDialog s_dialog;
    if (s_dialog.GetHandle() == NULL)
    {
        s_dialog.DoModal(hInstance, MAKEINTRESOURCEA(101), NULL);
    }
    return 0;
}
