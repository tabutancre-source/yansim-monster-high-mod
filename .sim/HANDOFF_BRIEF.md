# HANDOFF BRIEF #4 — Iterate, Polish, Edge-Case Hardening & Final Windows Plug-and-Play Packaging

- **ROLE**: Neon / Carbon — QA Hardening & Release Packaging Engineer
- **ORCHESTRATOR**: Carbon
- **PROJECT**: Monster High "Clawdeen Wolf" (G1 + G3) Playable Mod for Yandere Simulator
- **PREREQUISITE**: Brief #3 complete (`MonsterHighMod.dll` rebuilt with 0 warnings/0 errors; 22 pixel-aligned G1/G3 PNGs + 3 high-detail outward-wound smooth-normal `.obj` meshes deployed to both `dist/ClawdeenMod_Package/` and `YandereSimulator/`).

---

### STEP 0 — READ SHARED MEMORY FIRST
Read `.sim/MISSION.md`, `.sim/STATE.md`, and `.sim/TRIAL_AND_ERROR.md` in `/home/admin/Documenti/Apps/YANMOD/`.
Check `YandereSimulator/BepInEx/plugins/MonsterHighMod/runtime_dump.json` and `DumpedUVs/` if the user has run a Windows test pass since Brief #3; if present, use them to fine-tune `Head` bone offsets (`ModConfig.cs`), hairstyle IDs, and material slot classification!

---

### OBJECTIVE
Harden all gameplay edge cases in `MonsterHighMod.dll` (blood overlays, shower/towel, uniform/outfit changes, scene transitions, `F9`/`F10` controls, and cleanup), verify package hygiene, write user-friendly installation & controls documentation, and produce the final plug-and-play Windows release archive `dist/ClawdeenWolf_G1_G3_YanSimMod.zip`.

---

### TASK 1 — EDGE-CASE AUDIT & C# HARDENING (`src/MonsterHighMod/`)
1. **Blood & Water Preservation (`_OverlayTex` / `_BlendAmount`)**:
   - Audit every material assignment in `ClawdeenController.cs` to guarantee `_MainTex` is the ONLY property modified on `YandereScript.MyRenderer.materials` (never replacing `Material` instances, never resetting `_OverlayTex`, `_OverlayTex1`, `_BlendAmount`, `_BlendAmount1`, or `_Blood`).
2. **Additional `YandereScript` Hooks & State Sync**:
   - Check if `SetUniform()`, `UpdateStockings()`, `ApplyCustomCostume()`, or `UpdateShaderAndColor()` in `Assembly-CSharp.dll` can reset `_MainTex` without changing `Schoolwear`. Ensure `YanderePatches.cs` or `LateUpdate` catches them cleanly with zero per-frame GC allocations.
   - Verify `Off` mode (`F9` -> Vanilla Ayano) restores 100% of original body + hair textures and hides all 3D attachments (`WolfEars_G1`, `WolfEars_G3`, `Glasses_G3`).
   - Verify scene reloads (e.g., HomeScene -> SchoolScene -> Reset Day) cleanly re-parent accessories to the new `YandereScript.Head` without leaking `Texture2D` / `Mesh` / `Material` objects.
3. **Config & Diagnostics Polish**:
   - Ensure `BepInEx/config/com.yanmod.clawdeenwolf.cfg` defaults are clean, well-commented, and live-reloadable via `F10` (`WolfEarsPosition`, `WolfEarsRotation`, `WolfEarsScale`, `GlassesPosition`, `GlassesRotation`, `GlassesScale`, `G1HairstyleId`, `G3HairstyleId`).
   - If `runtime_dump.json` exists from a Windows test run, calibrate `G1EarsPosition`, `G3EarsPosition`, `G3GlassesPosition`, and `G1HairstyleId` / `G3HairstyleId` directly from `memeGlasses` / `konGlasses` / `hairstyles[]`.

---

### TASK 2 — PACKAGE HYGIENE, INSTALL GUIDE & WINDOWS `.zip` BUILD
1. Verify `dist/ClawdeenMod_Package/` contains ONLY clean, distributable mod files (NO raw YanSim templates, NO `.pdb` debug clutter if unneeded, NO `runtime_dump.json` or `DumpedUVs/`):
   - `winhttp.dll` (Doorstop 4.5.0 x64)
   - `doorstop_config.ini` (configured for `BepInEx\core\BepInEx.Preloader.dll`)
   - `BepInEx/core/*` (BepInEx `5.4.23.5`)
   - `BepInEx/plugins/MonsterHighMod/MonsterHighMod.dll`
   - `BepInEx/plugins/MonsterHighMod/Assets/G1/*.png` (11 files)
   - `BepInEx/plugins/MonsterHighMod/Assets/G3/*.png` (11 files)
   - `BepInEx/plugins/MonsterHighMod/Assets/Meshes/*.obj` (3 files)
   - `README_CLAWDEEN_MOD.txt` (concise plug-and-play Windows install steps, `F9` G1/G3/Vanilla toggle, `F10` live config/asset reload, troubleshooting, and how to tune ear/glasses offsets in `BepInEx/config/com.yanmod.clawdeenwolf.cfg`).
2. Build the final plug-and-play archive:
   - `/home/admin/Documenti/Apps/YANMOD/dist/ClawdeenWolf_G1_G3_YanSimMod.zip`
   - Verify zip integrity (`unzip -t`), file list, and size.
3. Sync the final rebuilt `MonsterHighMod.dll` and assets into `/home/admin/Documenti/Apps/YANMOD/YandereSimulator/` as well.

---

### TASK 3 — UPDATE SHARED MEMORY & SIGN-OFF
1. Check off all completed DoD items in `.sim/MISSION.md` and `.sim/STATE.md` (mark Brief #4 `[x]`).
2. Log any edge-case fixes in `.sim/TRIAL_AND_ERROR.md`.
3. Write Brief #5 (Optional Windows Test Buffer / Post-Launch Polish) or final release summary into `.sim/HANDOFF_BRIEF.md`.
