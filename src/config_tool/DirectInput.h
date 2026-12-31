#pragma once
#define DIRECTINPUT_VERSION 0x0800
#include <windows.h>
#include <dinput.h>
#include <string>
#include <vector>

#pragma comment(lib, "dinput8.lib")
#pragma comment(lib, "dxguid.lib")

// 原版 0x00449CA0 起的输入对象。静态存储期保证设备指针和按键状态初始为零。
class CDirectInput
{
public:
    ~CDirectInput();

    bool InitDirectInput(HWND window, HINSTANCE hInst);
    bool InitKeyboard();
    bool InitMouse();
    bool EnumGamepads();
    void ReleaseDirectInput();

    void UpdateKeyboard();
    void UpdateGamepads();
    void UpdateMouse();
    void GetMousePosition(POINT* point);

    const unsigned char* GetKeyStateBuffer();
    bool IsKeyPressed(unsigned char key);
    int GetGamepadCount();
    const DIJOYSTATE* GetGamepadState(int padIndex);
    std::string GetGamepadName(int index);
    bool IsPadInputPressed(int padIndex, int code);

private:
    void ShowError(const char* message);
    static BOOL CALLBACK EnumJoyCallback(const DIDEVICEINSTANCEA* instance, VOID* context);
    static BOOL CALLBACK EnumAxesCallback(const DIDEVICEOBJECTINSTANCEA* object, VOID* context);

    HWND m_hWnd;
    LPDIRECTINPUT8A m_pDI;
    LPDIRECTINPUTDEVICE8A m_pKeyboard;
    LPDIRECTINPUTDEVICE8A m_pMouse;
    std::vector<LPDIRECTINPUTDEVICE8A> m_padDevices;
    std::vector<std::string> m_padNames;
    unsigned char m_keyState[256];  // +0x30
    int m_padCount;                // +0x130
    std::vector<DIJOYSTATE> m_padStates;
    std::vector<unsigned int> m_padButtons;
    DIMOUSESTATE2 m_mouseState;   // +0x154
};

extern CDirectInput g_input;

float GetPadAxis(const DIJOYSTATE* state, int code);
unsigned char CheckPadInput(const DIJOYSTATE* state, int code);
