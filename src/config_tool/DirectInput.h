#pragma once
#define DIRECTINPUT_VERSION 0x0800
#include <windows.h>
#include <dinput.h>
#include <string>

// DirectInput8 COM 封装模块（键盘 + 多手柄轮询，无 DINPUT8.dll 动态导入）
bool __stdcall InitDirectInput(HWND hWnd, HINSTANCE hInst);
bool InitKeyboard();
void EnumGamepads();
void ReleaseDirectInput();

void UpdateKeyboard();
void UpdateGamepads();

const unsigned char* GetKeyStateBuffer();
bool IsKeyPressed(unsigned char key);
int GetGamepadCount();
const DIJOYSTATE* GetGamepadState(int padIndex);
std::string GetGamepadName(int index);
bool IsPadInputPressed(int padIndex, int code);
unsigned char CheckPadInput(const DIJOYSTATE* state, int code);
int GetPressedPadInput(int padIndex);
