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

    // 支持直接传入回调，也可由下面的模板绑定成员函数。
    void RegisterCommand(WORD id, MsgHandler fn)
    {
        RegisterCommand(id, 0, fn);
    }

    void RegisterCommand(WORD id, WORD code, MsgHandler fn)
    {
        m_cmdHandlers[MAKEWPARAM(id, code)] = fn;
    }

    void RegisterNotify(WORD id, UINT code, NotifyHandler fn)
    {
        m_notifyMap[id][code] = fn;
    }

    template <class T>
    bool RegisterMessage(UINT msg, bool (T::*fn)(WPARAM, LPARAM), T* obj)
    {
        T* p = obj == NULL ? NULL : dynamic_cast<T*>(this);
        if (p == NULL) return false;
        m_msgHandlers[msg] = std::tr1::bind(fn, p, std::tr1::placeholders::_1, std::tr1::placeholders::_2);
        return true;
    }

    template <class T>
    bool RegisterCommand(WORD id, bool (T::*fn)(WPARAM, LPARAM), T* obj)
    {
        return RegisterCommand(id, 0, fn, obj);
    }

    template <class T>
    bool RegisterCommand(WORD id, WORD code, bool (T::*fn)(WPARAM, LPARAM), T* obj)
    {
        T* p = obj == NULL ? NULL : dynamic_cast<T*>(this);
        if (p == NULL) return false;
        // WM_COMMAND 以完整的 wParam 为键，按钮点击的通知码为零。
        m_cmdHandlers[MAKEWPARAM(id, code)] = std::tr1::bind(fn, p, std::tr1::placeholders::_1, std::tr1::placeholders::_2);
        return true;
    }

    template <class T>
    bool RegisterNotify(WORD id, UINT code, bool (T::*fn)(NMHDR*), T* obj)
    {
        T* p = obj == NULL ? NULL : dynamic_cast<T*>(this);
        if (p == NULL) return false;
        m_notifyMap[id][code] = std::tr1::bind(fn, p, std::tr1::placeholders::_1);
        return true;
    }

    // 共享窗口接口。配置工具通过对话框资源创建窗口。
    static bool RegisterWindow(HINSTANCE instance, LPCSTR className, LPCSTR icon);
    bool Create(HINSTANCE instance, LPCSTR className, LPCSTR title, DWORD style,
                int width, int height, int cmdShow);
    void Center();
    void SetTitle(LPCSTR title);
    SIZE GetTextSize(LPCSTR text);

    // 新建窗口只登记一次。已有映射时保留原对象，子类化另行处理。
    static void AddWindow(HWND hWnd, CNativeWindow* window)
    {
        GetWindowMap().insert(std::pair<HWND, CNativeWindow*>(hWnd, window));
    }

    static void RemoveWindow(HWND hWnd)
    {
        GetWindowMap().erase(hWnd);
    }

    void Show(int cmd);
    bool Subclass(HWND hWnd);
    bool Unsubclass();

protected:
    friend class CNativeDialog;
    static LRESULT CALLBACK SubclassProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);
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
