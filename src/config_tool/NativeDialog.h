#pragma once
#include "NativeWindow.h"

// 原生 Win32 对话框封装基类（对应原版 CNativeDialog）
class CNativeDialog : public CNativeWindow
{
public:
    CNativeDialog();
    virtual ~CNativeDialog() {}
    virtual bool OnMessage(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* result);

    INT_PTR DoModal(HINSTANCE hInstance, LPCTSTR templateName, HWND hParent);
    HWND CreateModeless(HINSTANCE hInstance, LPCTSTR templateName, HWND hParent);

protected:
    static INT_PTR CALLBACK DialogProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);
    static CNativeDialog* s_pendingDialog;  // 对应原版 DAT_004487d8
};
