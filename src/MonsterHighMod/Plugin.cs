using System;
using System.IO;
using System.Reflection;
using BepInEx;
using BepInEx.Logging;
using HarmonyLib;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MonsterHighMod
{
    [BepInPlugin(PluginGuid, PluginName, PluginVersion)]
    public sealed class Plugin : BaseUnityPlugin
    {
        public const string PluginGuid = "com.yanmod.clawdeenwolf";
        public const string PluginName = "Monster High Mod (Data-Driven Character Engine)";
        public const string PluginVersion = "2.0.0";

        internal static Plugin Instance { get; private set; }
        internal static ManualLogSource Log { get; private set; }
        internal static ModConfig Settings { get; private set; }
        internal static string PluginRootDir { get; private set; }
        internal static string AssetsRootDir { get; private set; }
        internal static string CharactersRootDir { get; private set; }

        private static Harmony _harmony;
        private static GameObject _controllerHost;
        private static bool _sceneHookRegistered;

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
                CharactersRootDir = Path.Combine(PluginRootDir, "Characters");
                Settings = new ModConfig(Config);

                if (_harmony == null)
                {
                    _harmony = new Harmony(PluginGuid);
                    _harmony.PatchAll(Assembly.GetExecutingAssembly());
                }

                if (!_sceneHookRegistered)
                {
                    SceneManager.sceneLoaded += OnSceneLoaded;
                    _sceneHookRegistered = true;
                }

                EnsureControllerAlive("Plugin.Awake");

                Log.LogInfo($"{PluginName} v{PluginVersion} initialized. CharactersDir={CharactersRootDir}");
            }
            catch (Exception ex)
            {
                Log.LogError($"Failed to initialize {PluginName}: {ex}");
            }
        }

        internal static void EnsureControllerAlive(string reason)
        {
            try
            {
                if (ClawdeenController.Instance != null && _controllerHost != null)
                    return;

                _controllerHost = new GameObject("MonsterHighMod_Controller");
                DontDestroyOnLoad(_controllerHost);
                _controllerHost.AddComponent<ClawdeenController>();
                Log?.LogInfo($"[Plugin] Created MonsterHighMod_Controller ({reason}).");
            }
            catch (Exception ex)
            {
                Log?.LogError($"[Plugin] Failed creating controller ({reason}): {ex}");
            }
        }

        private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            try
            {
                Log?.LogInfo($"[Plugin] Scene loaded: '{scene.name}' (mode={mode})");
                EnsureControllerAlive($"SceneLoaded:{scene.name}");
                ClawdeenController.Instance?.OnSceneLoaded(scene);
            }
            catch (Exception ex)
            {
                Log?.LogError($"[Plugin] OnSceneLoaded error: {ex}");
            }
        }

        private void OnDestroy()
        {
            // Do NOT unpatch Harmony here: on Unity 6, if BepInEx's manager object is ever
            // recreated or torn down during early boot, unpatching would silently kill all hooks.
            Log?.LogWarning("[Plugin] Plugin MonoBehaviour OnDestroy fired (keeping Harmony patches and SceneManager.sceneLoaded active).");
        }
    }
}
