#include "FilePath.h"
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
