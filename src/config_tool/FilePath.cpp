#include "FilePath.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <boost/filesystem.hpp>
#include <boost/scoped_array.hpp>

CModulePath::CModulePath()
{
    strcpy_s(m_path, sizeof(m_path), "");
}

CModulePath::~CModulePath()
{
}

CModulePath g_modulePath;

// 配置工具仅构造全局对象，下面的路径操作按主程序中保留的实现还原。
void CModulePath::Initialize(HWND window, HINSTANCE instance)
{
    m_hWnd = window;
    m_hInstance = instance;

    char modulePath[MAX_PATH];
    GetModuleFileNameA(NULL, modulePath, MAX_PATH);
    boost::filesystem::path p(modulePath);
    p.normalize();
    p.remove_filename();
    p /= "/";
    strcpy_s(m_path, sizeof(m_path), p.string().c_str());
    m_length = strlen(m_path);
}

void CModulePath::GetRelativePath(const char* fileName, std::string& result) const
{
    if (fileName != NULL && fileName[0] == '.' && (fileName[1] == '/' || fileName[1] == '\\'))
    {
        boost::filesystem::path path(fileName + 2);
        path.normalize();
        result = path.string();
    }
    else
    {
        boost::filesystem::path path(fileName);
        if (path.is_absolute())
        {
            // 原版假定绝对路径位于模块目录下，直接略过目录前缀。
            path = boost::filesystem::path(fileName + m_length);
        }
        path.normalize();
        result = path.string();
    }
}

// 字符缓冲区重载按静态库中 strncpy_s 的依赖推断。
void CModulePath::GetRelativePath(const char* fileName, char* result, size_t size) const
{
    std::string path;
    GetRelativePath(fileName, path);
    strncpy_s(result, size, path.c_str(), _TRUNCATE);
}

// 主程序在进入主循环前将工作目录切到可执行文件所在目录。
void SetModuleDirectory()
{
    char fileName[MAX_PATH];
    GetModuleFileNameA(NULL, fileName, MAX_PATH);
    char* separator = strrchr(fileName, '\\');
    if (separator != NULL)
    {
        separator[1] = '\0';
        SetCurrentDirectoryA(fileName);
    }
}

void GetDirectoryName(const char* fileName, char* directory, size_t size)
{
    char path[MAX_PATH];
    _splitpath_s(fileName, directory, size, path, MAX_PATH, NULL, 0, NULL, 0);
    strcat_s(directory, size, path);
}

// 共享文件写入接口为暂定还原。配置工具保存设置时使用 CFileWriter。
bool SaveBinaryFile(const char* fileName, const void* data, size_t size)
{
    FILE* file;
    if (fopen_s(&file, fileName, "wb") != 0)
    {
        OutputDebugStringA(fileName);
        return false;
    }
    size_t written = fwrite(data, 1, size, file);
    return fclose(file) == 0 && written == size;
}

// 通用文件选择对话框的原始接口尚未确认。路径缓冲区可预置文件名。
bool BrowseFile(HWND parent, const char* filter, char* path, DWORD size, bool save)
{
    OPENFILENAMEA ofn = { 0 };
    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner = parent;
    ofn.lpstrFilter = filter;
    ofn.lpstrFile = path;
    ofn.nMaxFile = size;
    ofn.Flags = OFN_PATHMUSTEXIST | OFN_HIDEREADONLY | OFN_NOCHANGEDIR;
    if (save)
    {
        ofn.Flags |= OFN_OVERWRITEPROMPT;
        return GetSaveFileNameA(&ofn) != FALSE;
    }
    ofn.Flags |= OFN_FILEMUSTEXIST;
    return GetOpenFileNameA(&ofn) != FALSE;
}

bool GetFullPath(const char* fileName, char* path, DWORD size)
{
    DWORD length = GetFullPathNameA(fileName, size, path, NULL);
    return length > 0 && length < size;
}

// 按同版本程序的资源路径处理推断。字符串保留正斜杠，缓冲区接口沿用系统分隔符。
void GetFullPath(std::string& path)
{
    boost::scoped_array<char> buffer(new char[0xFFFF]);
    if (GetFullPath(path.c_str(), buffer.get(), 0xFFFF))
    {
        path.assign(buffer.get());
    }
    std::replace(path.begin(), path.end(), '\\', '/');
}

// 仅收集匹配的文件名，追加到调用者提供的数组。
bool GetFileList(const char* pattern, std::vector<std::string>& files)
{
    WIN32_FIND_DATAA data;
    HANDLE hFind = FindFirstFileA(pattern, &data);
    if (hFind == INVALID_HANDLE_VALUE)
    {
        return false;
    }
    try
    {
        do
        {
            if (!(data.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY))
            {
                files.push_back(data.cFileName);
            }
        } while (FindNextFileA(hFind, &data));
    }
    catch (...)
    {
        FindClose(hFind);
        throw;
    }
    DWORD error = GetLastError();
    FindClose(hFind);
    return error == ERROR_NO_MORE_FILES;
}

// 同版本主程序使用 0xFFFF 字节缓冲区。这里对获取失败的情况返回空串。
std::string GetUserNameString()
{
    DWORD size = 0xFFFF;
    boost::scoped_array<char> name(new char[size]);
    if (!GetUserNameA(name.get(), &size))
    {
        return std::string();
    }
    return std::string(name.get());
}

// 返回先前的处理函数，供调用者恢复。
LPTOP_LEVEL_EXCEPTION_FILTER SetExceptionHandler(LPTOP_LEVEL_EXCEPTION_FILTER handler)
{
    return SetUnhandledExceptionFilter(handler);
}
