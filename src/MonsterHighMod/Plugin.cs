using System;
using System.IO;
using System.Reflection;
using BepInEx;
using BepInEx.Logging;
using HarmonyLib;
using UnityEngine;

namespace MonsterHighMod
{
    [BepInPlugin(PluginGuid, PluginName, PluginVersion)]
    public sealed class Plugin : BaseUnityPlugin
    {
        public const string PluginGuid = "com.yanmod.clawdeenwolf";
        public const string PluginName = "Monster High Mod (Clawdeen & Draculaura G1+G3)";
        public const string PluginVersion = "1.1.0";

        internal static Plugin Instance { get; private set; }
        internal static ManualLogSource Log { get; private set; }
        internal static ModConfig Settings { get; private set; }
        internal static string PluginRootDir { get; private set; }
        internal static string AssetsRootDir { get; private set; }

        private Harmony _harmony;
        private GameObject _controllerHost;

        private void Awake()
        {
            Instance = this;
            Log = Logger;

            try
            {
                string pluginLocation = Info?.Location;
                if (string.IsNullOrEmpty(pluginLocation))
                    pluginLocation = Assembly.GetExecutingAssembly().Location;

                PluginRootDir = !string.IsNullOrEmpty(pluginLocation)
                    ? Path.GetDirectoryName(pluginLocation)
                    : Path.Combine(Paths.PluginPath, "MonsterHighMod");

                AssetsRootDir = Path.Combine(PluginRootDir, "Assets");
                Settings = new ModConfig(Config);

                _harmony = new Harmony(PluginGuid);
                _harmony.PatchAll(Assembly.GetExecutingAssembly());

                CreateControllerHost();

                Log.LogInfo($"{PluginName} v{PluginVersion} initialized. AssetsDir={AssetsRootDir}");
            }
            catch (Exception ex)
            {
                Log.LogError($"Failed to initialize {PluginName}: {ex}");
            }
        }

        private void CreateControllerHost()
        {
            if (_controllerHost != null)
                return;

            _controllerHost = new GameObject("MonsterHighMod_ClawdeenController");
            _controllerHost.hideFlags = HideFlags.HideAndDontSave;
            DontDestroyOnLoad(_controllerHost);
            _controllerHost.AddComponent<ClawdeenController>();
        }

        private void OnDestroy()
        {
            try
            {
                _harmony?.UnpatchSelf();
            }
            catch (Exception ex)
            {
                Log?.LogWarning($"Error unpatching Harmony on destroy: {ex.Message}");
            }
        }
    }
}
