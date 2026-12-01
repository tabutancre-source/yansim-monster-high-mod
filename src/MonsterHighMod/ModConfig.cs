using BepInEx.Configuration;
using UnityEngine;

namespace MonsterHighMod
{
    public sealed class ModConfig
    {
        public ConfigEntry<KeyCode> WheelHotkey { get; }
        public ConfigEntry<KeyCode> FallbackWheelHotkey { get; }
        public ConfigEntry<KeyCode> ReloadHotkey { get; }
        public ConfigEntry<KeyCode> FallbackReloadHotkey { get; }
        public ConfigEntry<KeyCode> HairstyleHotkey { get; }
        public ConfigEntry<KeyCode> FallbackHairstyleHotkey { get; }

        public ConfigEntry<string> DefaultCharacterId { get; }
        public ConfigEntry<float> WheelSlowMoScale { get; }

        public ConfigEntry<bool> DumpRuntimeDiagnostics { get; }
        public ConfigEntry<bool> PreferDirectPngTextures { get; }
        public ConfigEntry<bool> EnableLuminanceTintFallback { get; }

        private readonly ConfigFile _config;

        public ModConfig(ConfigFile config)
        {
            _config = config;

            WheelHotkey = config.Bind(
                "General",
                "WheelHotkey",
                KeyCode.F9,
                "Primary hotkey to open/close the GTA-style Monster High character selection wheel.");

            FallbackWheelHotkey = config.Bind(
                "General",
                "FallbackWheelHotkey",
                KeyCode.PageUp,
                "Laptop-friendly fallback hotkey (no Fn key needed) to open/close the character wheel.");

            ReloadHotkey = config.Bind(
                "General",
                "ReloadHotkey",
                KeyCode.F10,
                "Primary hotkey to live-reload all Characters/*/character.json manifests, PNG textures, and OBJ meshes.");

            FallbackReloadHotkey = config.Bind(
                "General",
                "FallbackReloadHotkey",
                KeyCode.PageDown,
                "Laptop-friendly fallback hotkey (no Fn key needed) to live-reload manifests, PNGs, and OBJs.");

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

            DefaultCharacterId = config.Bind(
                "General",
                "DefaultCharacterId",
                "clawdeen",
                "Character ID (matching Characters/<id>/character.json) applied automatically on startup. Set to 'none' or 'ayano' to start as Vanilla Ayano.");

            WheelSlowMoScale = config.Bind(
                "UI",
                "WheelSlowMoScale",
                0.2f,
                "Time scale while the radial character wheel is open (0.2 = GTA-style slow motion, 1.0 = normal speed).");

            DumpRuntimeDiagnostics = config.Bind(
                "Diagnostics",
                "DumpRuntimeDiagnostics",
                false,
                "Set to true to write runtime_dump.json and export original UV textures to DumpedUVs/ on first YandereScript load.");

            PreferDirectPngTextures = config.Bind(
                "Textures",
                "PreferDirectPngTextures",
                true,
                "If true, apply each character's PNG files directly to _MainTex.");

            EnableLuminanceTintFallback = config.Bind(
                "Textures",
                "EnableLuminanceTintFallback",
                true,
                "If a character PNG is missing, apply luminance-preserving tinting over Ayano's base texture.");
        }

        public void Reload()
        {
            _config.Reload();
        }
    }
}
