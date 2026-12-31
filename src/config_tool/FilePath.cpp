#include "FilePath.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <boost/filesystem.hpp>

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
        return false;
    }
    size_t written = fwrite(data, 1, size, file);
    return fclose(file) == 0 && written == size;
}
