#pragma once
#include "DirectInput.h"

inline unsigned char GetPadButtonState(const DIJOYSTATE* state, int code)
{
    if (code < 0 || state == NULL)
    {
        return 0;
    }
    return CheckPadInput(state, code);
}

inline int GetPressedPadInput(int padIndex)
{
    const DIJOYSTATE* st = g_input.GetGamepadState(padIndex);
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
