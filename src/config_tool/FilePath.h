#pragma once
#include <windows.h>
#include <string>

// 共享路径对象。配置工具与主程序分别在 0x00449E10、0x006AB5A8 初始化路径缓冲区。
struct CModulePath
{
    char m_path[MAX_PATH];
    size_t m_length;       // +0x104
    HWND m_hWnd;           // +0x108
    HINSTANCE m_hInstance; // +0x10C

    CModulePath();
    ~CModulePath();

    void Initialize(HWND window, HINSTANCE instance);
    void GetRelativePath(const char* fileName, std::string& result) const;
    void GetRelativePath(const char* fileName, char* result, size_t size) const;
};

extern CModulePath g_modulePath;

void SetModuleDirectory();
void GetDirectoryName(const char* fileName, char* directory, size_t size);
bool SaveBinaryFile(const char* fileName, const void* data, size_t size);
