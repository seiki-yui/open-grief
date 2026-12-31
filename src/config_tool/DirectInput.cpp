#include "DirectInput.h"
#include "FilePath.h"
#include <cstring>

CDirectInput g_input;

CDirectInput::~CDirectInput()
{
    ReleaseDirectInput();
}

bool CDirectInput::InitDirectInput(HWND window, HINSTANCE hInst)
{
    if (m_pDI != NULL)
    {
        return true;
    }

    m_hWnd = window;
    HRESULT hr = CoCreateInstance(CLSID_DirectInput8, NULL, CLSCTX_ALL,
                                  IID_IDirectInput8A, reinterpret_cast<void**>(&m_pDI));
    if (FAILED(hr))
    {
        // Shift-JIS: "DirectInputオブジェクトの作成に失敗#0"
        ShowError("DirectInput\x83\x49\x83\x75\x83\x57\x83\x46\x83\x4e\x83\x67\x82\xcc\x8d\xec\x90\xac\x82\xc9\x8e\xb8\x94\x73#0");
        return false;
    }
    hr = m_pDI->Initialize(hInst, DIRECTINPUT_VERSION);
    if (FAILED(hr))
    {
        // Shift-JIS: "DirectInputオブジェクトの作成に失敗#1"
        ShowError("DirectInput\x83\x49\x83\x75\x83\x57\x83\x46\x83\x4e\x83\x67\x82\xcc\x8d\xec\x90\xac\x82\xc9\x8e\xb8\x94\x73#1");
        return false;
    }
    return true;
}

void CDirectInput::ReleaseDirectInput()
{
    if (m_pMouse != NULL)
    {
        m_pMouse->Unacquire();
        m_pMouse->Release();
        m_pMouse = NULL;
    }
    if (m_pKeyboard != NULL)
    {
        m_pKeyboard->Unacquire();
        m_pKeyboard->Release();
        m_pKeyboard = NULL;
    }
    for (size_t i = 0; i < m_padDevices.size(); ++i)
    {
        if (m_padDevices[i] != NULL)
        {
            m_padDevices[i]->Unacquire();
            m_padDevices[i]->Release();
            m_padDevices[i] = NULL;
        }
    }
    m_padDevices.clear();
    m_padStates.clear();
    m_padButtons.clear();
    if (m_pDI != NULL)
    {
        m_pDI->Release();
        m_pDI = NULL;
    }
}

void CDirectInput::ShowError(const char* message)
{
    MessageBoxA(m_hWnd, message, "DInput-Error", MB_OK);
}

bool CDirectInput::InitKeyboard()
{
    if (m_pKeyboard == NULL)
    {
        HRESULT hr = m_pDI->CreateDevice(GUID_SysKeyboard, &m_pKeyboard, NULL);
        if (FAILED(hr))
        {
            // Shift-JIS: "キーボードの初期化に失敗"
            ShowError("\x83\x4c\x81\x5b\x83\x7b\x81\x5b\x83\x68\x82\xcc\x8f\x89\x8a\xfa\x89\xbb\x82\xc9\x8e\xb8\x94\x73");
            return false;
        }
        hr = m_pKeyboard->SetDataFormat(&c_dfDIKeyboard);
        if (FAILED(hr))
        {
            // Shift-JIS: "データフォーマットの設定に失敗"
            ShowError("\x83\x66\x81\x5b\x83\x5e\x83\x74\x83\x48\x81\x5b\x83\x7d\x83\x62\x83\x67\x82\xcc\x90\xdd\x92\xe8\x82\xc9\x8e\xb8\x94\x73");
            return false;
        }
        // 0x16 = DISCL_NOWINKEY | DISCL_NONEXCLUSIVE | DISCL_FOREGROUND
        hr = m_pKeyboard->SetCooperativeLevel(m_hWnd, DISCL_NOWINKEY | DISCL_NONEXCLUSIVE | DISCL_FOREGROUND);
        if (FAILED(hr))
        {
            // Shift-JIS: "協調レベルの設定に失敗"
            ShowError("\x8b\xa6\x92\xb2\x83\x8c\x83\x78\x83\x8b\x82\xcc\x90\xdd\x92\xe8\x82\xc9\x8e\xb8\x94\x73");
            return false;
        }
        m_pKeyboard->Acquire();
    }
    return true;
}

