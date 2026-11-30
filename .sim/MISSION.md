# MISSION — Monster High "Clawdeen Wolf" (G1 + G3) Mod for Yandere Simulator

## Objective
Deliver a zero-Unity-Editor, plug-and-play Windows mod package (`.zip`) transforming Ayano Aishi (`YandereChan`) into **Clawdeen Wolf** from *Monster High*, supporting **both Generation 1 (G1, 2010 classic)** and **Generation 3 (G3, modern reboot)** aesthetics with live in-game hot-swapping (`F9`).

## Architectural Approach — Option A (Hybrid Reskin + Runtime Bone Attachment)
- **Framework**: **BepInEx 5.4.23.5 (Windows x64 Mono, Doorstop 4.5.0)** — required for Unity `6000.2.8f1` (fixes Unity 6 log-writer crash `#1264`).
- **Plugin (`MonsterHighMod.dll`)**: Lightweight C# (`netstandard2.1`) plugin compiled directly against the game's `YandereSimulator_Data/Managed/*.dll` assemblies.
- **Texture Pipeline**: Swaps `1024x1024` `.png` textures at runtime via `ImageConversion.LoadImage` onto `YandereScript.MyRenderer` (uniform/body, skin/limbs, face) and active hair renderers across schoolwear changes (`ChangeSchoolwear`, gym, swimsuit, shower/towel) while **preserving** `_OverlayTex` / `_BlendAmount` shader properties so blood splatters, washing/showering, animations, and uniform swaps remain 100% intact.
- **3D Accessory Pipeline**: Lightweight pure-C# Wavefront `.obj` runtime mesh loader parenting custom low-poly 3D meshes (`wolf_ears_g1.obj`, `wolf_ears_g3.obj`, `glasses_g3.obj`) directly to `YandereScript.Head` (`Character/PelvisRoot/Hips/Spine/Spine1/Spine2/Spine3/Neck/Head`).

## Character Specifications
1. **Clawdeen Wolf — G1 (2010 Classic)**
   - **Skin / Face**: Deep warm amber-brown (`#6E322A` / `#8B4A2B`), fierce gold eyes (`#EFCA3A`), bold purple eyeshadow (`#CD7BED`), dark crimson lips (`#C0456F`), subtle fangs.
   - **Outfit**: Purple/gold/black animal-print top accents, dark faux-leather/fur-trimmed collar aesthetic, studded gold belt details, black ruffled skirt & striped/fishnet-inspired stockings.
   - **3D Attachments & Hair**: Pierced wolf ears with chunky gold hoop rings (`wolf_ears_g1.obj`), voluminous wavy dark-brown hair (`#4A2518`) with purple/caramel streaks.
2. **Clawdeen Wolf — G3 (Modern Reboot)**
   - **Skin / Face**: Warm caramel-brown (`#CB7C42`), golden-amber eyes, softer berry/coral lips (`#E18B8F`), light freckles.
   - **Outfit**: Vibrant hot-pink/black moon-and-animal print top, lavender/purple jaguar-print uniform skirt/shortall aesthetic (`#A48BBF`), sporty purple/gold sock accents (`#F4D06F`).
   - **3D Attachments & Hair**: Wolf ears with crescent-moon piercings (`wolf_ears_g3.obj`) + oversized geometric gold-framed glasses (`glasses_g3.obj`), two-tone lavender/rose-gold & espresso hair.

## Hard Constraints & Definition of Done (DoD)
- [x] **Zero Unity Editor**: Pure code/script asset generation + runtime `.png` & `.obj` loading.
- [x] **Full Playability**: Rig, animations, blood overlay (`_OverlayTex`), shower/nude (`Schoolwear == 0` / towel), uniform changes (`Schoolwear 1..5`), and sanity/combat unaffected.
- [x] **Live G1 / G3 Toggle**: Pressing `F9` cycles `G1 -> G3 -> Vanilla Ayano -> G1` instantly with on-screen HUD toast confirmation (`OnGUI`) and live config reload (`F10` optional tuning reload for ear/glasses transform offsets).
- [x] **Windows Plug & Play**: Single clean `.zip` (`dist/ClawdeenWolf_YanSim_Mod_v1.0.zip`) containing `winhttp.dll`, `doorstop_config.ini`, `LEGGIMI_INSTALLAZIONE.txt`, pre-configured `BepInEx/config/*.cfg`, and `BepInEx/plugins/MonsterHighMod/...` ready to extract directly into the Yandere Simulator root folder on Windows.
