# XlVROX

Play Android games on your PC with keyboard and mouse. Plug in your phone (USB or Wi-Fi), press **Play**,
and use WASD, mouse-aim and custom keys, mapped to real multi-touch.

## Phone setup
Settings → About phone → tap *Build number* 7 times → Developer options → turn on **USB debugging**.
Plug in the cable and tap **Allow**. For Wi-Fi: Developer options → *Wireless debugging* → pair from the Devices tab.

## Controls (default keymap)
| Input | Action |
|---|---|
| W A S D | Virtual joystick (works together with other keys) |
| F1 | Toggle mouse-look (aim). Cursor hides, mouse moves the camera |
| Left click (aim on) | Fire button |
| Space / E / R / Shift / Ctrl | Tap buttons (hold = hold) |
| Esc / Home | Android Back / Home |
| F11 | Fullscreen |

Edit positions in the **Keymap** tab (turn on *Overlay* in Play to see them on the screen). Drag & drop an `.apk` onto the window to install it.

## Build
`build.bat` (Windows) or push to GitHub: the workflow builds `XlVROX_Setup_v2.0.0.exe`.
Bundles adb (Google platform-tools) and scrcpy-server v2.7 (Apache-2.0, Genymobile) in `tools/`.
If you change the scrcpy-server version, change `SERVER_VERSION` in `xlvrox/tools.py` to match.

## Notes
- Only use it on games whose rules allow keyboard/mouse play; some online games ban mapping tools.
- Tests: `python tests/test_core.py`
