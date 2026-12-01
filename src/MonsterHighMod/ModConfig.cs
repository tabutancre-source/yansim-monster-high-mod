using System;
using System.Globalization;
using BepInEx.Configuration;
using UnityEngine;

namespace MonsterHighMod
{
    public enum ClawdeenMode
    {
        G1 = 0,
        G3 = 1,
        DraculauraG1 = 2,
        DraculauraG3 = 3,
        Off = 4
    }

    public sealed class ModConfig
    {
        public ConfigEntry<KeyCode> ToggleHotkey { get; }
        public ConfigEntry<KeyCode> FallbackToggleHotkey { get; }
        public ConfigEntry<KeyCode> ReloadHotkey { get; }
        public ConfigEntry<KeyCode> FallbackReloadHotkey { get; }
        public ConfigEntry<KeyCode> HairstyleHotkey { get; }
        public ConfigEntry<KeyCode> FallbackHairstyleHotkey { get; }
        public ConfigEntry<ClawdeenMode> DefaultMode { get; }
        public ConfigEntry<bool> DumpRuntimeDiagnostics { get; }
        public ConfigEntry<bool> EnableLuminanceTintFallback { get; }
        public ConfigEntry<bool> PreferDirectPngTextures { get; }

        // Clawdeen G1 Transform & Hair Settings
        public ConfigEntry<string> G1EarsPosition { get; }
        public ConfigEntry<string> G1EarsRotation { get; }
        public ConfigEntry<string> G1EarsScale { get; }
        public ConfigEntry<int> G1HairstyleId { get; }

        // Clawdeen G3 Transform & Hair Settings
        public ConfigEntry<string> G3EarsPosition { get; }
        public ConfigEntry<string> G3EarsRotation { get; }
        public ConfigEntry<string> G3EarsScale { get; }
        public ConfigEntry<string> G3GlassesPosition { get; }
        public ConfigEntry<string> G3GlassesRotation { get; }
        public ConfigEntry<string> G3GlassesScale { get; }
        public ConfigEntry<int> G3HairstyleId { get; }

        // Draculaura G1 Transform & Hair Settings
        public ConfigEntry<string> DracG1HeadbandPosition { get; }
        public ConfigEntry<string> DracG1HeadbandRotation { get; }
        public ConfigEntry<string> DracG1HeadbandScale { get; }
        public ConfigEntry<int> DracG1HairstyleId { get; }

        // Draculaura G3 Transform & Hair Settings
        public ConfigEntry<string> DracG3HatPosition { get; }
        public ConfigEntry<string> DracG3HatRotation { get; }
        public ConfigEntry<string> DracG3HatScale { get; }
        public ConfigEntry<string> DracG3HeartGlassesPosition { get; }
        public ConfigEntry<string> DracG3HeartGlassesRotation { get; }
        public ConfigEntry<string> DracG3HeartGlassesScale { get; }
        public ConfigEntry<int> DracG3HairstyleId { get; }

        private readonly ConfigFile _config;

