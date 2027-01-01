#pragma once
#include <windows.h>
#include <string>

// 原版 0x0044722C 仅见空串构造与析构。同版本主程序有多份同形对象，暂归入此共享头文件。
static const std::string s_emptyString("");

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

    virtual bool Open(const std::string& path);

    virtual void Close();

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

inline bool CFileReader::Open(const std::string& path)
{
    return Open(path.c_str());
}

inline void CFileReader::Close()
{
    if (m_hFile != NULL)
    {
        CloseHandle(m_hFile);
        m_hFile = NULL;
    }
}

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

    virtual bool Open(const std::string& path);

    virtual void Close();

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

inline bool CFileWriter::Open(const std::string& path)
{
    return Open(path.c_str());
}

inline void CFileWriter::Close()
{
    if (m_hFile != NULL)
    {
        CloseHandle(m_hFile);
        m_hFile = NULL;
    }
}
