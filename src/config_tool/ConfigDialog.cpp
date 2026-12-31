#include <windows.h>
#include <objbase.h>
#include <cstring>
#include <boost/lexical_cast.hpp>
#include <boost/filesystem.hpp>
#include <boost/exception_ptr.hpp>

#include "ConfigDialog.h"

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

// 全局基础目录字符串（对应原版 TU 1 0x0044722C / XCU 0x00437370）
std::string g_baseDirectory("");

static CConfigDialog g_ConfigDialog;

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
    exePath.resize(520, '\0');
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

    if (g_ConfigDialog.GetHandle() == NULL)
    {
        g_ConfigDialog.DoModal(hInstance, MAKEINTRESOURCEA(101), NULL);
    }
    return 0;
}