        public ModConfig(ConfigFile config)
        {
            _config = config;

            ToggleHotkey = config.Bind(
                "General",
                "ToggleHotkey",
                KeyCode.F9,
                "Primary hotkey to cycle Monster High modes: Clawdeen G1 -> Clawdeen G3 -> Draculaura G1 -> Draculaura G3 -> Off -> Clawdeen G1.");

            FallbackToggleHotkey = config.Bind(
                "General",
                "FallbackToggleHotkey",
                KeyCode.PageUp,
                "Laptop-friendly fallback hotkey (no Fn key needed) to cycle Monster High modes.");

            ReloadHotkey = config.Bind(
                "General",
                "ReloadHotkey",
                KeyCode.F10,
                "Primary hotkey to reload this config file plus all .png textures and .obj meshes live in-game.");

            FallbackReloadHotkey = config.Bind(
                "General",
                "FallbackReloadHotkey",
                KeyCode.PageDown,
                "Laptop-friendly fallback hotkey (no Fn key needed) to reload config, PNGs, and OBJ meshes.");

            HairstyleHotkey = config.Bind(
                "General",
                "HairstyleHotkey",
                KeyCode.F8,
                "Primary hotkey to cycle through YandereScript.Hairstyles live in-game and re-apply the active character's hair texture.");

            FallbackHairstyleHotkey = config.Bind(
                "General",
                "FallbackHairstyleHotkey",
                KeyCode.Home,
                "Laptop-friendly fallback hotkey (no Fn key needed) to cycle hairstyles live in-game.");

            DefaultMode = config.Bind(
                "General",
                "DefaultMode",
                ClawdeenMode.G1,
                "Initial active mode when YandereScript initializes (G1, G3, DraculauraG1, DraculauraG3, or Off).");

            DumpRuntimeDiagnostics = config.Bind(
                "Diagnostics",
                "DumpRuntimeDiagnostics",
                false,
                "Set to true to write runtime_dump.json and export original UV textures to DumpedUVs/ on first YandereScript load (for troubleshooting).");

            PreferDirectPngTextures = config.Bind(
                "Textures",
                "PreferDirectPngTextures",
                true,
                "If true, apply 1024x1024 PNG files from Assets/{G1,G3,Draculaura_G1,Draculaura_G3} directly to _MainTex.");

            EnableLuminanceTintFallback = config.Bind(
                "Textures",
                "EnableLuminanceTintFallback",
                true,
                "If a direct PNG texture is missing or PreferDirectPngTextures is false, apply luminance-preserving tinting over Ayano's GPU-read base texture.");

            // Clawdeen G1 Wolf Ears (Head-local space: +Y up, +Z forward, +/-X left/right)
            G1EarsPosition = config.Bind(
                "G1_Transforms",
                "WolfEarsPosition",
                "0.000, 0.165, 0.006",
                "Local position (x, y, z) of WolfEars_G1 relative to YandereScript.Head.");

            G1EarsRotation = config.Bind(
                "G1_Transforms",
                "WolfEarsRotation",
                "0.0, 0.0, 0.0",
                "Local Euler rotation (x, y, z) of WolfEars_G1 relative to YandereScript.Head.");

            G1EarsScale = config.Bind(
                "G1_Transforms",
                "WolfEarsScale",
                "1.600, 1.600, 1.600",
                "Local scale (x, y, z) of WolfEars_G1.");

            G1HairstyleId = config.Bind(
                "G1_Transforms",
                "HairstyleId",
                -1,
                "Optional YandereScript.Hairstyle index override for Clawdeen G1 (-1 keeps current hairstyle; press F8 in-game to cycle and find your favorite ID).");

            // Clawdeen G3 Wolf Ears & Glasses
            G3EarsPosition = config.Bind(
                "G3_Transforms",
                "WolfEarsPosition",
                "0.000, 0.165, 0.006",
                "Local position (x, y, z) of WolfEars_G3 relative to YandereScript.Head.");

            G3EarsRotation = config.Bind(
                "G3_Transforms",
                "WolfEarsRotation",
                "0.0, 0.0, 0.0",
                "Local Euler rotation (x, y, z) of WolfEars_G3 relative to YandereScript.Head.");

            G3EarsScale = config.Bind(
                "G3_Transforms",
                "WolfEarsScale",
                "1.600, 1.600, 1.600",
                "Local scale (x, y, z) of WolfEars_G3.");

            G3GlassesPosition = config.Bind(
                "G3_Transforms",
                "GlassesPosition",
                "0.000, 0.068, 0.080",
                "Local position (x, y, z) of Glasses_G3 relative to YandereScript.Head.");

            G3GlassesRotation = config.Bind(
                "G3_Transforms",
                "GlassesRotation",
                "0.0, 0.0, 0.0",
                "Local Euler rotation (x, y, z) of Glasses_G3 relative to YandereScript.Head.");

            G3GlassesScale = config.Bind(
                "G3_Transforms",
                "GlassesScale",
                "1.050, 1.050, 1.050",
                "Local scale (x, y, z) of Glasses_G3.");

            G3HairstyleId = config.Bind(
                "G3_Transforms",
                "HairstyleId",
                -1,
                "Optional YandereScript.Hairstyle index override for Clawdeen G3 (-1 keeps current hairstyle; press F8 in-game to cycle and find your favorite ID).");

            // Draculaura G1 Headband & Hair
            DracG1HeadbandPosition = config.Bind(
                "Draculaura_G1_Transforms",
                "HeadbandPosition",
                "0.000, 0.148, 0.006",
                "Local position (x, y, z) of DraculauraHeadband_G1 relative to YandereScript.Head.");

            DracG1HeadbandRotation = config.Bind(
                "Draculaura_G1_Transforms",
                "HeadbandRotation",
                "0.0, 0.0, 0.0",
                "Local Euler rotation (x, y, z) of DraculauraHeadband_G1 relative to YandereScript.Head.");

            DracG1HeadbandScale = config.Bind(
                "Draculaura_G1_Transforms",
                "HeadbandScale",
                "1.150, 1.150, 1.150",
                "Local scale (x, y, z) of DraculauraHeadband_G1.");

            DracG1HairstyleId = config.Bind(
                "Draculaura_G1_Transforms",
                "HairstyleId",
                -1,
                "Optional YandereScript.Hairstyle index override for Draculaura G1 (-1 keeps current; press F8 in-game to cycle).");

            // Draculaura G3 Mini Beret-Hat, Heart Glasses & Hair
            DracG3HatPosition = config.Bind(
                "Draculaura_G3_Transforms",
                "HatPosition",
                "0.022, 0.172, -0.004",
                "Local position (x, y, z) of DraculauraHat_G3 relative to YandereScript.Head.");

            DracG3HatRotation = config.Bind(
                "Draculaura_G3_Transforms",
                "HatRotation",
                "-6.0, 0.0, -14.0",
                "Local Euler rotation (x, y, z) of DraculauraHat_G3 relative to YandereScript.Head.");

            DracG3HatScale = config.Bind(
                "Draculaura_G3_Transforms",
                "HatScale",
                "1.250, 1.250, 1.250",
                "Local scale (x, y, z) of DraculauraHat_G3.");

            DracG3HeartGlassesPosition = config.Bind(
                "Draculaura_G3_Transforms",
                "HeartGlassesPosition",
                "0.000, 0.068, 0.080",
                "Local position (x, y, z) of DraculauraHeartGlasses_G3 relative to YandereScript.Head.");

            DracG3HeartGlassesRotation = config.Bind(
                "Draculaura_G3_Transforms",
                "HeartGlassesRotation",
                "0.0, 0.0, 0.0",
                "Local Euler rotation (x, y, z) of DraculauraHeartGlasses_G3 relative to YandereScript.Head.");

            DracG3HeartGlassesScale = config.Bind(
                "Draculaura_G3_Transforms",
                "HeartGlassesScale",
                "1.050, 1.050, 1.050",
                "Local scale (x, y, z) of DraculauraHeartGlasses_G3.");

            DracG3HairstyleId = config.Bind(
                "Draculaura_G3_Transforms",
                "HairstyleId",
                -1,
                "Optional YandereScript.Hairstyle index override for Draculaura G3 (-1 keeps current; press F8 in-game to cycle).");
        }

        public void Reload()
        {
            _config.Reload();
        }

        public static Vector3 ParseVector3(string raw, Vector3 fallback)
        {
            if (string.IsNullOrWhiteSpace(raw))
                return fallback;

            string[] parts = raw.Split(new[] { ',', ';', ' ' }, StringSplitOptions.RemoveEmptyEntries);
            if (parts.Length == 1 && float.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out float uniform))
            {
                return new Vector3(uniform, uniform, uniform);
            }

            if (parts.Length >= 3 &&
                float.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out float x) &&
                float.TryParse(parts[1], NumberStyles.Float, CultureInfo.InvariantCulture, out float y) &&
                float.TryParse(parts[2], NumberStyles.Float, CultureInfo.InvariantCulture, out float z))
            {
                return new Vector3(x, y, z);
            }

            return fallback;
        }
    }
}
