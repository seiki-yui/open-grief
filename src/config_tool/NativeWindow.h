#pragma once
#include <windows.h>
#include <map>
#include <functional>

// 原生 Win32 窗口封装基类（对应原版 CNativeWindow，大小 0x48 字节）
class CNativeWindow
{
public:
    typedef std::tr1::function<bool(WPARAM, LPARAM)> MsgHandler;
    typedef std::tr1::function<bool(NMHDR*)> NotifyHandler;

    CNativeWindow();
    virtual ~CNativeWindow();

    virtual bool OnMessage(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam, LRESULT* result);

    HWND GetHandle() const { return m_hWnd; }
    static std::map<HWND, CNativeWindow*>& GetWindowMap();

    template <class T>
    bool RegisterMessage(UINT msg, bool (T::*fn)(WPARAM, LPARAM), T* obj)
    {
        if (obj != NULL)
        {
            T* p = dynamic_cast<T*>(this);
            if (p != NULL)
            {
                m_msgHandlers[msg] = std::tr1::bind(fn, p, std::tr1::placeholders::_1, std::tr1::placeholders::_2);
                return true;
            }
        }
        return false;
    }

    template <class T>
    bool RegisterCommand(WORD id, bool (T::*fn)(WPARAM, LPARAM), T* obj)
    {
        if (obj != NULL)
        {
            T* p = dynamic_cast<T*>(this);
            if (p != NULL)
            {
                m_cmdHandlers[id] = std::tr1::bind(fn, p, std::tr1::placeholders::_1, std::tr1::placeholders::_2);
                return true;
            }
        }
        return false;
    }

    template <class T>
    bool RegisterNotify(UINT id, UINT code, bool (T::*fn)(NMHDR*), T* obj)
    {
        if (obj != NULL)
        {
            T* p = dynamic_cast<T*>(this);
            if (p != NULL)
            {
                m_notifyMap[id][code] = std::tr1::bind(fn, p, std::tr1::placeholders::_1);
                return true;
            }
        }
        return false;
    }

    void Show(int cmd)
    {
        if (IsWindow(m_hWnd))
        {
            ShowWindow(m_hWnd, cmd);
        }
    }

    bool Subclass(HWND hWnd);
    bool Unsubclass();

protected:
    friend class CNativeDialog;
    static LRESULT CALLBACK WindowProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);

    HWND m_hWnd;                                                 // +0x04
    WNDPROC m_prevWndProc;                                       // +0x08
    UINT m_dlgCode;                                              // +0x0C (默认 0x84)
    LRESULT m_notifyResult;                                      // +0x10
    std::map<UINT, MsgHandler> m_msgHandlers;                    // +0x14
    std::map<UINT, MsgHandler> m_cmdHandlers;                    // +0x24
    std::map<UINT, std::map<UINT, NotifyHandler> > m_notifyMap;  // +0x34
    HBRUSH m_hBrush;                                             // +0x44
};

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
