#include "FileIO.h"
#include <cstring>

// 全局配置数据（对应原版 0x00448798）
ConfigData g_Config;

void ResetConfigDefaults()
{
    memset(&g_Config, 0, sizeof(g_Config));
    // Shift-JIS: "梅明朝"
    strcpy_s(g_Config.fontName, sizeof(g_Config.fontName), "\x94\x7e\x96\xbe\x92\xa9");
    g_Config.unknown_14 = 50;
    g_Config.fullScreen = 0;
    g_Config.reserved_0c = 0;
    g_Config.reserved_10 = 0;
    g_Config.bgmVolume = 100;
    g_Config.masterVolume = 100;
    g_Config.seVolume = 100;
}

bool LoadConfigFile()
{
    ResetConfigDefaults();
    if (GetFileAttributesA("config.dat") != INVALID_FILE_ATTRIBUTES)
    {
        CFileReader reader;
        if (reader.Open("config.dat"))
        {
            DWORD size = 0;
            if (!reader.ReadData(&size, sizeof(size)))
            {
                return false;
            }
            if (!reader.ReadData(&g_Config, size))
            {
                return false;
            }
            return true;
        }
    }
    return false;
}

bool SaveConfigFile()
{
    CFileWriter writer;
    if (writer.Open("config.dat"))
    {
        DWORD size = sizeof(g_Config);
        if (!writer.WriteData(&size, sizeof(size)))
        {
            return false;
        }
        if (!writer.WriteData(&g_Config, size))
        {
            return false;
        }
        return true;
    }
    return false;
}
