# Monster High Mod for Yandere Simulator (Clawdeen Wolf & Draculaura)

Playable **Monster High** character mod for *Yandere Simulator* (Unity 6 Mono, Windows x64), built with **BepInEx 5.4.23.5**.

Switch live in-game between **Clawdeen Wolf (G1 & G3)**, **Draculaura (G1 & G3)**, and vanilla Ayano while keeping animations, blood effects, showers, and outfit changes fully functional.

## Features
- **4 Playable Looks**: Clawdeen Wolf G1, Clawdeen Wolf G3, Draculaura G1, Draculaura G3.
- **Live Hotkey Switching (`F9`)**: Cycle characters anytime in-game without restarting.
- **Custom 3D Accessories**: Runtime-loaded `.obj` wolf ears, G3 glasses, G1 bat-wing headband, G3 witch beret, and heart sunglasses attached to the character's head.
- **Full Gameplay Support**: Preserves native `_OverlayTex` blood/shower layers and supports school uniforms, sweater, blazer, gym uniform, swimsuit, and towel/shower states.
- **Live Tweaking (`F10`)**: Edit accessory positions/scales in `BepInEx/config/com.yanmod.clawdeenwolf.cfg` and reload in-game.

## Installation (Windows)
1. Download `MonsterHigh_YanSim_Mod_v1.1.zip` from the [**Releases**](../../releases) page.
2. Extract the contents directly into your main `YandereSimulator` folder (next to `YandereSimulator.exe`).
3. Launch `YandereSimulator.exe` and press **`F9`** (or `Fn + F9` on laptops) in-game to switch characters.

> **Uninstall:** Delete `BepInEx/`, `winhttp.dll`, and `doorstop_config.ini`. No original game files are modified.

## Controls
| Key | Action |
| :--- | :--- |
| `F9` | Cycle: Clawdeen G1 → Clawdeen G3 → Draculaura G1 → Draculaura G3 → Vanilla Ayano |
| `F10` | Live-reload config (`.cfg`), textures (`.png`), and meshes (`.obj`) |

## Disclaimer
Fan-made, non-commercial mod. Not affiliated with Mattel or YandereDev.
