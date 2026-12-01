# STATE — Project Status, Audit Findings & Technical Registry

## Current Phase
- **Active Phase**: `v2.0.0 RELEASE COMPLETE — CORE 6 MONSTER HIGH PROTAGONISTS + GTA RADIAL WHEEL + EYE UV-WRAP FIX`
- **Lead Architect**: Carbon | **Implementation Agent**: Neon

## Sprint Roadmap
- [x] **Brief #1 (Carbon — Setup & Audit)**: Initialize `.sim/`, audit local YanSim binary & `Assembly-CSharp.dll` metadata, verify BepInEx Unity 6 compatibility, write Brief #2.
- [x] **Brief #2 (Neon — Build Core & Hook)**: Bootstrap user-space `.NET 8.0.428 SDK`, install BepInEx `5.4.23.5`, build `MonsterHighMod.dll` (`netstandard2.1`, `38,400` bytes, 0 warnings / 0 errors) with `YandereScript` hooks, runtime `.obj` loader, diagnostic dumper, prototype G1/G3 `1024x1024` PNGs + `.obj` meshes, and `F9`/`F10` controls.
- [x] **Brief #3 (Neon — G1 + G3 Assets & 3D Attachments)**: Extracted exact official YanSim UV layouts from `YandereSimulator_Data/StreamingAssets/*Template.png` (saved UV reference map in `tools/uv_refs/yansim_uv_map.txt`), generated **22 pixel-aligned G1 & G3 textures** (`face`, `uniform`, `sweater`, `blazer`, `gym`, `swimsuit`, `nude`, `skin`, `hair`, `ears_tex`, `glasses_tex` for each), sculpted high-detail outward-wound smooth-normal (`vn`) `.obj` meshes (`wolf_ears_g1.obj`: `1,320` verts / `2,552` tris; `wolf_ears_g3.obj`: `1,128` verts / `2,152` tris; `glasses_g3.obj`: `422` verts / `784` tris), upgraded `ClawdeenController.cs` (texture-name outfit resolution, UV-preserving skin/garment tint fallback, transparent G3 glasses lenses), rebuilt `MonsterHighMod.dll` (0 warnings / 0 errors), and deployed to both `dist/ClawdeenMod_Package/` and `YandereSimulator/`.
- [x] **Brief #4 (Neon — Polish, Windows Hardening & Packaging)**: Audited all `.cs` files and `doorstop_config.ini` (zero Linux paths, `Info.Location` + `Path.Combine` relative loading, valid Windows `BepInEx\core\BepInEx.Preloader.dll`). Hardened `ClawdeenController.cs` for scene transitions (`SceneManager.sceneUnloaded` cleanup, `PurgeExistingAttachmentChildren` preventing duplicate `WolfEars`/`Glasses` on `Head`, proper `Material`/`Mesh` disposal, `sharedMaterials` poll in `LateUpdate`, bounds checks). Pre-configured `BepInEx/config/BepInEx.cfg` (`[Logging.Console] Enabled = false`, disk logging ON) and commented `BepInEx/config/com.yanmod.clawdeenwolf.cfg` (`DumpRuntimeDiagnostics = false` by default). Added Italian `LEGGIMI_INSTALLAZIONE.txt`, rebuilt `MonsterHighMod.dll` (`Release`, `40,960` bytes, 0 warnings / 0 errors), deployed to both `dist/ClawdeenMod_Package/` and `YandereSimulator/`, and packaged final Windows plug-and-play archive.
- [x] **Brief #5 (Neon — Release Sign-off & Git Commit)**: Verified archive integrity (`unzip -t` OK, 51 files), recorded final `.zip` path/size/SHA256, and committed clean project tree (`src/`, `tools/`, `.sim/`, `dist/ClawdeenWolf_YanSim_Mod_v1.0.zip`) to Git.
- [x] **Feature Sprint v1.1 (Neon — Draculaura G1 & G3)**: Expanded `MonsterHighMod` (`v1.1.0`, same GUID `com.yanmod.clawdeenwolf` for seamless Windows overwrite) to multi-character `F9` cycle (`Clawdeen G1 -> Clawdeen G3 -> Draculaura G1 -> Draculaura G3 -> Off -> Clawdeen G1`) with `F10` live reload, `[Draculaura_G1_Transforms]` / `[Draculaura_G3_Transforms]` config sections, full `PurgeExistingAttachmentChildren` multi-character cleanup, 22 pixel-aligned `1024x1024` RGBA textures (`Assets/Draculaura_G1/` & `Assets/Draculaura_G3/`), and 3 sculpted outward-wound smooth-normal `.obj` meshes (`draculaura_headband_g1.obj`: `1,180` verts / `2,292` tris; `draculaura_hat_g3.obj`: `680` verts / `1,344` tris; `heart_glasses_g3.obj`: `806` verts / `1,488` tris with double-sided translucent pink `lens_pink`).
- [x] **Hotfix v1.1.1 (Neon — Windows Unity 6 Silent Controller Death Fix)**: Enabled `[Chainloader] HideManagerGameObject = true` in `BepInEx.cfg`, removed destructive `_harmony.UnpatchSelf()` from `Plugin.OnDestroy()`, removed `HideFlags.HideAndDontSave` from controller host in favor of standard `DontDestroyOnLoad`, subscribed statically to `SceneManager.sceneLoaded` to guarantee controller survival on every scene load, added `FindFirstObjectByType<YandereScript>()` fallback on `sceneLoaded` + 1-second periodic scan when unbound, added laptop-friendly `PageUp`/`PageDown` fallback hotkeys alongside `F9`/`F10`, and added concise `[Info]` lifecycle/hotkey/binding logs.
- [x] **Visual Overhaul Sprint v1.2.0 (Neon — Template-Preserving Recolor + Ear/Hair Fixes)**: Rewrote `generate_clawdeen_assets.py` and `generate_draculaura_assets.py` using luminance-preserving template recoloring directly over `StreamingAssets/*Template.png` (preserving 100% of Ayano's white sclera, black eyelashes, nose shadow, mouth linework, and facial shading; warm rich amber-brown Clawdeen / pastel pale pink Draculaura skin; luminance-graded golden-amber / rosy pink-violet irises; clean espresso-brown / subtle blurred-lowlight / soft-blended pink hair; zero crude PIL leopard circles or neon-pink bows). Fixed washed-out white 3D accessories by switching `ResolveAccessoryShader()` from YanSim's custom overlay shader to `Standard` (`_Metallic=0, _Glossiness=0.1` for matte fur/fabric, `_MainTex` explicitly bound), scaled up and raised `WolfEars` (`Y=0.165, Scale=1.6`) + Draculaura headband/hat/glasses defaults. Added live `F8` / `Home` in-game hairstyle cycler (`[MonsterHighMod] Hairstyle ID: X / N`). Rebuilt `MonsterHighMod.dll` (`v1.2.0`, 0 warnings / 0 errors) and packaged `MonsterHigh_YanSim_Mod_v1.2.0.zip`.
- [x] **Architecture & UI Sprint v2.0.0 Part 1 (Neon — Blender-Ready Data-Driven Engine + GTA-Style Radial Wheel)**: Refactored `MonsterHighMod` from hardcoded G1/G3 enums into a dynamic `Characters/<id>/character.json` discovery engine (`CharacterManifest.cs`, `UnityEngine.JSONSerializeModule.dll` + `JsonUtility`, `F10`/`PageDown` live reload). Added multi-bone transform lookup (`Head`, `Neck`, `Spine2`, `Spine3`, `LeftHand`, `RightHand` + recursive fallback), moved clean `Standard` (`metallic=0, glossiness=0.1`, `Color.white` + `_MainTex` binding, optional `transparentSubmesh` lens shader) accessory building into `ObjMeshLoader.cs`. Built zero-dependency GTA-style radial wheel (`RadialMenuUI.cs`, `F9`/`PageUp` toggle, `Esc` cancel, `Time.timeScale = 0.2f` slow-mo with guaranteed restore in `Close`/`OnDisable`/`OnDestroy`, procedural anti-aliased `512x512` ring/wedge textures, polar hit-testing, center `"Ayano (Original)"` hub). Added `docs/BLENDER_EXPORT_GUIDE.md` and placeholder `Characters/clawdeen/character.json`. Compiled `MonsterHighMod.dll` (`v2.0.0`, `60,928` bytes, **0 warnings / 0 errors**) and synced to `dist/ClawdeenMod_Package/` + `YandereSimulator/`.
- [x] **Brief B (v2.0.0 Part 2 — Eye Bug Root-Cause Fix, Core 6 G1 Character Packs & Release Packaging)**: Diagnosed and fixed the v1.2.0 broken-eyes bug (`TextureWrapMode.Clamp` collapsing YanSim's negative-U `[-0.994, -0.013]` head/eye submesh onto column `x = 0` of `face.png` -> switched 3D textures to `TextureWrapMode.Repeat`, hardened `ClassifySlot` for `YandereHair` / `NudeMesh`, and added `RightEyeRenderer`/`LeftEyeRenderer` heterochromia support via `eyeColorHex` / `leftEyeColorHex` / `rightEyeColorHex`). Built maintainable generators (`tools/generate_core6_meshes.py` + `tools/generate_core6_roster.py`) calibrated to exact `level12` `Head`/`Neck` + `BD_Ayano_Hair` geometry, outputting all 6 Core G1 protagonists (**Clawdeen Wolf, Draculaura, Frankie Stein, Cleo de Nile, Lagoona Blue, Ghoulia Yelps**) into self-contained `Characters/<id>/` folders, removed legacy `Assets/`, visually QA'd all 2D/3D renders, synced to `YandereSimulator/`, and packaged `dist/MonsterHigh_YanSim_Mod_v2.0.0.zip`.

## Final Release Artifact (Windows Plug & Play — v2.0.0)
- **Path**: `/home/admin/Documenti/Apps/YANMOD/dist/MonsterHigh_YanSim_Mod_v2.0.0.zip`
- **Size**: `12.50 MiB` (`13,104,891` bytes compressed, `105` files)
- **SHA256**: `2ca32ef960a64e83bb61c30160e54ad2f19ef25f3e8d438ccec9777cdac8637c`
- **Previous Releases**: `v1.2.0` (`dist/MonsterHigh_YanSim_Mod_v1.2.0.zip`), `v1.1.1` (`dist/MonsterHigh_YanSim_Mod_v1.1.1.zip`), `v1.1` (`dist/MonsterHigh_YanSim_Mod_v1.1.zip`), `v1.0` (`dist/ClawdeenWolf_YanSim_Mod_v1.0.zip`)

---

## Local Audit Findings (Read-Only Inspection)

### 1. Yandere Simulator Binary & Engine Metadata
- **Workspace Game Path**: `/home/admin/Documenti/Apps/YANMOD/YandereSimulator` (also original source at `/home/admin/Scaricati/YandereSimulator`)
  - *Staging Note*: Workspace copy contains `YandereSimulator.exe`, `MonoBleedingEdge/`, `globalgamemanagers`, `resources.assets`, and the **entire** `YandereSimulator_Data/Managed/` directory (all DLLs needed to compile!), but stopped alphabetically at `resources.assets` (`UnityPlayer.dll`, `sharedassets*`, and `StreamingAssets/` were not copied into workspace). Do **not** depend on `StreamingAssets/` existing on disk; load mod assets directly from `BepInEx/plugins/MonsterHighMod/Assets/`!
- **Executable Architecture**: `PE32+ executable (GUI) x86-64` (64-bit Windows)
- **Exact Unity Version**: **`6000.2.8f1`** (Unity 6.2 — extracted from `globalgamemanagers`)
- **Scripting Backend**: **Unity Mono (`MonoBleedingEdge`)**, CLR `v4.0.30319`, `netstandard.dll` v2.1 (`90,112` bytes), `Assembly-CSharp.dll` (`5,171,712` bytes, build Nov 15, 2026).

### 2. Local Host Toolchain (Fedora Linux 45 `x86_64`)
- **Available Now**: `python3` (`3.15.2` with **`PIL`/Pillow**, `zlib`, `struct`, `zipfile` preinstalled!), `git`, `curl`, `wget`, `unzip`, `gcc`, `podman`, `strings`, `file`.
- **Missing Globally**: `dotnet`, `mono`, `mcs`, `wine`, `blender`.
- **C# Build Solution for Neon**: Install portable user-space `.NET 8.0 SDK` into `/home/admin/Documenti/Apps/YANMOD/.tools/dotnet` via `https://dot.net/v1/dotnet-install.sh` (zero root/sudo needed) and compile `<TargetFramework>netstandard2.1</TargetFramework>` referencing `YandereSimulator_Data/Managed/*.dll` directly (100% offline compile once SDK is unpacked; no NuGet reference-assembly restore required if referencing `Managed/netstandard.dll` + `BepInEx.dll` + `0Harmony.dll` + `UnityEngine*.dll`).
- **Execution Note**: Because `wine` is absent on this Linux host, Neon cannot launch `YandereSimulator.exe` locally unless user runs it on Windows. Therefore, `MonsterHighMod.dll` **must** rely on exact verified `Assembly-CSharp.dll` symbols (below), wrap hooks defensively in `try/catch`, expose live `BepInEx/config/MonsterHighMod.cfg` transform offsets (`F10` reload), and write `BepInEx/plugins/MonsterHighMod/runtime_dump.json` + dumped UV reference PNGs on first run in Windows.

### 3. Verified `Assembly-CSharp.dll` Symbols (`YandereScript` ECMA-335 Dump)
- **Core Class**: `YandereScript` (global namespace; 938 fields, 154 methods).
- **Exact Bone Path & Field**:
  - Direct field: `public Transform Head;` on `YandereScript` (`yandere.Head`).
  - Fallback hierarchy path: `Character/PelvisRoot/Hips/Spine/Spine1/Spine2/Spine3/Neck/Head` (root bone field: `yandere.PelvisRoot`).
- **Exact Renderer & Hair Fields on `YandereScript`**:
  - `MyRenderer` (`SkinnedMeshRenderer`) — main body/uniform/face skinned mesh!
  - `Hairstyles` (`GameObject[]`), `Hairstyle` (`int`), `LongHairRenderer`, `PonytailRenderer`, `NoPonyRenderer`, `LooseRenderer`, `CustomHair`, `UseCustomHair`.
  - Eyewear references (useful for scale/offset reference on `Head`!): `MemeGlasses`, `KONGlasses`, `EyewearID`.
- **Exact Clothing / Skin / Blood Fields & Methods on `YandereScript`**:
  - Fields: `Schoolwear` (`int`), `PreviousSchoolwear`, `UniformTextures`, `StandardUniformTextures`, `CasualTextures`, `OverlayTextures`, `BloodTextures`, `SkinColor`, `SkinTextures`, `GloveBlood`, `Bloodiness` (property `get_Bloodiness` / `set_Bloodiness`).
  - Methods: `Start()`, `LateUpdate()`, `ChangeSchoolwear()`, `SetUniform()`, `UpdateHair()`, `UpdateHairColor()`, `UpdateEyewear()`, `UpdateBust()`, `UpdateStockings()`, `GrabCustomTextures()`, `ApplyCustomCostume()`, `UpdateShaderAndColor()`.
- **Shader Properties Used by YanSim**:
  - Main texture: `_MainTex`
  - Blood / dirt overlay: `_OverlayTex`, `_OverlayTex1`, `_BlendAmount`, `_BlendAmount1`, `_Blood` (CRITICAL: never overwrite `_OverlayTex` or reset shader when swapping `_MainTex`, so blood & shower work natively!).
- **Native `StreamingAssets` Custom Texture Names (Reference UV Convention = `1024x1024` PNG)**:
  - `/CustomUniform.png`, `/CustomLong.png`, `/CustomSweater.png`, `/CustomBlazer.png`, `/CustomSwimsuit.png`, `/CustomGym.png`, `/CustomNude.png`, `/CustomFace.png`, `/CustomHair.png`, `/CustomLongHairA.png`..`C.png`.

---

## Web Reconnaissance — Exact URLs & Asset Sources

### 1. BepInEx Release (Unity 6000.2.8f1 Mono x64 Compatible)
- **Primary Download URL (BepInEx v5.4.23.5 — Doorstop 4.5.0 + Unity 6 Log Fix `#1264`)**:
  `https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.5/BepInEx_win_x64_5.4.23.5.zip`
- **Fallback Download URL (BepInEx v5.4.23.4 — Doorstop 4.4.1)**:
  `https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.4/BepInEx_win_x64_5.4.23.4.zip`
- **Why 5.4.23.5**: Unity `6000.2.8f1` requires Doorstop 4.x (`winhttp.dll` + new `doorstop_config.ini` schema) AND PR `#1264` fixing `Console`/log-writer exceptions on Unity 6 Mono.

### 2. Clawdeen Wolf G1 & G3 Asset Strategy & References
- **Public Mod Availability**: Web recon confirmed **no existing public playable Clawdeen Wolf G1/G3 mod** exists for Yandere Simulator. Community texture templates use standard `1024x1024` PNG layouts (DeviantArt / YanSim Fandom Resources Wiki).
- **UV Extraction + Procedural Synthesis Advantage**:
  - `YandereSimulator_Data/resources.assets` (`1.63 GB`) and `level*` files are right here on disk, AND at runtime `MonsterHighMod.dll` can read `MyRenderer.materials[i].mainTexture` (via `RenderTexture` blit if non-readable) to tint/composite directly over Ayano's exact native UV islands OR apply pre-authored `1024x1024` PNGs from `BepInEx/plugins/MonsterHighMod/Assets/{G1,G3}/`!
  - **Hybrid Win**: Combining pre-authored `1024x1024` G1/G3 uniform/face/hair PNGs on disk WITH a smart runtime compositor fallback (that preserves original UV shading/creases from Ayano's base texture when tinting skin/eyes/uniforms if raw UV templates aren't pre-extracted) guarantees **zero UV seam mismatch**!
- **3D `.obj` Meshes (No Blender/Unity Editor Needed)**:
  - External search hubs: Sketchfab (`sketchfab.com/tags/wolf-ears`), OpenGameArt, Itch.io.
  - **Fastest Zero-Dependency Sprint Path**: Generate clean, UV-mapped, vertex-normal-smoothed Wavefront `.obj` meshes (`wolf_ears_g1.obj` with dual gold hoop rings, `wolf_ears_g3.obj` with crescent moon studs, `glasses_g3.obj` geometric gold frames) directly via Python (`math` + parametric surface generation) into `BepInEx/plugins/MonsterHighMod/Assets/Meshes/`. Guaranteed clean topology, exact scale (~`0.08m–0.12m` in Unity units relative to `Head`), zero broken n-gons, and zero license/login gates!

## Asset & Source Directory Layout (Verified Brief #2)
```text
/home/admin/Documenti/Apps/YANMOD/
├── .sim/                                       # Shared Inter-Model Memory
├── .tools/dotnet/                              # Portable Linux x64 .NET 8.0.428 SDK
├── src/MonsterHighMod/                         # C# BepInEx plugin source
│   ├── MonsterHighMod.csproj                   # netstandard2.1, zero-NuGet offline build
│   ├── Plugin.cs                               # BepInPlugin entry + Harmony + controller host
│   ├── ModConfig.cs                            # com.yanmod.clawdeenwolf.cfg bindings + Vector3 parser
│   ├── ObjMeshLoader.cs                        # Pure C# Wavefront .obj parser (submeshes, fan tri, neg idx)
│   ├── RuntimeDumper.cs                        # First-frame runtime_dump.json + GPU RenderTexture PNG dumper
│   ├── ClawdeenController.cs                   # F9/F10 toggle/reload, _MainTex-only swap, Head attachments, OnGUI toast
│   └── YanderePatches.cs                       # Harmony postfixes: Start, ChangeSchoolwear, UpdateHair
├── tools/
│   ├── generate_prototype_assets.py            # Brief #2 prototype generator (superseded)
│   ├── generate_clawdeen_assets.py             # Brief #3 pixel-aligned G1/G3 22-texture generator (StreamingAssets UV-aligned)
│   ├── generate_clawdeen_meshes.py             # Brief #3 high-detail outward-wound smooth-normal .obj generator
│   └── uv_refs/yansim_uv_map.txt               # Verified YanSim UV island reference coordinates (not shipped in dist/)
├── dist/ClawdeenMod_Package/                   # Clean Windows plug & play root (BepInEx 5.4.23.5 + MonsterHighMod)
│   ├── winhttp.dll
│   ├── doorstop_config.ini
│   └── BepInEx/
│       ├── core/                               # BepInEx 5.4.23.5 + 0Harmony.dll
│       └── plugins/MonsterHighMod/
│           ├── MonsterHighMod.dll              # Release netstandard2.1, 0 warnings, 0 errors
│           └── Assets/
│               ├── G1/                         # 11 pixel-aligned PNGs (face, uniform, sweater, blazer, gym, swimsuit, nude, skin, hair, ears_tex, glasses_tex)
│               ├── G3/                         # 11 pixel-aligned PNGs (face, uniform, sweater, blazer, gym, swimsuit, nude, skin, hair, ears_tex, glasses_tex)
│               └── Meshes/
│                   ├── wolf_ears_g1.obj        # 199 KB | 1,320 verts, 2,552 tris (fur tufts, concha, dual+cuff gold hoops, smooth vn)
│                   ├── wolf_ears_g3.obj        # 166 KB | 1,128 verts, 2,152 tris (fur tufts, concha, hoop + crescent + stud, smooth vn)
│                   └── glasses_g3.obj          #  60 KB |   422 verts,   784 tris (octagonal gold frames, nose pads, ear-hooks, double-sided lenses, smooth vn)
└── YandereSimulator/                           # Local game directory (BepInEx + MonsterHighMod + all Assets synced)
```
