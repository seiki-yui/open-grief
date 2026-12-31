#include "DirectInput.h"
#include <vector>
#include <cstring>

namespace
{
    HWND g_hWnd = NULL;
    LPDIRECTINPUT8A g_pDI = NULL;
    LPDIRECTINPUTDEVICE8A g_pKeyboard = NULL;
    LPDIRECTINPUTDEVICE8A g_pMouse = NULL;
    std::vector<LPDIRECTINPUTDEVICE8A> g_padDevices;
    std::vector<std::string> g_padNames;
    unsigned char g_keyState[256];
    int g_padCount = 0;
    std::vector<DIJOYSTATE> g_padStates;
    std::vector<int> g_padButtons;

    BOOL CALLBACK EnumAxesCallback(const DIDEVICEOBJECTINSTANCEA* pdidoi, VOID* /*pContext*/)
    {
        DIPROPRANGE diprg;
        diprg.diph.dwSize = sizeof(DIPROPRANGE);
        diprg.diph.dwHeaderSize = sizeof(DIPROPHEADER);
        diprg.diph.dwHow = DIPH_BYID;
        diprg.diph.dwObj = pdidoi->dwType;
        diprg.lMin = -1000;
        diprg.lMax = 1000;
        if (FAILED(g_padDevices.back()->SetProperty(DIPROP_RANGE, &diprg.diph)))
        {
            return DIENUM_STOP;
        }
        return DIENUM_CONTINUE;
    }

    BOOL CALLBACK EnumJoyCallback(const DIDEVICEINSTANCEA* pdidInstance, VOID* /*pContext*/)
    {
        if (g_pDI != NULL)
        {
            g_padDevices.push_back(NULL);
            HRESULT hr = g_pDI->CreateDevice(pdidInstance->guidInstance, &g_padDevices.back(), NULL);
            if (FAILED(hr))
            {
                g_padDevices.pop_back();
            }
            else
            {
                g_padDevices.back()->SetDataFormat(&c_dfDIJoystick);
                g_padDevices.back()->SetCooperativeLevel(g_hWnd, DISCL_EXCLUSIVE | DISCL_FOREGROUND);

                DIDEVCAPS caps;
                caps.dwSize = sizeof(DIDEVCAPS);
                g_padDevices.back()->GetCapabilities(&caps);
                g_padButtons.push_back(caps.dwButtons);
                g_padDevices.back()->EnumObjects(EnumAxesCallback, NULL, DIDFT_AXIS);

                DIDEVICEINSTANCEA info;
                info.dwSize = sizeof(DIDEVICEINSTANCEA);
                g_padDevices.back()->GetDeviceInfo(&info);
                std::string name(info.tszProductName);
                g_padNames.push_back(name);
            }
        }
        return DIENUM_CONTINUE;
    }

    // 对应原版 0x00438284 / 0x00437850 的 atexit 自动释放守卫
    struct CDirectInputCleanup
    {
        ~CDirectInputCleanup() { ReleaseDirectInput(); }
    };
    CDirectInputCleanup g_diCleanup;
}

bool __stdcall InitDirectInput(HWND hWnd, HINSTANCE hInst)
{
    if (g_pDI == NULL)
    {
        g_hWnd = hWnd;
        HRESULT hr = CoCreateInstance(CLSID_DirectInput8, NULL, CLSCTX_ALL,
                                      IID_IDirectInput8A, reinterpret_cast<void**>(&g_pDI));
        if (FAILED(hr))
        {
            // Shift-JIS: "DirectInputオブジェクトの作成に失敗#0"
            MessageBoxA(g_hWnd,
                        "DirectInput\x83\x49\x83\x75\x83\x57\x83\x46\x83\x4e\x83\x67\x82\xcc\x8d\xec\x90\xac\x82\xc9\x8e\xb8\x94\x73#0",
                        "DInput-Error", MB_OK);
            return false;
        }
        hr = g_pDI->Initialize(hInst, DIRECTINPUT_VERSION);
        if (FAILED(hr))
        {
            // Shift-JIS: "DirectInputオブジェクトの作成に失敗#1"
            MessageBoxA(g_hWnd,
                        "DirectInput\x83\x49\x83\x75\x83\x57\x83\x46\x83\x4e\x83\x67\x82\xcc\x8d\xec\x90\xac\x82\xc9\x8e\xb8\x94\x73#1",
                        "DInput-Error", MB_OK);
            return false;
        }
    }
    return true;
}

