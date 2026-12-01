# HANDOFF BRIEF B — v2.0.0 Part 2: Core 6 Monster High G1 Character Packs & Final Packaging

## Context (Completed in Part 1)
- `MonsterHighMod.dll` (`v2.0.0`, `60,928` bytes, 0 warnings / 0 errors) is built and deployed to both `dist/ClawdeenMod_Package/BepInEx/plugins/MonsterHighMod/` and `YandereSimulator/BepInEx/plugins/MonsterHighMod/`.
- The mod now dynamically discovers all `BepInEx/plugins/MonsterHighMod/Characters/<id>/character.json` packs on startup and on `F10` / `PageDown` live reload.
- `F9` / `PageUp` opens the GTA-style radial selection wheel (`RadialMenuUI.cs`) with `N` wedges + center `"Ayano (Original)"` hub, `0.2x` slow-mo, accent glow, and circular portrait icons (`iconPath`).
- `ObjMeshLoader.BuildAccessoryObject` binds `texturePath` cleanly with `Color.white` onto `Standard` (`metallic=0, glossiness=0.1` for matte fur/fabric; subtle sheen for metallic submeshes; transparent `renderQueue=3000` for `transparentSubmesh` / `lens`).
- Multi-bone attachment is supported via `"bone"`: `"Head"`, `"Neck"`, `"Spine2"`, `"Spine3"`, `"LeftHand"`, `"RightHand"`.

---

## Objective for Brief B
Populate `BepInEx/plugins/MonsterHighMod/Characters/` with **all 6 Core G1 Monster High protagonists** (replacing the temporary placeholder `Characters/clawdeen/character.json` and removing legacy unused `Assets/` files from the final v2.0.0 distribution once self-contained inside `Characters/<id>/`), then package `dist/MonsterHigh_YanSim_Mod_v2.0.0.zip`.

---

## Core 6 G1 Roster Specifications

Each folder `Characters/<id>/` must be **100% self-contained** with:
- `character.json`
- `icon.png` (`256x256` RGBA circular-framed stylized portrait/emblem icon for the radial wheel)
- Template-preserving `1024x1024` textures generated directly over `YandereSimulator/YandereSimulator_Data/StreamingAssets/*Template.png` (preserving 100% of sclera, eyelashes, nose/mouth linework, and fabric creases — NO crude PIL overlays!):
  - `face.png`, `uniform.png`, `sweater.png`, `blazer.png`, `gym.png`, `swimsuit.png`, `nude.png`, `skin.png`, `hair.png`
- Sculpted outward-wound smooth-normal (`vn`) `.obj` 3D accessories + their painted `512x512` textures:

1. **`clawdeen` — Clawdeen Wolf** (`accentColorHex`: `"#A855F7"`, subtitle: `"G1 Classic (2010)"`)
   - **Skin / Eyes / Hair**: Warm rich amber-brown skin, golden-amber irises, deep espresso-brown hair with subtle plum lowlights.
   - **Uniform**: Deep purple/gold/black animal-inspired palette (clean fabric recolor, zero MS-Paint circles).
   - **3D Attachments**: `wolf_ears.obj` (`bone: "Head"`, pierced wolf ears with chunky gold hoops, `ears_tex.png`, `localPosition: [0.0, 0.165, 0.006]`, `localScale: [1.6, 1.6, 1.6]`).

2. **`draculaura` — Draculaura** (`accentColorHex`: `"#EC4899"`, subtitle: `"G1 Classic (2010)"`)
   - **Skin / Eyes / Hair**: Pale pastel-pink skin, rosy pink-violet irises, jet-black hair with soft magenta-pink streaks.
   - **Uniform**: Classic Victorian gothic hot-pink & black vest/skirt palette.
   - **3D Attachments**: `bat_headband.obj` (`bone: "Head"`, bat-wing ribbon headband, `headband_tex.png`, `localPosition: [0.0, 0.148, 0.006]`, `localScale: [1.15, 1.15, 1.15]`).

