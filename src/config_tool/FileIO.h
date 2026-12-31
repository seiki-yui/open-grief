#pragma once
#include <windows.h>
#include <string>

// 二进制文件读取封装类（对应原版 CFileReader，大小 0x0C 字节，8 槽虚表）
class CFileReader
{
public:
    CFileReader() : m_hFile(NULL) {}
    virtual ~CFileReader();

    virtual bool Open(const char* path);
    virtual bool Open(const std::string& path);
    virtual void Close();
    virtual bool Read(void* buffer, DWORD size);
    virtual DWORD GetReadBytes() const;
    virtual void Seek(LONG distance, DWORD method);
    virtual DWORD GetFileSize() const;

    template <class T>
    bool ReadData(T* out, DWORD size = sizeof(T)) { return this->Read(out, size); }

protected:
    HANDLE m_hFile;       // +0x04
    DWORD m_dwReadBytes;  // +0x08
};

// 二进制文件写入封装类（对应原版 CFileWriter，大小 0x0C 字节，7 槽虚表）
class CFileWriter
{
public:
    CFileWriter() : m_hFile(NULL) {}
    virtual ~CFileWriter();

    virtual bool Open(const char* path);
    virtual bool Open(const std::string& path);
    virtual void Close();
    virtual bool Write(const void* buffer, DWORD size);
    virtual DWORD GetWrittenBytes() const;
    virtual void Seek(LONG distance, DWORD method);

    template <class T>
    bool WriteData(const T* in, DWORD size = sizeof(T)) { return this->Write(in, size); }

protected:
    HANDLE m_hFile;          // +0x04
    DWORD m_dwWrittenBytes;  // +0x08
};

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

void ResetConfigDefaults();
bool LoadConfigFile();
bool SaveConfigFile();