bool InitKeyboard()
{
    if (g_pKeyboard == NULL)
    {
        HRESULT hr = g_pDI->CreateDevice(GUID_SysKeyboard, &g_pKeyboard, NULL);
        if (FAILED(hr))
        {
            // Shift-JIS: "キーボードの初期化に失敗"
            MessageBoxA(g_hWnd,
                        "\x83\x4c\x81\x5b\x83\x7b\x81\x5b\x83\x68\x82\xcc\x8f\x89\x8a\xfa\x89\xbb\x82\xc9\x8e\xb8\x94\x73",
                        "DInput-Error", MB_OK);
            return false;
        }
        hr = g_pKeyboard->SetDataFormat(&c_dfDIKeyboard);
        if (FAILED(hr))
        {
            // Shift-JIS: "データフォーマットの設定に失敗"
            MessageBoxA(g_hWnd,
                        "\x83\x66\x81\x5b\x83\x5e\x83\x74\x83\x48\x81\x5b\x83\x7d\x83\x62\x83\x67\x82\xcc\x90\xdd\x92\xe8\x82\xc9\x8e\xb8\x94\x73",
                        "DInput-Error", MB_OK);
            return false;
        }
        // 0x16 = DISCL_NOWINKEY | DISCL_NONEXCLUSIVE | DISCL_FOREGROUND
        hr = g_pKeyboard->SetCooperativeLevel(g_hWnd, DISCL_NOWINKEY | DISCL_NONEXCLUSIVE | DISCL_FOREGROUND);
        if (FAILED(hr))
        {
            // Shift-JIS: "協調レベルの設定に失敗"
            MessageBoxA(g_hWnd,
                        "\x8b\xa6\x92\xb2\x83\x8c\x83\x78\x83\x8b\x82\xcc\x90\xdd\x92\xe8\x82\xc9\x8e\xb8\x94\x73",
                        "DInput-Error", MB_OK);
            return false;
        }
        g_pKeyboard->Acquire();
    }
    return true;
}

void EnumGamepads()
{
    if (g_pDI == NULL)
    {
        return;
    }
    HRESULT hr = g_pDI->EnumDevices(DI8DEVCLASS_GAMECTRL, EnumJoyCallback, NULL, DIEDFL_ATTACHEDONLY);
    if (FAILED(hr))
    {
        // Shift-JIS: "デバイスの列挙に失敗"
        MessageBoxA(g_hWnd,
                    "\x83\x66\x83\x6f\x83\x43\x83\x58\x82\xcc\x97\xf1\x8b\x93\x82\xc9\x8e\xb8\x94\x73",
                    "DInput-Error", MB_OK);
        return;
    }
    g_padCount = static_cast<int>(g_padDevices.size() & 0xFF);
    DIJOYSTATE empty;
    memset(&empty, 0, sizeof(empty));
    g_padStates.clear();
    g_padStates.resize(g_padCount, empty);
}

void ReleaseDirectInput()
{
    if (g_pMouse != NULL)
    {
        g_pMouse->Unacquire();
        g_pMouse->Release();
        g_pMouse = NULL;
    }
    if (g_pKeyboard != NULL)
    {
        g_pKeyboard->Unacquire();
        g_pKeyboard->Release();
        g_pKeyboard = NULL;
    }
    for (size_t i = 0; i < g_padDevices.size(); ++i)
    {
        if (g_padDevices[i] != NULL)
        {
            g_padDevices[i]->Unacquire();
            g_padDevices[i]->Release();
            g_padDevices[i] = NULL;
        }
    }
    g_padDevices.clear();
    g_padStates.clear();
    g_padButtons.clear();
    if (g_pDI != NULL)
    {
        g_pDI->Release();
        g_pDI = NULL;
    }
}

void UpdateKeyboard()
{
    if (g_pKeyboard != NULL)
    {
        HRESULT hr = g_pKeyboard->GetDeviceState(sizeof(g_keyState), g_keyState);
        if (FAILED(hr))
        {
            g_pKeyboard->Acquire();
            memset(g_keyState, 0, sizeof(g_keyState));
        }
    }
}

