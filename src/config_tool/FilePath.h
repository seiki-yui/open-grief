#pragma once
#include <windows.h>
#include <string>
#include <vector>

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

// 共享工具接口。配置工具不调用这些操作。
bool BrowseFile(HWND parent, const char* filter, char* path, DWORD size, bool save);
bool GetFullPath(const char* fileName, char* path, DWORD size);
void GetFullPath(std::string& path);
bool GetFileList(const char* pattern, std::vector<std::string>& files);
std::string GetUserNameString();
LPTOP_LEVEL_EXCEPTION_FILTER SetExceptionHandler(LPTOP_LEVEL_EXCEPTION_FILTER handler);
