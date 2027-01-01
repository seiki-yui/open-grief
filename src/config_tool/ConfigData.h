#pragma once
#include "FileIO.h"
#include <cstring>

// config.dat 载荷结构（精确 0x3C = 60 字节，对应原版全局 0x00448798）
struct ConfigData
{
    int masterVolume;   // +0x00 默认 100
    int bgmVolume;      // +0x04 默认 100
    int seVolume;       // +0x08 默认 100
    int reserved_0c;    // +0x0C 默认 0
    int reserved_10;    // +0x10 默认 0
    int unknown_14;     // +0x14 默认 50 (0x32)
    int fullScreen;     // +0x18 默认 0（config.dat 第 29 字节）
    char fontName[32];  // +0x1C 默认 Shift-JIS "梅明朝"
};

extern ConfigData g_Config;

inline void ResetConfigDefaults()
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

inline bool LoadConfigFile()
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

inline bool SaveConfigFile()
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
