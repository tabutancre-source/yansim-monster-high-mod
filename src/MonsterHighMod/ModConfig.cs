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
        Off = 2
    }

    public sealed class ModConfig
    {
        public ConfigEntry<KeyCode> ToggleHotkey { get; }
        public ConfigEntry<KeyCode> ReloadHotkey { get; }
        public ConfigEntry<ClawdeenMode> DefaultMode { get; }
        public ConfigEntry<bool> DumpRuntimeDiagnostics { get; }
        public ConfigEntry<bool> EnableLuminanceTintFallback { get; }
        public ConfigEntry<bool> PreferDirectPngTextures { get; }

        // G1 Transform & Hair Settings
        public ConfigEntry<string> G1EarsPosition { get; }
        public ConfigEntry<string> G1EarsRotation { get; }
        public ConfigEntry<string> G1EarsScale { get; }
        public ConfigEntry<int> G1HairstyleId { get; }

        // G3 Transform & Hair Settings
        public ConfigEntry<string> G3EarsPosition { get; }
        public ConfigEntry<string> G3EarsRotation { get; }
        public ConfigEntry<string> G3EarsScale { get; }
        public ConfigEntry<string> G3GlassesPosition { get; }
        public ConfigEntry<string> G3GlassesRotation { get; }
        public ConfigEntry<string> G3GlassesScale { get; }
        public ConfigEntry<int> G3HairstyleId { get; }

        private readonly ConfigFile _config;

        public ModConfig(ConfigFile config)
        {
            _config = config;

            ToggleHotkey = config.Bind(
                "General",
                "ToggleHotkey",
                KeyCode.F9,
                "Hotkey to cycle Clawdeen Wolf modes: G1 -> G3 -> Off -> G1.");

            ReloadHotkey = config.Bind(
                "General",
                "ReloadHotkey",
                KeyCode.F10,
                "Hotkey to reload this config file plus all .png textures and .obj meshes live in-game.");

            DefaultMode = config.Bind(
                "General",
                "DefaultMode",
                ClawdeenMode.G1,
                "Initial active mode when YandereScript initializes (G1, G3, or Off).");

            DumpRuntimeDiagnostics = config.Bind(
                "Diagnostics",
                "DumpRuntimeDiagnostics",
                false,
                "Set to true to write runtime_dump.json and export original UV textures to DumpedUVs/ on first YandereScript load (for troubleshooting).");

            PreferDirectPngTextures = config.Bind(
                "Textures",
                "PreferDirectPngTextures",
                true,
                "If true, apply 1024x1024 PNG files from Assets/G1 and Assets/G3 directly to _MainTex.");

            EnableLuminanceTintFallback = config.Bind(
                "Textures",
                "EnableLuminanceTintFallback",
                true,
                "If a direct PNG texture is missing or PreferDirectPngTextures is false, apply luminance-preserving tinting over Ayano's GPU-read base texture.");

            // G1 Wolf Ears (Head-local space: +Y up, +Z forward, +/-X left/right)
            G1EarsPosition = config.Bind(
                "G1_Transforms",
                "WolfEarsPosition",
                "0.000, 0.115, 0.005",
                "Local position (x, y, z) of WolfEars_G1 relative to YandereScript.Head.");

            G1EarsRotation = config.Bind(
                "G1_Transforms",
                "WolfEarsRotation",
                "0.0, 0.0, 0.0",
                "Local Euler rotation (x, y, z) of WolfEars_G1 relative to YandereScript.Head.");

            G1EarsScale = config.Bind(
                "G1_Transforms",
                "WolfEarsScale",
                "1.000, 1.000, 1.000",
                "Local scale (x, y, z) of WolfEars_G1.");

            G1HairstyleId = config.Bind(
                "G1_Transforms",
                "HairstyleId",
                -1,
                "Optional YandereScript.Hairstyle index override for G1 (-1 keeps Ayano's current hairstyle).");

            // G3 Wolf Ears & Glasses
            G3EarsPosition = config.Bind(
                "G3_Transforms",
                "WolfEarsPosition",
                "0.000, 0.115, 0.005",
                "Local position (x, y, z) of WolfEars_G3 relative to YandereScript.Head.");

            G3EarsRotation = config.Bind(
                "G3_Transforms",
                "WolfEarsRotation",
                "0.0, 0.0, 0.0",
                "Local Euler rotation (x, y, z) of WolfEars_G3 relative to YandereScript.Head.");

            G3EarsScale = config.Bind(
                "G3_Transforms",
                "WolfEarsScale",
                "1.000, 1.000, 1.000",
                "Local scale (x, y, z) of WolfEars_G3.");

            G3GlassesPosition = config.Bind(
                "G3_Transforms",
                "GlassesPosition",
                "0.000, 0.068, 0.072",
                "Local position (x, y, z) of Glasses_G3 relative to YandereScript.Head.");

            G3GlassesRotation = config.Bind(
                "G3_Transforms",
                "GlassesRotation",
                "0.0, 0.0, 0.0",
                "Local Euler rotation (x, y, z) of Glasses_G3 relative to YandereScript.Head.");

            G3GlassesScale = config.Bind(
                "G3_Transforms",
                "GlassesScale",
                "1.000, 1.000, 1.000",
                "Local scale (x, y, z) of Glasses_G3.");

            G3HairstyleId = config.Bind(
                "G3_Transforms",
                "HairstyleId",
                -1,
                "Optional YandereScript.Hairstyle index override for G3 (-1 keeps Ayano's current hairstyle).");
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
