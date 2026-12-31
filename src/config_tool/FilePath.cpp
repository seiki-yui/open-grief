#include "FilePath.h"
#include <windows.h>
#include <cstring>
#include <string>
#include <boost/filesystem.hpp>

CModulePath::CModulePath()
{
    strcpy_s(m_path, sizeof(m_path), "");
}

CModulePath::~CModulePath()
{
}

// 全局路径对象（触发 TU 5 的 3 个 boost::system 初始化、strcpy_s("", 260) 与空析构 atexit）
static CModulePath g_modulePath;

// 共享路径初始化函数：ConfigTool.exe 中未被调用（/OPT:REF 裁剪），但保留对 path.obj 的符号解析触发
void InitModulePath()
{
    char modulePath[260];
    GetModuleFileNameA(NULL, modulePath, sizeof(modulePath));
    boost::filesystem::path p(modulePath);
    p.remove_filename();
    strcpy_s(g_modulePath.m_path, sizeof(g_modulePath.m_path), p.string().c_str());
}
