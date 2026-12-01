# Blender to Yandere Simulator (`MonsterHighMod` v2.0+) Export Guide

`MonsterHighMod` v2.0 loads custom 3D accessories (`.obj`) and character textures (`.png`) dynamically from `BepInEx/plugins/MonsterHighMod/Characters/<id>/character.json` at runtime — **no Unity Editor required**.

---

## 1. Blender `.obj` Export Settings (Blender 3.x / 4.x)

Use **File → Export → Wavefront (.obj)** with these exact settings:

| Setting | Required Value | Why |
| :--- | :--- | :--- |
| **Forward Axis** | **`-Z`** (`-Z Forward`) | Matches Unity's left-handed forward convention (`+Z` forward after import). |
| **Up Axis** | **`+Y`** (`Y Up`) | Matches Unity's `+Y` up world/bone axis. |
| **Scale** | **`1.0`** | Standard Unity meters (`1 Blender unit = 1 meter`). |
| **Triangulate Mesh** | **Checked (`ON`)** | Ensures clean triangle winding with zero n-gon artifacts. |
| **UV Coordinates** | **Checked (`ON`)** | Required for `texturePath` PNG mapping. |
| **Normals** | **Checked (`ON`)** | Preserves smooth/weighted normals exported from Blender. |
| **Material Groups** | **Checked (`ON`)** | Writes `usemtl <name>` directives so submeshes (e.g., `lens`) are recognized. |
| **Apply Modifiers** | **Checked (`ON`)** | Bakes Mirror, Subdivision, and Solidify modifiers into the mesh. |

### Authoring Tips
- **Origin / Pivot**: Place the mesh origin at the attachment point on the target bone (for example, the center of `Head` or `Neck`) so `localPosition` offsets in `character.json` stay small and intuitive.
- **Scale Reference**: Ayano's head is roughly `0.18 m` wide (`X = ±0.09 m`), `0.22 m` tall (`Head` bone to crown `Y ≈ +0.186 m`, hair crown `Y ≈ +0.194 m`), and front eye sockets sit around `Head`-local `X = ±0.0375 m, Y = +0.048 m, Z = +0.111 m`.
- **Transparent Submeshes (Glasses Lenses / Aquatic Fins)**: Assign a dedicated material slot in Blender named `lens` (or set `"transparentSubmesh": "<name>"` and optional `"transparentColorHex": "#RRGGBBAA"` in `character.json`). The mod automatically renders that submesh with a translucent shader (`renderQueue = 3000`).
- **Lighting & Materials**: The runtime loader binds `texturePath` with `Color.white` (`TextureWrapMode.Repeat`) onto Unity's `Standard` shader (`metallic = 0`, `glossiness = 0.1` for matte fur/fabric; subtle sheen on submeshes containing `gold`, `silver`, `metal`, `hoop`, `bolt`, `buckle`, `diadem`, `tiara`, or `crown`), so painted textures never wash out white.

---

## 2. Supported Bone Targets

Set `"bone"` on any entry in `attachments[]` to attach directly to `YandereScript`:

- `"Head"` — ears, hats, headbands, diaras/crowns, ear fins, glasses, bows
- `"Neck"` — chokers, neck bolts (Frankie), collars, scarves
- `"Spine3"` — upper torso / backpack / wings / shoulder accessories
- `"Spine2"` — mid-torso / belts / sashes
- `"LeftHand"` — left-hand props / bracelets / rings
- `"RightHand"` — right-hand props / bracelets / rings

*(You can also pass any exact child bone name or relative transform path under `YandereChan`.)*

---

## 3. `character.json` Manifest Example

Place each character in its own subfolder: `BepInEx/plugins/MonsterHighMod/Characters/<id>/character.json`.

```json
{
  "id": "clawdeen",
  "displayName": "Clawdeen Wolf",
  "subtitle": "G1 Classic (2010)",
  "accentColorHex": "#8E44AD",
  "defaultHairstyleId": 1,
  "iconPath": "icon.png",
  "eyeColorHex": "#E0961A",
  "leftEyeColorHex": "",
  "rightEyeColorHex": "",
  "textures": {
    "face": "face.png",
    "uniform": "uniform.png",
    "sweater": "sweater.png",
    "blazer": "blazer.png",
    "gym": "gym.png",
    "swimsuit": "swimsuit.png",
    "nude": "nude.png",
    "skin": "skin.png",
    "hair": "hair.png"
  },
  "attachments": [
    {
      "name": "wolf_ears",
      "meshPath": "wolf_ears.obj",
      "texturePath": "ears_tex.png",
      "bone": "Head",
      "localPosition": [0.0, 0.118, 0.010],
      "localEuler": [0.0, 0.0, 0.0],
      "localScale": [0.96, 0.96, 0.96]
    }
  ]
}
```

> **Heterochromia Tip (e.g., Frankie Stein)**: Set both `"rightEyeColorHex": "#34D399"` and `"leftEyeColorHex": "#60A5FA"` in `character.json` to activate Yandere Simulator's native `RightEyeRenderer` and `LeftEyeRenderer` independent eye-color overlays automatically!

---

## 4. Live In-Game Iteration Workflow

1. Edit `localPosition`, `localEuler`, `localScale` in `character.json` (or overwrite a `.obj` / `.png` file).
2. Press **`F10`** (or **`PageDown`**) in-game — all `character.json` manifests, PNGs, and OBJs reload immediately without restarting Yandere Simulator.
3. Press **`F9`** (or **`PageUp`**) to open the GTA-style radial character wheel and preview any discovered character.
4. Press **`F8`** (or **`Home`**) to cycle hairstyles live and find the ideal `defaultHairstyleId`.