bool CDirectInput::EnumGamepads()
{
    if (m_pDI == NULL)
    {
        return true;
    }
    HRESULT hr = m_pDI->EnumDevices(DI8DEVCLASS_GAMECTRL, EnumJoyCallback, NULL, DIEDFL_ATTACHEDONLY);
    if (FAILED(hr))
    {
        // Shift-JIS: "デバイスの列挙に失敗"
        ShowError("\x83\x66\x83\x6f\x83\x43\x83\x58\x82\xcc\x97\xf1\x8b\x93\x82\xc9\x8e\xb8\x94\x73");
        return false;
    }
    m_padCount = static_cast<unsigned char>(m_padDevices.size());
    DIJOYSTATE empty;
    memset(&empty, 0, sizeof(empty));
    m_padStates.assign(m_padCount, empty);
    return true;
}

void CDirectInput::UpdateKeyboard()
{
    if (m_pKeyboard != NULL)
    {
        HRESULT hr = m_pKeyboard->GetDeviceState(sizeof(m_keyState), m_keyState);
        if (FAILED(hr))
        {
            m_pKeyboard->Acquire();
            memset(m_keyState, 0, sizeof(m_keyState));
        }
    }
}

void CDirectInput::UpdateGamepads()
{
    if (m_pDI == NULL)
    {
        return;
    }
    for (int i = 0; i < m_padCount; ++i)
    {
        if (m_padDevices[i] != NULL)
        {
            if (FAILED(m_padDevices[i]->Poll()))
            {
                m_padDevices[i]->Acquire();
            }
            m_padDevices[i]->GetDeviceState(sizeof(DIJOYSTATE), &m_padStates[i]);
        }
    }
}

// 主程序使用相对坐标模式。配置工具启动时仅初始化键盘和手柄。
void CDirectInput::UpdateMouse()
{
    if (m_pMouse != NULL)
    {
        if (FAILED(m_pMouse->GetDeviceState(sizeof(m_mouseState), &m_mouseState)))
        {
            m_pMouse->Acquire();
        }
    }
}

// 主程序在 0x004188EB 和 0x0045DAA3 取得鼠标的客户区坐标。
void CDirectInput::GetMousePosition(POINT* point)
{
    GetCursorPos(point);
    ScreenToClient(g_modulePath.m_hWnd, point);
}

bool CDirectInput::InitMouse()
{
    if (m_pMouse == NULL)
    {
        HRESULT hr = m_pDI->CreateDevice(GUID_SysMouse, &m_pMouse, NULL);
        if (FAILED(hr))
        {
            ShowError("\x83\x7d\x83\x45\x83\x58\x82\xcc\x8f\x89\x8a\xfa\x89\xbb\x82\xc9\x8e\xb8\x94\x73");
            return false;
        }
        hr = m_pMouse->SetDataFormat(&c_dfDIMouse2);
        if (FAILED(hr))
        {
            ShowError("\x83\x66\x81\x5b\x83\x5e\x83\x74\x83\x48\x81\x5b\x83\x7d\x83\x62\x83\x67\x82\xcc\x90\xdd\x92\xe8\x82\xc9\x8e\xb8\x94\x73");
            return false;
        }
        hr = m_pMouse->SetCooperativeLevel(m_hWnd, DISCL_NONEXCLUSIVE | DISCL_FOREGROUND);
        if (FAILED(hr))
        {
            ShowError("\x8b\xa6\x92\xb2\x83\x8c\x83\x78\x83\x8b\x82\xcc\x90\xdd\x92\xe8\x82\xc9\x8e\xb8\x94\x73");
            return false;
        }
        DIPROPDWORD mode;
        mode.diph.dwSize = sizeof(mode);
        mode.diph.dwHeaderSize = sizeof(mode.diph);
        mode.diph.dwObj = 0;
        mode.diph.dwHow = DIPH_DEVICE;
        mode.dwData = DIPROPAXISMODE_REL;
        hr = m_pMouse->SetProperty(DIPROP_AXISMODE, &mode.diph);
        if (FAILED(hr))
        {
            ShowError("\x83\x76\x83\x8d\x83\x70\x83\x65\x83\x42\x82\xcc\x90\xdd\x92\xe8\x82\xc9\x8e\xb8\x94\x73");
            return false;
        }
        m_pMouse->Acquire();
    }
    return true;
}

const unsigned char* CDirectInput::GetKeyStateBuffer()
{
    return m_keyState;
}