3. **`frankie` — Frankie Stein** (`accentColorHex`: `"#14B8A6"`, subtitle: `"G1 Classic (2010)"`)
   - **Skin / Eyes / Hair**: Mint-green skin with subtle cheek stitch linework, heterochromia (green + icy blue irises!), jet-black & platinum-white streaked hair.
   - **Uniform**: Classic preppy plaid-inspired teal/black/white/red-tie palette.
   - **3D Attachments**: `neck_bolts.obj` (`bone: "Neck"`, iconic twin silver cylindrical hex-head neck bolts protruding left/right of neck, `bolts_tex.png`, `localPosition: [0.0, 0.045, 0.0]`, `localScale: [1.0, 1.0, 1.0]`).

4. **`cleo` — Cleo de Nile** (`accentColorHex`: `"#F59E0B"`, subtitle: `"G1 Classic (2010)"`)
   - **Skin / Eyes / Hair**: Warm golden-tan skin, turquoise-amber eyes with royal teal eyeliner accent, glossy jet-black hair with subtle gold tinsel highlights.
   - **Uniform**: Royal Egyptian turquoise, gold trim, and warm cream bandage-inspired wrap tones.
   - **3D Attachments**: `egyptian_tiara.obj` (`bone: "Head"`, golden cobra/sunburst headband tiara with turquoise gem, `tiara_tex.png`, `localPosition: [0.0, 0.140, 0.025]`, `localScale: [1.12, 1.12, 1.12]`).

5. **`lagoona` — Lagoona Blue** (`accentColorHex`: `"#38BDF8"`, subtitle: `"G1 Classic (2010)"`)
   - **Skin / Eyes / Hair**: Soft seafoam-aqua pale blue skin, ocean-blue irises with light freckles, sunlit blonde hair with soft aqua tips.
   - **Uniform**: Sporty surf-coral, seafoam-teal, and black athletic trim palette.
   - **3D Attachments**: `fin_ears.obj` (`bone: "Head"`, sculpted translucent-edged aquatic sea-monster ear fins + pink flower clip, `fins_tex.png`, `localPosition: [0.0, 0.075, 0.005]`, `localScale: [1.15, 1.15, 1.15]`).

6. **`ghoulia` — Ghoulia Yelps** (`accentColorHex`: `"#EF4444"`, subtitle: `"G1 Classic (2010)"`)
   - **Skin / Eyes / Hair**: Cool pale zombie-gray skin, pale blue-gray irises, vibrant electric-blue hair with darker cerulean shading.
   - **Uniform**: Cherry-red, black, and white geek-chic palette.
   - **3D Attachments**: `cat_eye_glasses.obj` (`bone: "Head"`, iconic white-framed G1 cat-eye glasses with `transparentSubmesh: "lens"` double-sided clear/tinted lenses, `glasses_tex.png`, `localPosition: [0.0, 0.068, 0.080]`, `localScale: [1.05, 1.05, 1.05]`).

---

## Packaging & Verification Checklist for Brief B
1. Write clean Python generator script(s) under `tools/` using `YandereSimulator/YandereSimulator_Data/StreamingAssets/*Template.png` (never ship raw templates in `dist/`).
2. Validate every `Characters/<id>/character.json` parses cleanly and every referenced `.png` and `.obj` exists on disk.
3. Update `dist/ClawdeenMod_Package/LEGGIMI_INSTALLAZIONE.txt` for v2.0.0 (`F9` / `PageUp` Radial Wheel, `F8` / `Home` Hairstyle Cycler, `F10` / `PageDown` Live Reload, plus how to drop custom Blender characters into `Characters/`).
4. Include `docs/BLENDER_EXPORT_GUIDE.md` in the zip (e.g., `BLENDER_EXPORT_GUIDE.md` at mod folder or root).
5. Sync `dist/ClawdeenMod_Package/` -> `YandereSimulator/`, package `dist/MonsterHigh_YanSim_Mod_v2.0.0.zip`, verify with `unzip -t`, record size & SHA256 in `.sim/STATE.md`, and commit cleanly to Git.
