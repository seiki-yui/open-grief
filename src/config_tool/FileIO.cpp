#include "FileIO.h"

#include <cstring>



// 全局配置数据（对应原版 0x00448798）

ConfigData g_Config;



CFileReader::~CFileReader()

{

    if (m_hFile != NULL)

    {

        CloseHandle(m_hFile);

    }

}



bool CFileReader::Open(const char* path)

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



bool CFileReader::Open(const std::string& path)

{

    return Open(path.c_str());

}



void CFileReader::Close()

{

    if (m_hFile != NULL)

    {

        CloseHandle(m_hFile);

        m_hFile = NULL;

    }

}



bool CFileReader::Read(void* buffer, DWORD size)

{

    return ReadFile(m_hFile, buffer, size, &m_dwReadBytes, NULL) != FALSE;

}



DWORD CFileReader::GetReadBytes() const

{

    return m_dwReadBytes;

}



DWORD CFileReader::GetFileSize() const

{

    return ::GetFileSize(m_hFile, NULL);

}



void CFileReader::Seek(LONG distance, DWORD method)

{

    SetFilePointer(m_hFile, distance, NULL, method);

}



CFileWriter::~CFileWriter()

{

    if (m_hFile != NULL)

    {

        CloseHandle(m_hFile);

    }

}



bool CFileWriter::Open(const char* path)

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



bool CFileWriter::Open(const std::string& path)

{

    return Open(path.c_str());

}



void CFileWriter::Close()

{

    if (m_hFile != NULL)

    {

        CloseHandle(m_hFile);

        m_hFile = NULL;

    }

}



bool CFileWriter::Write(const void* buffer, DWORD size)

{

    return WriteFile(m_hFile, buffer, size, &m_dwWrittenBytes, NULL) != FALSE;

}



DWORD CFileWriter::GetWrittenBytes() const

{

    return m_dwWrittenBytes;

}



DWORD CFileWriter::GetFileSize() const

{

    return ::GetFileSize(m_hFile, NULL);

}



void CFileWriter::Seek(LONG distance, DWORD method)

{

    SetFilePointer(m_hFile, distance, NULL, method);

}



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

    if (GetFileAttributesA("config.dat") == INVALID_FILE_ATTRIBUTES)

    {

        return false;

    }

    CFileReader reader;

    if (!reader.Open("config.dat"))

    {

        return false;

    }

    DWORD size = 0;

    if (reader.Read(&size, sizeof(size)) && reader.Read(&g_Config, size))

    {

        reader.Close();

        return true;

    }

    reader.Close();

    return false;

}



bool SaveConfigFile()

{

    CFileWriter writer;

    if (!writer.Open("config.dat"))

    {

        return false;

    }

    DWORD size = sizeof(g_Config);

    if (writer.Write(&size, sizeof(size)) && writer.Write(&g_Config, size))

    {

        writer.Close();

        return true;

    }

    writer.Close();

    return false;

}