bool CDirectInput::IsKeyPressed(unsigned char key)
{
    return (m_keyState[key] & 0x80) != 0;
}

int CDirectInput::GetGamepadCount()
{
    return m_padCount;
}

const DIJOYSTATE* CDirectInput::GetGamepadState(int padIndex)
{
    if (padIndex < 0 || padIndex >= m_padCount)
    {
        return NULL;
    }
    return &m_padStates[padIndex];
}

std::string CDirectInput::GetGamepadName(int index)
{
    if (index < 0 || index >= m_padCount)
    {
        return "";
    }
    return m_padNames[index];
}

// 前六项为已设置在 -1000 到 1000 范围内的模拟轴，最后两项为方向帽的水平和垂直分量。
float GetPadAxis(const DIJOYSTATE* st, int code)
{
    switch (code)
    {
    case 0x100: return st->lX / 1000.0f;
    case 0x101: return st->lY / 1000.0f;
    case 0x102: return st->lZ / 1000.0f;
    case 0x103: return st->lRx / 1000.0f;
    case 0x104: return st->lRy / 1000.0f;
    case 0x105: return st->lRz / 1000.0f;
    case 0x106:
        if (LOWORD(st->rgdwPOV[0]) != 0xFFFF)
        {
            if (st->rgdwPOV[0] > 18000) return -1.0f;
            if (st->rgdwPOV[0] > 0 && st->rgdwPOV[0] < 18000) return 1.0f;
        }
        return 0.0f;
    case 0x107:
        if (LOWORD(st->rgdwPOV[0]) != 0xFFFF)
        {
            if (st->rgdwPOV[0] < 9000 || st->rgdwPOV[0] > 27000) return -1.0f;
            if (st->rgdwPOV[0] > 9000 && st->rgdwPOV[0] < 27000) return 1.0f;
        }
        return 0.0f;
    }
    return 0.0f;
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

bool CDirectInput::IsPadInputPressed(int padIndex, int code)
{
    if (padIndex < 0 || padIndex >= m_padCount)
    {
        return false;
    }
    return CheckPadInput(&m_padStates[padIndex], code) != 0;
}

BOOL CALLBACK CDirectInput::EnumJoyCallback(const DIDEVICEINSTANCEA* pdidInstance, VOID* /*pContext*/)
{
    if (g_input.m_pDI == NULL)
    {
        return DIENUM_STOP;
    }

    g_input.m_padDevices.push_back(NULL);
    HRESULT hr = g_input.m_pDI->CreateDevice(
        pdidInstance->guidInstance, &g_input.m_padDevices.back(), NULL);
    if (FAILED(hr))
    {
        g_input.m_padDevices.pop_back();
        return DIENUM_STOP;
    }

    g_input.m_padDevices.back()->SetDataFormat(&c_dfDIJoystick);
    g_input.m_padDevices.back()->SetCooperativeLevel(g_input.m_hWnd, DISCL_EXCLUSIVE | DISCL_FOREGROUND);

    DIDEVCAPS caps;
    caps.dwSize = sizeof(DIDEVCAPS);
    g_input.m_padDevices.back()->GetCapabilities(&caps);
    g_input.m_padButtons.push_back(caps.dwButtons);
    g_input.m_padDevices.back()->EnumObjects(EnumAxesCallback, NULL, DIDFT_AXIS);

    DIDEVICEINSTANCEA info;
    info.dwSize = sizeof(DIDEVICEINSTANCEA);
    g_input.m_padDevices.back()->GetDeviceInfo(&info);
    std::string name(info.tszProductName);
    g_input.m_padNames.push_back(name);
    return DIENUM_CONTINUE;
}

BOOL CALLBACK CDirectInput::EnumAxesCallback(const DIDEVICEOBJECTINSTANCEA* pdidoi, VOID* /*pContext*/)
{
    DIPROPRANGE diprg;
    diprg.diph.dwSize = sizeof(DIPROPRANGE);
    diprg.diph.dwHeaderSize = sizeof(DIPROPHEADER);
    diprg.diph.dwHow = DIPH_BYID;
    diprg.diph.dwObj = pdidoi->dwType;
    diprg.lMin = -1000;
    diprg.lMax = 1000;
    if (FAILED(g_input.m_padDevices.back()->SetProperty(DIPROP_RANGE, &diprg.diph)))
    {
        return DIENUM_STOP;
    }
    return DIENUM_CONTINUE;
}