void UpdateGamepads()
{
    if (g_pDI == NULL)
    {
        return;
    }
    for (int i = 0; i < g_padCount; ++i)
    {
        if (g_padDevices[i] != NULL)
        {
            if (FAILED(g_padDevices[i]->Poll()))
            {
                g_padDevices[i]->Acquire();
            }
            g_padDevices[i]->GetDeviceState(sizeof(DIJOYSTATE), &g_padStates[i]);
        }
    }
}

const unsigned char* GetKeyStateBuffer()
{
    return g_keyState;
}

bool IsKeyPressed(unsigned char key)
{
    return (g_keyState[key] & 0x80) != 0;
}

int GetGamepadCount()
{
    return g_padCount;
}

const DIJOYSTATE* GetGamepadState(int padIndex)
{
    if (padIndex < 0 || padIndex >= g_padCount)
    {
        return NULL;
    }
    return &g_padStates[padIndex];
}

std::string GetGamepadName(int index)
{
    if (index < 0 || index >= g_padCount)
    {
        return "";
    }
    return g_padNames[index];
}

unsigned char CheckPadInput(const DIJOYSTATE* st, int code)
{
    if (code >= 0x300 && code < 0x320)
    {
        return st->rgbButtons[code - 0x300];
    }
    if (code < 0x20)
    {
        return st->rgbButtons[code];
    }
    switch (code)
    {
    case 0x200:
        if (static_cast<float>(st->lX) > 500.0f) return 1;
        return 0;
    case 0x201:
        if (static_cast<float>(st->lY) > 500.0f) return 1;
        return 0;
    case 0x202:
        if (static_cast<float>(st->lZ) > 500.0f) return 1;
        return 0;
    case 0x203:
        if (static_cast<float>(st->lX) < -500.0f) return 1;
        return 0;
    case 0x204:
        if (static_cast<float>(st->lY) < -500.0f) return 1;
        return 0;
    case 0x205:
        if (static_cast<float>(st->lZ) < -500.0f) return 1;
        return 0;
    case 0x206:
        if (static_cast<float>(st->lRx) > 500.0f) return 1;
        return 0;
    case 0x207:
        if (static_cast<float>(st->lRy) > 500.0f) return 1;
        return 0;
    case 0x208:
        if (static_cast<float>(st->lRz) > 500.0f) return 1;
        return 0;
    case 0x209:
        if (static_cast<float>(st->lRx) < -500.0f) return 1;
        return 0;
    case 0x20A:
        if (static_cast<float>(st->lRy) < -500.0f) return 1;
        return 0;
    case 0x20B:
        if (static_cast<float>(st->lRz) < -500.0f) return 1;
        return 0;
    case 0x20C:
        if (LOWORD(st->rgdwPOV[0]) != 0xFFFF)
        {
            if (st->rgdwPOV[0] < 9000) return 1;
            if (st->rgdwPOV[0] > 27000) return 1;
        }
        return 0;
    case 0x20D:
        if (LOWORD(st->rgdwPOV[0]) != 0xFFFF)
        {
            if (st->rgdwPOV[0] > 0 && st->rgdwPOV[0] < 18000) return 1;
        }
        return 0;
    case 0x20E:
        if (LOWORD(st->rgdwPOV[0]) != 0xFFFF)
        {
            if (st->rgdwPOV[0] > 9000 && st->rgdwPOV[0] < 27000) return 1;
        }
        return 0;
    case 0x20F:
        if (LOWORD(st->rgdwPOV[0]) != 0xFFFF)
        {
            if (st->rgdwPOV[0] > 18000) return 1;
        }
        return 0;
    }
    return 0;
}

bool IsPadInputPressed(int padIndex, int code)
{
    if (padIndex < 0 || padIndex >= g_padCount)
    {
        return false;
    }
    return CheckPadInput(&g_padStates[padIndex], code) != 0;
}

static int GetPadButtonState(const DIJOYSTATE* state, int code)
{
    if (code < 0 || state == NULL)
    {
        return 0;
    }
    return CheckPadInput(state, code);
}

int GetPressedPadInput(int padIndex)
{
    const DIJOYSTATE* st = GetGamepadState(padIndex);
    if (st == NULL)
    {
        return -1;
    }
    for (int i = 0x300; i < 0x310; ++i)
    {
        if (GetPadButtonState(st, i))
        {
            return i;
        }
    }
    for (int i = 0x200; i < 0x211; ++i)
    {
        if (GetPadButtonState(st, i))
        {
            return i;
        }
    }
    return -1;
}
