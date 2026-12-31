#pragma once

// 共享模块路径缓冲区（对应原版 ConfigTool.exe 0x00449E10 / griefsyndrome.exe 0x006AB5A8）
struct CModulePath
{
    char m_path[260];

    CModulePath();
    ~CModulePath();
};

void InitModulePath();
