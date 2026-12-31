#pragma once
#include <windows.h>
#include <string>

// 二进制文件读取封装类（对应原版 CFileReader，大小 0x0C 字节，8 槽虚表）
class CFileReader
{
public:
    CFileReader() : m_hFile(NULL) {}
    virtual ~CFileReader()
    {
        if (m_hFile != NULL)
        {
            CloseHandle(m_hFile);
        }
    }

    virtual bool Open(const char* path)
    {
        m_hFile = CreateFileA(path, FILE_READ_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE,
                              NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
        if (m_hFile == INVALID_HANDLE_VALUE)
        {
            m_hFile = NULL;
            return false;
        }
        return true;
    }

    virtual bool Open(const std::string& path)
    {
        return Open(path.c_str());
    }

    virtual void Close()
    {
        if (m_hFile != NULL)
        {
            CloseHandle(m_hFile);
            m_hFile = NULL;
        }
    }

    virtual bool Read(void* buffer, DWORD size)
    {
        return ReadFile(m_hFile, buffer, size, &m_dwReadBytes, NULL) != FALSE;
    }

    virtual DWORD GetReadBytes() const
    {
        return m_dwReadBytes;
    }

    virtual void Seek(LONG distance, DWORD method)
    {
        SetFilePointer(m_hFile, distance, NULL, method);
    }

    virtual DWORD GetFileSize() const
    {
        return ::GetFileSize(m_hFile, NULL);
    }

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
    virtual ~CFileWriter()
    {
        if (m_hFile != NULL)
        {
            CloseHandle(m_hFile);
        }
    }

    virtual bool Open(const char* path)
    {
        m_hFile = CreateFileA(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS,
                              FILE_ATTRIBUTE_NORMAL, NULL);
        if (m_hFile == INVALID_HANDLE_VALUE)
        {
            m_hFile = NULL;
            return false;
        }
        return true;
    }

    virtual bool Open(const std::string& path)
    {
        return Open(path.c_str());
    }

    virtual void Close()
    {
        if (m_hFile != NULL)
        {
            CloseHandle(m_hFile);
            m_hFile = NULL;
        }
    }

    virtual bool Write(const void* buffer, DWORD size)
    {
        return WriteFile(m_hFile, buffer, size, &m_dwWrittenBytes, NULL) != FALSE;
    }

    virtual DWORD GetWrittenBytes() const
    {
        return m_dwWrittenBytes;
    }

    virtual void Seek(LONG distance, DWORD method)
    {
        SetFilePointer(m_hFile, distance, NULL, method);
    }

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
