using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MonsterHighMod
{
    public sealed class ClawdeenController : MonoBehaviour
    {
        private const string FallbackHeadPath = "Character/PelvisRoot/Hips/Spine/Spine1/Spine2/Spine3/Neck/Head";
        private const float ToastDurationSeconds = 2.5f;

        private static readonly string[] AllAttachmentNames =
        {
            "WolfEars_G1",
            "WolfEars_G3",
            "Glasses_G3",
            "DraculauraHeadband_G1",
            "DraculauraHat_G3",
            "DraculauraHeartGlasses_G3"
        };

        public static ClawdeenController Instance { get; private set; }

        private sealed class ModeAssetBundle
        {
            public Texture2D Face;
            public Texture2D Uniform;
            public Texture2D Sweater;
            public Texture2D Blazer;
            public Texture2D Gym;
            public Texture2D Swimsuit;
            public Texture2D Nude;
            public Texture2D Skin;
            public Texture2D Hair;
            public Texture2D AccessoryTex;
            public Texture2D GlassesTex;

            public void DestroyAll()
            {
                DestroyTex(ref Face);
                DestroyTex(ref Uniform);
                DestroyTex(ref Sweater);
                DestroyTex(ref Blazer);
                DestroyTex(ref Gym);
                DestroyTex(ref Swimsuit);
                DestroyTex(ref Nude);
                DestroyTex(ref Skin);
                DestroyTex(ref Hair);
                DestroyTex(ref AccessoryTex);
                DestroyTex(ref GlassesTex);
            }

            private static void DestroyTex(ref Texture2D tex)
            {
                if (tex != null)
                {
                    UnityEngine.Object.Destroy(tex);
                    tex = null;
                }
            }
        }

        private enum SlotKind
        {
            Uniform,
            Face,
            Skin
        }

        private ClawdeenMode _currentMode = ClawdeenMode.G1;
        private YandereScript _activeYandere;

        private readonly ModeAssetBundle _g1Assets = new ModeAssetBundle();
        private readonly ModeAssetBundle _g3Assets = new ModeAssetBundle();
        private readonly ModeAssetBundle _dracG1Assets = new ModeAssetBundle();
        private readonly ModeAssetBundle _dracG3Assets = new ModeAssetBundle();

        private ObjMeshResult _earsG1Mesh;
        private ObjMeshResult _earsG3Mesh;
        private ObjMeshResult _glassesG3Mesh;
        private ObjMeshResult _dracHeadbandG1Mesh;
        private ObjMeshResult _dracHatG3Mesh;
        private ObjMeshResult _dracHeartGlassesG3Mesh;

        private GameObject _earsG1Obj;
        private GameObject _earsG3Obj;
        private GameObject _glassesG3Obj;
        private GameObject _dracHeadbandG1Obj;
        private GameObject _dracHatG3Obj;
        private GameObject _dracHeartGlassesG3Obj;

        // Cached original textures from Ayano so Off restores cleanly
        private Texture[] _originalBodyTextures;
        private string[] _originalBodyTextureNames;
        private string[] _originalBodyMaterialNames;
        private Texture[] _expectedBodyTextures;

        private readonly Dictionary<Renderer, Texture[]> _originalHairTextures = new Dictionary<Renderer, Texture[]>();
        private readonly Dictionary<string, Texture2D> _tintCache = new Dictionary<string, Texture2D>();

        // State tracking for zero-GC LateUpdate checks
        private int _lastSchoolwear = int.MinValue;
        private int _lastHairstyle = int.MinValue;
        private int _lastMaterialCount = -1;
        private int _originalHairstyleBeforeMod = -1;
        private float _nextYandereScanTime;

        // OnGUI toast state
        private string _toastText;
        private float _toastUntilRealtime;
        private GUIStyle _toastStyle;
        private Texture2D _toastBgTex;

        private void Awake()
        {
            Instance = this;
            if (Plugin.Settings != null)
            {
                _currentMode = Plugin.Settings.DefaultMode.Value;
            }
            SceneManager.sceneUnloaded += OnSceneUnloaded;
            LoadAllAssets();
        }

        private void Start()
        {
            string toggleKeys = Plugin.Settings != null
                ? $"{Plugin.Settings.ToggleHotkey.Value}/{Plugin.Settings.FallbackToggleHotkey.Value}"
                : "F9/PageUp";
            string reloadKeys = Plugin.Settings != null
                ? $"{Plugin.Settings.ReloadHotkey.Value}/{Plugin.Settings.FallbackReloadHotkey.Value}"
                : "F10/PageDown";
            string hairKeys = Plugin.Settings != null
                ? $"{Plugin.Settings.HairstyleHotkey.Value}/{Plugin.Settings.FallbackHairstyleHotkey.Value}"
                : "F8/Home";
            Plugin.Log?.LogInfo($"[ClawdeenController] Alive (Start fired). DefaultMode={_currentMode}, Cycle={toggleKeys}, Reload={reloadKeys}, Hair={hairKeys}");
            TryFindAndBindYandere("Controller.Start");
        }

        public void OnSceneLoaded(Scene scene)
        {
            _nextYandereScanTime = Time.unscaledTime + 0.5f;
            TryFindAndBindYandere($"SceneLoaded:{scene.name}");
        }

        private void TryFindAndBindYandere(string source)
        {
            try
            {
                if (_activeYandere != null)
                    return;

                YandereScript found = FindFirstObjectByType<YandereScript>();
                if (found != null)
                {
                    Plugin.Log?.LogInfo($"[ClawdeenController] Fallback scan ({source}) located YandereScript on '{found.gameObject.name}'.");
                    OnYandereStart(found, source);
                }
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[ClawdeenController] Fallback scan ({source}) error: {ex.Message}");
            }
        }

        private void OnDestroy()
        {
            SceneManager.sceneUnloaded -= OnSceneUnloaded;
            CleanupAttachments();
            DestroyLoadedMeshes();
            _g1Assets.DestroyAll();
            _g3Assets.DestroyAll();
            _dracG1Assets.DestroyAll();
            _dracG3Assets.DestroyAll();
            ClearTintCache();
            if (_toastBgTex != null)
            {
                Destroy(_toastBgTex);
                _toastBgTex = null;
            }
        }

        private void OnSceneUnloaded(Scene scene)
        {
            try
            {
                if (_activeYandere == null)
                {
                    ResetYandereCache();
                    CleanupAttachments();
                }
                else
                {
                    PruneDestroyedHairRenderers();
                }
            }
            catch (Exception)
            {
                // Ignore errors during scene teardown
            }
        }

        private void ResetYandereCache()
        {
            _originalBodyTextures = null;
            _originalBodyTextureNames = null;
            _originalBodyMaterialNames = null;
            _expectedBodyTextures = null;
            _originalHairTextures.Clear();
            _lastSchoolwear = int.MinValue;
            _lastHairstyle = int.MinValue;
            _lastMaterialCount = -1;
        }

        private void PruneDestroyedHairRenderers()
        {
            if (_originalHairTextures.Count == 0)
                return;

            List<Renderer> stale = null;
            foreach (KeyValuePair<Renderer, Texture[]> kv in _originalHairTextures)
            {
                if (kv.Key == null)
                {
                    if (stale == null)
                        stale = new List<Renderer>(4);
                    stale.Add(kv.Key);
                }
            }

            if (stale != null)
            {
                for (int i = 0; i < stale.Count; i++)
                {
                    _originalHairTextures.Remove(stale[i]);
                }
            }
        }

        private void Update()
        {
            if (Plugin.Settings == null)
                return;

            try
            {
                // Lightweight 1-second periodic fallback scan when YandereScript is not yet bound
                if (_activeYandere == null && Time.unscaledTime >= _nextYandereScanTime)
                {
                    _nextYandereScanTime = Time.unscaledTime + 1.0f;
                    TryFindAndBindYandere("PeriodicScan");
                }

                KeyCode primaryToggle = Plugin.Settings.ToggleHotkey.Value;
                KeyCode fallbackToggle = Plugin.Settings.FallbackToggleHotkey.Value;
                KeyCode primaryReload = Plugin.Settings.ReloadHotkey.Value;
                KeyCode fallbackReload = Plugin.Settings.FallbackReloadHotkey.Value;
                KeyCode primaryHair = Plugin.Settings.HairstyleHotkey.Value;
                KeyCode fallbackHair = Plugin.Settings.FallbackHairstyleHotkey.Value;

                if (Input.GetKeyDown(primaryToggle))
                {
                    Plugin.Log?.LogInfo($"[ClawdeenController] Hotkey pressed: {primaryToggle}");
                    CycleMode();
                }
                else if (fallbackToggle != KeyCode.None && fallbackToggle != primaryToggle && Input.GetKeyDown(fallbackToggle))
                {
                    Plugin.Log?.LogInfo($"[ClawdeenController] Hotkey pressed: {fallbackToggle}");
                    CycleMode();
                }
                else if (Input.GetKeyDown(primaryReload))
                {
                    Plugin.Log?.LogInfo($"[ClawdeenController] Hotkey pressed: {primaryReload}");
                    ReloadConfigAndAssets();
                }
                else if (fallbackReload != KeyCode.None && fallbackReload != primaryReload && Input.GetKeyDown(fallbackReload))
                {
                    Plugin.Log?.LogInfo($"[ClawdeenController] Hotkey pressed: {fallbackReload}");
                    ReloadConfigAndAssets();
                }
                else if (Input.GetKeyDown(primaryHair))
                {
                    Plugin.Log?.LogInfo($"[ClawdeenController] Hotkey pressed: {primaryHair}");
                    CycleHairstyle();
                }
                else if (fallbackHair != KeyCode.None && fallbackHair != primaryHair && Input.GetKeyDown(fallbackHair))
                {
                    Plugin.Log?.LogInfo($"[ClawdeenController] Hotkey pressed: {fallbackHair}");
                    CycleHairstyle();
                }
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[ClawdeenController] Update input check error: {ex.Message}");
            }
        }

        private void LateUpdate()
        {
            if (_activeYandere == null)
                return;

            // Zero-GC state check to catch shower/towel/cutscene texture resets
            try
            {
                if (!_activeYandere.gameObject.activeInHierarchy)
                    return;

                if (_currentMode == ClawdeenMode.Off)
                    return;

                bool needsReapply = false;

                if (IsActiveAttachmentMissing())
                {
                    EnsureAttachmentsBuilt(_activeYandere);
                }

                if (_activeYandere.Schoolwear != _lastSchoolwear)
                {
                    _lastSchoolwear = _activeYandere.Schoolwear;
                    CaptureBodyBaseline(_activeYandere, forceRefresh: true);
                    needsReapply = true;
                }
                else if (_activeYandere.Hairstyle != _lastHairstyle)
                {
                    _lastHairstyle = _activeYandere.Hairstyle;
                    needsReapply = true;
                }
                else if (_activeYandere.MyRenderer != null)
                {
                    Material[] mats = _activeYandere.MyRenderer.sharedMaterials;
                    if (mats != null)
                    {
                        if (mats.Length != _lastMaterialCount)
                        {
                            CaptureBodyBaseline(_activeYandere, forceRefresh: true);
                            needsReapply = true;
                        }
                        else if (_expectedBodyTextures != null)
                        {
                            int len = Math.Min(mats.Length, _expectedBodyTextures.Length);
                            for (int i = 0; i < len; i++)
                            {
                                Material mat = mats[i];
                                Texture expected = _expectedBodyTextures[i];
                                if (mat != null && expected != null && mat.mainTexture != expected)
                                {
                                    // Game swapped _MainTex (e.g. shower/towel/cutscene) -> update baseline & reapply
                                    if (!IsModTexture(mat.mainTexture) &&
                                        _originalBodyTextures != null && i < _originalBodyTextures.Length &&
                                        _originalBodyTextureNames != null && i < _originalBodyTextureNames.Length)
                                    {
                                        _originalBodyTextures[i] = mat.mainTexture;
                                        _originalBodyTextureNames[i] = mat.mainTexture != null ? mat.mainTexture.name : string.Empty;
                                    }
                                    needsReapply = true;
                                    break;
                                }
                            }
                        }
                    }
                }

                if (needsReapply)
                {
                    ApplyCurrentModeToYandere(_activeYandere);
                }
            }
            catch (Exception)
            {
                // Suppress per-frame log spam if scene is tearing down
            }
        }

        private bool IsActiveAttachmentMissing()
        {
            return _currentMode switch
            {
                ClawdeenMode.G1 => _earsG1Obj == null && _earsG1Mesh != null,
                ClawdeenMode.G3 => (_earsG3Obj == null && _earsG3Mesh != null) ||
                                   (_glassesG3Obj == null && _glassesG3Mesh != null),
                ClawdeenMode.DraculauraG1 => _dracHeadbandG1Obj == null && _dracHeadbandG1Mesh != null,
                ClawdeenMode.DraculauraG3 => (_dracHatG3Obj == null && _dracHatG3Mesh != null) ||
                                             (_dracHeartGlassesG3Obj == null && _dracHeartGlassesG3Mesh != null),
                _ => false
            };
        }

        public void OnYandereStart(YandereScript yandere, string source = "Harmony.Start")
        {
            if (yandere == null)
                return;

            bool isNewInstance = _activeYandere != yandere;
            _activeYandere = yandere;

            if (isNewInstance)
            {
                ResetYandereCache();
                _originalHairstyleBeforeMod = yandere.Hairstyle;
                CleanupAttachments();
            }

            RuntimeDumper.TryDumpOnce(yandere);
            CaptureBodyBaseline(yandere, forceRefresh: isNewInstance);
            EnsureAttachmentsBuilt(yandere);
            if (_currentMode != ClawdeenMode.Off)
            {
                ApplyHairstyleOverride(yandere);
            }
            ApplyCurrentModeToYandere(yandere);

            if (isNewInstance)
            {
                int matCount = yandere.MyRenderer != null && yandere.MyRenderer.sharedMaterials != null
                    ? yandere.MyRenderer.sharedMaterials.Length
                    : 0;
                bool headFound = ResolveHeadTransform(yandere) != null;
                int spawnedCount = CountSpawnedAttachments();
                Plugin.Log?.LogInfo(
                    $"[ClawdeenController] Bound & applied mode '{_currentMode}' via {source} " +
                    $"(MyRenderer mats={matCount}, HeadFound={headFound}, AttachmentsSpawned={spawnedCount}, Schoolwear={yandere.Schoolwear}).");
            }
        }

        private int CountSpawnedAttachments()
        {
            int count = 0;
            if (_earsG1Obj != null) count++;
            if (_earsG3Obj != null) count++;
            if (_glassesG3Obj != null) count++;
            if (_dracHeadbandG1Obj != null) count++;
            if (_dracHatG3Obj != null) count++;
            if (_dracHeartGlassesG3Obj != null) count++;
            return count;
        }

        public void OnYandereSchoolwearChanged(YandereScript yandere)
        {
            if (yandere == null)
                return;

            _activeYandere = yandere;
            _lastSchoolwear = yandere.Schoolwear;
            CaptureBodyBaseline(yandere, forceRefresh: true);
            ApplyCurrentModeToYandere(yandere);
        }

        public void OnYandereHairUpdated(YandereScript yandere)
        {
            if (yandere == null)
                return;

            _activeYandere = yandere;
            _lastHairstyle = yandere.Hairstyle;
            ApplyHairTextures(yandere);
        }

        public void CycleMode()
        {
            _currentMode = _currentMode switch
            {
                ClawdeenMode.G1 => ClawdeenMode.G3,
                ClawdeenMode.G3 => ClawdeenMode.DraculauraG1,
                ClawdeenMode.DraculauraG1 => ClawdeenMode.DraculauraG3,
                ClawdeenMode.DraculauraG3 => ClawdeenMode.Off,
                _ => ClawdeenMode.G1
            };

            if (_activeYandere != null)
            {
                EnsureAttachmentsBuilt(_activeYandere);
                ApplyHairstyleOverride(_activeYandere);
                ApplyCurrentModeToYandere(_activeYandere);
            }

            string label = GetModeDisplayName(_currentMode);
            string keys = Plugin.Settings != null
                ? $"{Plugin.Settings.ToggleHotkey.Value}/{Plugin.Settings.FallbackToggleHotkey.Value}"
                : "F9/PageUp";
            string msg = $"[Monster High Mod] Active: {label} — Press {keys} to switch";
            ShowToast(msg);
            Plugin.Log?.LogInfo(msg);
        }

        private static string GetModeDisplayName(ClawdeenMode mode)
        {
            return mode switch
            {
                ClawdeenMode.G1 => "Clawdeen Wolf G1 (Classic 2010)",
                ClawdeenMode.G3 => "Clawdeen Wolf G3 (Modern Reboot)",
                ClawdeenMode.DraculauraG1 => "Draculaura G1 (Classic 2010)",
                ClawdeenMode.DraculauraG3 => "Draculaura G3 (Modern Reboot)",
                _ => "Vanilla Ayano (Mod Off)"
            };
        }

        public void CycleHairstyle()
        {
            try
            {
                if (_activeYandere == null)
                {
                    TryFindAndBindYandere("CycleHairstyle");
                }

                if (_activeYandere == null || _activeYandere.Hairstyles == null || _activeYandere.Hairstyles.Length == 0)
                {
                    ShowToast("[MonsterHighMod] Hairstyles unavailable");
                    return;
                }

                int total = _activeYandere.Hairstyles.Length;
                int start = _activeYandere.Hairstyle;
                if (start < 0 || start >= total)
                    start = 0;

                int next = (start + 1) % total;
                for (int step = 0; step < total; step++)
                {
                    int candidate = (start + 1 + step) % total;
                    if (_activeYandere.Hairstyles[candidate] != null)
                    {
                        next = candidate;
                        break;
                    }
                }

                _activeYandere.Hairstyle = next;
                _activeYandere.UpdateHair();
                _lastHairstyle = _activeYandere.Hairstyle;
                ApplyHairTextures(_activeYandere);

                string hairName = _activeYandere.Hairstyles[next] != null
                    ? _activeYandere.Hairstyles[next].name
                    : "None";
                string msg = $"[MonsterHighMod] Hairstyle ID: {next} / {total}";
                ShowToast(msg);
                Plugin.Log?.LogInfo($"{msg} (Object='{hairName}')");
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[ClawdeenController] CycleHairstyle failed: {ex.Message}");
                ShowToast("[MonsterHighMod] Hairstyle switch failed");
            }
        }

        public void ReloadConfigAndAssets()
        {
            try
            {
                Plugin.Settings.Reload();
                LoadAllAssets();
                ClearTintCache();

                if (_activeYandere != null)
                {
                    CleanupAttachments();
                    EnsureAttachmentsBuilt(_activeYandere);
                    ApplyHairstyleOverride(_activeYandere);
                    ApplyCurrentModeToYandere(_activeYandere);
                }

                string msg = "[Monster High Mod] Reloaded config, PNG textures, and OBJ meshes!";
                ShowToast(msg);
                Plugin.Log?.LogInfo(msg);
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[ClawdeenController] Reload failed: {ex}");
                ShowToast("[Monster High Mod] Reload failed — check BepInEx/LogOutput.log");
            }
        }

        private void LoadAllAssets()
        {
            string assetsRoot = Plugin.AssetsRootDir;
            if (string.IsNullOrEmpty(assetsRoot))
                return;

            LoadModeBundle(_g1Assets, Path.Combine(assetsRoot, "G1"));
            LoadModeBundle(_g3Assets, Path.Combine(assetsRoot, "G3"));
            LoadModeBundle(_dracG1Assets, Path.Combine(assetsRoot, "Draculaura_G1"));
            LoadModeBundle(_dracG3Assets, Path.Combine(assetsRoot, "Draculaura_G3"));

            string meshesDir = Path.Combine(assetsRoot, "Meshes");
            DestroyLoadedMeshes();
            _earsG1Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "wolf_ears_g1.obj"));
            _earsG3Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "wolf_ears_g3.obj"));
            _glassesG3Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "glasses_g3.obj"));
            _dracHeadbandG1Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "draculaura_headband_g1.obj"));
            _dracHatG3Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "draculaura_hat_g3.obj"));
            _dracHeartGlassesG3Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "heart_glasses_g3.obj"));
        }

        private void DestroyLoadedMeshes()
        {
            DestroyMeshResult(ref _earsG1Mesh);
            DestroyMeshResult(ref _earsG3Mesh);
            DestroyMeshResult(ref _glassesG3Mesh);
            DestroyMeshResult(ref _dracHeadbandG1Mesh);
            DestroyMeshResult(ref _dracHatG3Mesh);
            DestroyMeshResult(ref _dracHeartGlassesG3Mesh);
        }

        private static void DestroyMeshResult(ref ObjMeshResult result)
        {
            if (result != null)
            {
                if (result.Mesh != null)
                {
                    UnityEngine.Object.Destroy(result.Mesh);
                    result.Mesh = null;
                }
                result = null;
            }
        }

        private void LoadModeBundle(ModeAssetBundle bundle, string dir)
        {
            bundle.DestroyAll();
            if (!Directory.Exists(dir))
            {
                Plugin.Log?.LogWarning($"[ClawdeenController] Asset directory missing: {dir}");
                return;
            }

            bundle.Face = LoadPng(Path.Combine(dir, "face.png"));
            bundle.Uniform = LoadPng(Path.Combine(dir, "uniform.png"));
            bundle.Sweater = LoadPng(Path.Combine(dir, "sweater.png"));
            bundle.Blazer = LoadPng(Path.Combine(dir, "blazer.png"));
            bundle.Gym = LoadPng(Path.Combine(dir, "gym.png"));
            bundle.Swimsuit = LoadPng(Path.Combine(dir, "swimsuit.png"));
            bundle.Nude = LoadPng(Path.Combine(dir, "nude.png"));
            bundle.Skin = LoadPng(Path.Combine(dir, "skin.png"));
            bundle.Hair = LoadPng(Path.Combine(dir, "hair.png"));

            // Draculaura uses accessory_tex.png; Clawdeen uses ears_tex.png
            bundle.AccessoryTex = LoadPng(Path.Combine(dir, "accessory_tex.png"))
                ?? LoadPng(Path.Combine(dir, "ears_tex.png"));
            bundle.GlassesTex = LoadPng(Path.Combine(dir, "glasses_tex.png"));
        }

        private static Texture2D LoadPng(string filePath)
        {
            if (!File.Exists(filePath))
                return null;

            try
            {
                byte[] bytes = File.ReadAllBytes(filePath);
                var tex = new Texture2D(2, 2, TextureFormat.RGBA32, true);
                if (ImageConversion.LoadImage(tex, bytes, markNonReadable: false))
                {
                    tex.name = "MonsterHighMod_" + Path.GetFileNameWithoutExtension(filePath);
                    tex.wrapMode = TextureWrapMode.Clamp;
                    tex.filterMode = FilterMode.Bilinear;
                    return tex;
                }
                UnityEngine.Object.Destroy(tex);
                return null;
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[ClawdeenController] Failed to load PNG '{filePath}': {ex.Message}");
                return null;
            }
        }

        private ModeAssetBundle GetActiveBundle()
        {
            return _currentMode switch
            {
                ClawdeenMode.G1 => _g1Assets,
                ClawdeenMode.G3 => _g3Assets,
                ClawdeenMode.DraculauraG1 => _dracG1Assets,
                ClawdeenMode.DraculauraG3 => _dracG3Assets,
                _ => null
            };
        }

        private void CaptureBodyBaseline(YandereScript yandere, bool forceRefresh)
        {
            if (yandere == null || yandere.MyRenderer == null)
                return;

            Material[] mats = yandere.MyRenderer.materials;
            if (mats == null)
                return;

            _lastMaterialCount = mats.Length;
            _lastSchoolwear = yandere.Schoolwear;
            _lastHairstyle = yandere.Hairstyle;

            if (!forceRefresh && _originalBodyTextures != null && _originalBodyTextures.Length == mats.Length)
                return;

            Texture[] prevOriginals = _originalBodyTextures;
            string[] prevTexNames = _originalBodyTextureNames;

            _originalBodyTextures = new Texture[mats.Length];
            _originalBodyTextureNames = new string[mats.Length];
            _originalBodyMaterialNames = new string[mats.Length];
            _expectedBodyTextures = new Texture[mats.Length];

            for (int i = 0; i < mats.Length; i++)
            {
                Material mat = mats[i];
                if (mat == null)
                    continue;

                _originalBodyMaterialNames[i] = mat.name ?? string.Empty;
                Texture current = mat.mainTexture;

                if (current != null && !IsModTexture(current))
                {
                    _originalBodyTextures[i] = current;
                    _originalBodyTextureNames[i] = current.name ?? string.Empty;
                }
                else if (prevOriginals != null && i < prevOriginals.Length)
                {
                    _originalBodyTextures[i] = prevOriginals[i];
                    _originalBodyTextureNames[i] = prevTexNames != null && i < prevTexNames.Length ? prevTexNames[i] : string.Empty;
                }
            }
        }

        private void ApplyCurrentModeToYandere(YandereScript yandere)
        {
            if (yandere == null)
                return;

            ApplyBodyTextures(yandere);
            ApplyHairTextures(yandere);
            UpdateAttachmentVisibilityAndTransforms(yandere);
        }

        private void ApplyBodyTextures(YandereScript yandere)
        {
            if (yandere.MyRenderer == null)
                return;

            Material[] mats = yandere.MyRenderer.materials;
            if (mats == null || _originalBodyTextures == null)
                return;

            if (_currentMode == ClawdeenMode.Off)
            {
                int len = Math.Min(mats.Length, _originalBodyTextures.Length);
                for (int i = 0; i < len; i++)
                {
                    if (mats[i] != null && _originalBodyTextures[i] != null)
                    {
                        // Only restore _MainTex; preserve _OverlayTex and _BlendAmount!
                        mats[i].mainTexture = _originalBodyTextures[i];
                    }
                    if (_expectedBodyTextures != null && i < _expectedBodyTextures.Length)
                        _expectedBodyTextures[i] = _originalBodyTextures[i];
                }
                return;
            }

            ModeAssetBundle bundle = GetActiveBundle();
            if (bundle == null)
                return;

            bool preferDirect = Plugin.Settings == null || Plugin.Settings.PreferDirectPngTextures.Value;
            bool allowTintFallback = Plugin.Settings == null || Plugin.Settings.EnableLuminanceTintFallback.Value;

            for (int i = 0; i < mats.Length; i++)
            {
                Material mat = mats[i];
                if (mat == null)
                    continue;

                string matName = i < _originalBodyMaterialNames.Length ? _originalBodyMaterialNames[i] : (mat.name ?? string.Empty);
                string texName = i < _originalBodyTextureNames.Length ? _originalBodyTextureNames[i] : string.Empty;
                Texture origTex = i < _originalBodyTextures.Length ? _originalBodyTextures[i] : null;

                SlotKind kind = ClassifySlot(matName, texName, i, yandere.Schoolwear);
                Texture targetTex = null;

                if (preferDirect)
                {
                    targetTex = ResolveBundleTexture(bundle, kind, yandere.Schoolwear, matName, texName);
                }

                if (targetTex == null && allowTintFallback && origTex != null)
                {
                    targetTex = GetOrCreateLuminanceTintedTexture(origTex, kind, _currentMode);
                }

                if (targetTex != null)
                {
                    // CRITICAL: Only swap _MainTex; NEVER touch _OverlayTex, _BlendAmount, or shader!
                    mat.mainTexture = targetTex;
                    if (_expectedBodyTextures != null && i < _expectedBodyTextures.Length)
                        _expectedBodyTextures[i] = targetTex;
                }
            }
        }

        private static SlotKind ClassifySlot(string matName, string texName, int slotIndex, int schoolwear)
        {
            string combined = ((matName ?? string.Empty) + " " + (texName ?? string.Empty)).ToLowerInvariant();

            if (combined.Contains("face") || combined.Contains("eye") || combined.Contains("head"))
                return SlotKind.Face;

            if (combined.Contains("nude") || combined.Contains("skin") || combined.Contains("body") || combined.Contains("towel"))
                return SlotKind.Skin;

            if (schoolwear == 0)
                return SlotKind.Skin;

            // Fallback heuristic if material/texture names are generic (YanSim standard: slot 2 is often Face)
            if (slotIndex == 2 && string.IsNullOrEmpty(texName))
                return SlotKind.Face;

            return SlotKind.Uniform;
        }

        private static Texture2D ResolveBundleTexture(
            ModeAssetBundle bundle,
            SlotKind kind,
            int schoolwear,
            string matName,
            string texName)
        {
            string combined = ((matName ?? string.Empty) + " " + (texName ?? string.Empty)).ToLowerInvariant();

            switch (kind)
            {
                case SlotKind.Face:
                    return bundle.Face;

                case SlotKind.Skin:
                    return bundle.Nude != null ? bundle.Nude : bundle.Skin;

                case SlotKind.Uniform:
                default:
                    if (combined.Contains("swim"))
                        return bundle.Swimsuit ?? bundle.Uniform;
                    if (combined.Contains("gym"))
                        return bundle.Gym ?? bundle.Uniform;
                    if (combined.Contains("sweater") || combined.Contains("cardigan"))
                        return bundle.Sweater ?? bundle.Uniform;
                    if (combined.Contains("blazer"))
                        return bundle.Blazer ?? bundle.Uniform;
                    if (combined.Contains("nude") || combined.Contains("towel"))
                        return bundle.Nude ?? bundle.Skin ?? bundle.Uniform;

                    return schoolwear switch
                    {
                        0 => bundle.Nude ?? bundle.Skin ?? bundle.Uniform,
                        2 => bundle.Swimsuit ?? bundle.Uniform,
                        3 => bundle.Gym ?? bundle.Uniform,
                        4 => bundle.Sweater ?? bundle.Uniform,
                        5 => bundle.Blazer ?? bundle.Uniform,
                        _ => bundle.Uniform
                    };
            }
        }

        private Texture2D GetOrCreateLuminanceTintedTexture(Texture origTex, SlotKind kind, ClawdeenMode mode)
        {
            string key = $"{mode}_{kind}_{origTex.GetInstanceID()}";
            if (_tintCache.TryGetValue(key, out Texture2D cached) && cached != null)
                return cached;

            Texture2D readable = RuntimeDumper.CopyTextureReadable(origTex);
            if (readable == null)
                return null;

            Color skinTint = GetModeTint(mode, SlotKind.Skin);
            Color garmentTint = GetModeTint(mode, kind);
            Color32[] pixels = readable.GetPixels32();
            for (int i = 0; i < pixels.Length; i++)
            {
                Color32 p = pixels[i];
                float r = p.r / 255f;
                float g = p.g / 255f;
                float b = p.b / 255f;
                float lum = 0.299f * r + 0.587f * g + 0.114f * b;

                bool isPeachSkin = (r > 0.55f && g > 0.35f && b > 0.25f && r > g && g >= b && (r - b) > 0.06f && (r - b) < 0.42f);
                Color tint = (kind == SlotKind.Face || kind == SlotKind.Skin || isPeachSkin) ? skinTint : garmentTint;
                float boost = Mathf.Clamp01(0.28f + lum * 0.92f);

                pixels[i] = new Color32(
                    (byte)Mathf.Clamp(Mathf.RoundToInt(tint.r * boost * 255f), 0, 255),
                    (byte)Mathf.Clamp(Mathf.RoundToInt(tint.g * boost * 255f), 0, 255),
                    (byte)Mathf.Clamp(Mathf.RoundToInt(tint.b * boost * 255f), 0, 255),
                    p.a);
            }

            readable.SetPixels32(pixels);
            readable.Apply(true, false);
            readable.name = "MonsterHighMod_Tint_" + key;
            _tintCache[key] = readable;
            return readable;
        }

        private static Color GetModeTint(ClawdeenMode mode, SlotKind kind)
        {
            return mode switch
            {
                ClawdeenMode.G1 => kind switch
                {
                    SlotKind.Face => new Color(0.55f, 0.29f, 0.18f),
                    SlotKind.Skin => new Color(0.54f, 0.28f, 0.17f),
                    _ => new Color(0.42f, 0.20f, 0.52f)
                },
                ClawdeenMode.G3 => kind switch
                {
                    SlotKind.Face => new Color(0.80f, 0.49f, 0.26f),
                    SlotKind.Skin => new Color(0.79f, 0.48f, 0.25f),
                    _ => new Color(0.64f, 0.54f, 0.75f)
                },
                ClawdeenMode.DraculauraG1 => kind switch
                {
                    SlotKind.Face => new Color(0.96f, 0.80f, 0.86f),
                    SlotKind.Skin => new Color(0.95f, 0.79f, 0.85f),
                    _ => new Color(0.90f, 0.18f, 0.50f)
                },
                ClawdeenMode.DraculauraG3 => kind switch
                {
                    SlotKind.Face => new Color(0.97f, 0.82f, 0.88f),
                    SlotKind.Skin => new Color(0.96f, 0.81f, 0.87f),
                    _ => new Color(0.85f, 0.24f, 0.56f)
                },
                _ => Color.white
            };
        }

        private void ApplyHairTextures(YandereScript yandere)
        {
            if (yandere == null)
                return;

            var hairRenderers = new List<Renderer>(8);
            AddIfNotNull(hairRenderers, yandere.PonytailRenderer);
            AddIfNotNull(hairRenderers, yandere.LongHairRenderer);
            AddIfNotNull(hairRenderers, yandere.NoPonyRenderer);
            AddIfNotNull(hairRenderers, yandere.LooseRenderer);

            if (yandere.Hairstyles != null && yandere.Hairstyle >= 0 && yandere.Hairstyle < yandere.Hairstyles.Length)
            {
                GameObject activeHair = yandere.Hairstyles[yandere.Hairstyle];
                if (activeHair != null)
                {
                    Renderer[] childRenderers = activeHair.GetComponentsInChildren<Renderer>(true);
                    for (int i = 0; i < childRenderers.Length; i++)
                    {
                        AddIfNotNull(hairRenderers, childRenderers[i]);
                    }
                }
            }

            ModeAssetBundle bundle = GetActiveBundle();
            Texture2D targetHair = bundle != null ? bundle.Hair : null;

            for (int r = 0; r < hairRenderers.Count; r++)
            {
                Renderer ren = hairRenderers[r];
                Material[] mats = ren.materials;
                if (mats == null || mats.Length == 0)
                    continue;

                if (!_originalHairTextures.TryGetValue(ren, out Texture[] origs) || origs.Length != mats.Length)
                {
                    origs = new Texture[mats.Length];
                    for (int i = 0; i < mats.Length; i++)
                    {
                        if (mats[i] != null && !IsModTexture(mats[i].mainTexture))
                            origs[i] = mats[i].mainTexture;
                    }
                    _originalHairTextures[ren] = origs;
                }

                for (int i = 0; i < mats.Length; i++)
                {
                    if (mats[i] == null)
                        continue;

                    if (_currentMode == ClawdeenMode.Off)
                    {
                        if (origs[i] != null)
                            mats[i].mainTexture = origs[i];
                    }
                    else if (targetHair != null)
                    {
                        mats[i].mainTexture = targetHair;
                    }
                }
            }
        }

        private void ApplyHairstyleOverride(YandereScript yandere)
        {
            if (yandere == null || Plugin.Settings == null || yandere.Hairstyles == null)
                return;

            int desired = _currentMode switch
            {
                ClawdeenMode.G1 => Plugin.Settings.G1HairstyleId.Value,
                ClawdeenMode.G3 => Plugin.Settings.G3HairstyleId.Value,
                ClawdeenMode.DraculauraG1 => Plugin.Settings.DracG1HairstyleId.Value,
                ClawdeenMode.DraculauraG3 => Plugin.Settings.DracG3HairstyleId.Value,
                _ => _originalHairstyleBeforeMod
            };

            if (desired >= 0 && desired < yandere.Hairstyles.Length && yandere.Hairstyle != desired)
            {
                yandere.Hairstyle = desired;
                yandere.UpdateHair();
            }
        }

        private void EnsureAttachmentsBuilt(YandereScript yandere)
        {
            Transform head = ResolveHeadTransform(yandere);
            if (head == null)
            {
                Plugin.Log?.LogWarning("[ClawdeenController] Could not locate YandereScript.Head transform.");
                return;
            }

            Shader baseShader = ResolveAccessoryShader(yandere);

            // Detach/destroy any stale references parented to a previous scene's Head
            if (_earsG1Obj != null && _earsG1Obj.transform.parent != head)
                DestroyObject(ref _earsG1Obj);
            if (_earsG3Obj != null && _earsG3Obj.transform.parent != head)
                DestroyObject(ref _earsG3Obj);
            if (_glassesG3Obj != null && _glassesG3Obj.transform.parent != head)
                DestroyObject(ref _glassesG3Obj);
            if (_dracHeadbandG1Obj != null && _dracHeadbandG1Obj.transform.parent != head)
                DestroyObject(ref _dracHeadbandG1Obj);
            if (_dracHatG3Obj != null && _dracHatG3Obj.transform.parent != head)
                DestroyObject(ref _dracHatG3Obj);
            if (_dracHeartGlassesG3Obj != null && _dracHeartGlassesG3Obj.transform.parent != head)
                DestroyObject(ref _dracHeartGlassesG3Obj);

            if (_earsG1Obj == null && _earsG1Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "WolfEars_G1");
                _earsG1Obj = BuildAccessoryObject("WolfEars_G1", head, _earsG1Mesh, baseShader, _g1Assets.AccessoryTex, new Color(0.32f, 0.16f, 0.10f));
            }

            if (_earsG3Obj == null && _earsG3Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "WolfEars_G3");
                _earsG3Obj = BuildAccessoryObject("WolfEars_G3", head, _earsG3Mesh, baseShader, _g3Assets.AccessoryTex, new Color(0.45f, 0.25f, 0.14f));
            }

            if (_glassesG3Obj == null && _glassesG3Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "Glasses_G3");
                _glassesG3Obj = BuildAccessoryObject("Glasses_G3", head, _glassesG3Mesh, baseShader, _g3Assets.GlassesTex, new Color(0.95f, 0.78f, 0.28f));
            }

            if (_dracHeadbandG1Obj == null && _dracHeadbandG1Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "DraculauraHeadband_G1");
                _dracHeadbandG1Obj = BuildAccessoryObject("DraculauraHeadband_G1", head, _dracHeadbandG1Mesh, baseShader, _dracG1Assets.AccessoryTex, new Color(0.12f, 0.08f, 0.12f));
            }

            if (_dracHatG3Obj == null && _dracHatG3Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "DraculauraHat_G3");
                _dracHatG3Obj = BuildAccessoryObject("DraculauraHat_G3", head, _dracHatG3Mesh, baseShader, _dracG3Assets.AccessoryTex, new Color(0.10f, 0.08f, 0.11f));
            }

            if (_dracHeartGlassesG3Obj == null && _dracHeartGlassesG3Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "DraculauraHeartGlasses_G3");
                _dracHeartGlassesG3Obj = BuildAccessoryObject("DraculauraHeartGlasses_G3", head, _dracHeartGlassesG3Mesh, baseShader, _dracG3Assets.GlassesTex, new Color(0.96f, 0.22f, 0.58f));
            }

            UpdateAttachmentVisibilityAndTransforms(yandere);
        }

        private static void PurgeExistingAttachmentChildren(Transform head, string childName = null)
        {
            if (head == null)
                return;

            for (int i = head.childCount - 1; i >= 0; i--)
            {
                Transform child = head.GetChild(i);
                if (child == null)
                    continue;

                bool match = false;
                if (!string.IsNullOrEmpty(childName))
                {
                    match = string.Equals(child.name, childName, StringComparison.Ordinal);
                }
                else
                {
                    for (int a = 0; a < AllAttachmentNames.Length; a++)
                    {
                        if (string.Equals(child.name, AllAttachmentNames[a], StringComparison.Ordinal))
                        {
                            match = true;
                            break;
                        }
                    }
                }

                if (match)
                {
                    GameObject staleGo = child.gameObject;
                    DestroyObject(ref staleGo);
                }
            }
        }

        private void UpdateAttachmentVisibilityAndTransforms(YandereScript yandere)
        {
            if (Plugin.Settings == null)
                return;

            if (_earsG1Obj != null)
            {
                _earsG1Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.G1EarsPosition.Value, new Vector3(0f, 0.165f, 0.006f));
                _earsG1Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.G1EarsRotation.Value, Vector3.zero);
                _earsG1Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.G1EarsScale.Value, new Vector3(1.6f, 1.6f, 1.6f));
                _earsG1Obj.SetActive(_currentMode == ClawdeenMode.G1);
            }

            if (_earsG3Obj != null)
            {
                _earsG3Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.G3EarsPosition.Value, new Vector3(0f, 0.165f, 0.006f));
                _earsG3Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.G3EarsRotation.Value, Vector3.zero);
                _earsG3Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.G3EarsScale.Value, new Vector3(1.6f, 1.6f, 1.6f));
                _earsG3Obj.SetActive(_currentMode == ClawdeenMode.G3);
            }

            if (_glassesG3Obj != null)
            {
                _glassesG3Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.G3GlassesPosition.Value, new Vector3(0f, 0.068f, 0.080f));
                _glassesG3Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.G3GlassesRotation.Value, Vector3.zero);
                _glassesG3Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.G3GlassesScale.Value, new Vector3(1.05f, 1.05f, 1.05f));
                _glassesG3Obj.SetActive(_currentMode == ClawdeenMode.G3);
            }

            if (_dracHeadbandG1Obj != null)
            {
                _dracHeadbandG1Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.DracG1HeadbandPosition.Value, new Vector3(0f, 0.148f, 0.006f));
                _dracHeadbandG1Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.DracG1HeadbandRotation.Value, Vector3.zero);
                _dracHeadbandG1Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.DracG1HeadbandScale.Value, new Vector3(1.15f, 1.15f, 1.15f));
                _dracHeadbandG1Obj.SetActive(_currentMode == ClawdeenMode.DraculauraG1);
            }

            if (_dracHatG3Obj != null)
            {
                _dracHatG3Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.DracG3HatPosition.Value, new Vector3(0.022f, 0.172f, -0.004f));
                _dracHatG3Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.DracG3HatRotation.Value, new Vector3(-6f, 0f, -14f));
                _dracHatG3Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.DracG3HatScale.Value, new Vector3(1.25f, 1.25f, 1.25f));
                _dracHatG3Obj.SetActive(_currentMode == ClawdeenMode.DraculauraG3);
            }

            if (_dracHeartGlassesG3Obj != null)
            {
                _dracHeartGlassesG3Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.DracG3HeartGlassesPosition.Value, new Vector3(0f, 0.068f, 0.080f));
                _dracHeartGlassesG3Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.DracG3HeartGlassesRotation.Value, Vector3.zero);
                _dracHeartGlassesG3Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.DracG3HeartGlassesScale.Value, new Vector3(1.05f, 1.05f, 1.05f));
                _dracHeartGlassesG3Obj.SetActive(_currentMode == ClawdeenMode.DraculauraG3);
            }
        }

        private static GameObject BuildAccessoryObject(
            string name,
            Transform parent,
            ObjMeshResult meshResult,
            Shader shader,
            Texture2D mainTex,
            Color fallbackColor)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);

            var filter = go.AddComponent<MeshFilter>();
            filter.sharedMesh = meshResult.Mesh;

            var renderer = go.AddComponent<MeshRenderer>();
            int subCount = meshResult.MaterialNames != null && meshResult.MaterialNames.Length > 0
                ? meshResult.MaterialNames.Length
                : 1;

            var mats = new Material[subCount];
            for (int i = 0; i < subCount; i++)
            {
                string subName = meshResult.MaterialNames != null && i < meshResult.MaterialNames.Length
                    ? meshResult.MaterialNames[i]
                    : "default";

                var mat = new Material(shader)
                {
                    name = $"{name}_Mat_{subName}"
                };

                string lower = subName.ToLowerInvariant();
                if (lower.Contains("lens"))
                {
                    Shader transShader = Shader.Find("Legacy Shaders/Transparent/Diffuse")
                        ?? Shader.Find("Sprites/Default")
                        ?? Shader.Find("Unlit/Transparent")
                        ?? shader;
                    mat.shader = transShader;
                    // Translucent pink lenses for Draculaura G3 heart glasses; lavender for Clawdeen G3
                    mat.color = lower.Contains("pink")
                        ? new Color(0.98f, 0.36f, 0.68f, 0.26f)
                        : new Color(0.78f, 0.64f, 0.96f, 0.26f);
                    mat.renderQueue = 3000;
                }
                else if (lower.Contains("pink_frame") || lower.Contains("heart_frame"))
                {
                    mat.color = mainTex != null ? Color.white : new Color(0.96f, 0.24f, 0.58f, 1f);
                    BindMainTexture(mat, mainTex);
                    SetSurfaceFinish(mat, metallic: 0.10f, glossiness: 0.72f);
                }
                else if (lower.Contains("gold") || lower.Contains("hoop") || lower.Contains("metal") || lower.Contains("frame"))
                {
                    mat.color = new Color(0.96f, 0.76f, 0.22f, 1f);
                    if (mainTex != null && lower.Contains("frame"))
                        BindMainTexture(mat, mainTex);
                    SetSurfaceFinish(mat, metallic: 0.72f, glossiness: 0.68f);
                }
                else if (lower.Contains("pink") || lower.Contains("ribbon"))
                {
                    mat.color = mainTex != null ? Color.white : new Color(0.96f, 0.22f, 0.56f, 1f);
                    BindMainTexture(mat, mainTex);
                    SetSurfaceFinish(mat, metallic: 0.0f, glossiness: 0.20f);
                }
                else if (lower.Contains("emblem") || lower.Contains("silver"))
                {
                    mat.color = mainTex != null ? Color.white : new Color(0.88f, 0.82f, 0.90f, 1f);
                    BindMainTexture(mat, mainTex);
                    SetSurfaceFinish(mat, metallic: 0.65f, glossiness: 0.70f);
                }
                else if (lower.Contains("inner"))
                {
                    mat.color = mainTex != null ? Color.white : new Color(0.85f, 0.56f, 0.58f, 1f);
                    BindMainTexture(mat, mainTex);
                    SetSurfaceFinish(mat, metallic: 0.0f, glossiness: 0.10f);
                }
                else
                {
                    // Matte fur / velvet / fabric — never wash out to white!
                    mat.color = mainTex != null ? Color.white : fallbackColor;
                    BindMainTexture(mat, mainTex);
                    SetSurfaceFinish(mat, metallic: 0.0f, glossiness: 0.10f);
                }

                mats[i] = mat;
            }

            renderer.sharedMaterials = mats;
            return go;
        }

        private static void BindMainTexture(Material mat, Texture2D tex)
        {
            if (mat == null || tex == null)
                return;
            mat.mainTexture = tex;
            if (mat.HasProperty("_MainTex"))
                mat.SetTexture("_MainTex", tex);
        }

        private static void SetSurfaceFinish(Material mat, float metallic, float glossiness)
        {
            if (mat == null)
                return;
            if (mat.HasProperty("_Metallic"))
                mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Glossiness"))
                mat.SetFloat("_Glossiness", glossiness);
            if (mat.HasProperty("_Smoothness"))
                mat.SetFloat("_Smoothness", glossiness);
        }

        private static Transform ResolveHeadTransform(YandereScript yandere)
        {
            if (yandere.Head != null)
                return yandere.Head;

            return yandere.transform.Find(FallbackHeadPath);
        }

        private static Shader ResolveAccessoryShader(YandereScript yandere)
        {
            // Prefer Standard (with metallic=0, glossiness=0.1 for matte fur/fabric) or Diffuse/Unlit
            // rather than YanSim's custom character shader which washes out to white without custom ramp props.
            Shader std = Shader.Find("Standard");
            if (std != null)
                return std;

            Shader diff = Shader.Find("Legacy Shaders/Diffuse");
            if (diff != null)
                return diff;

            Shader unlit = Shader.Find("Unlit/Texture");
            if (unlit != null)
                return unlit;

            return Shader.Find("Sprites/Default");
        }

        private void CleanupAttachments()
        {
            DestroyObject(ref _earsG1Obj);
            DestroyObject(ref _earsG3Obj);
            DestroyObject(ref _glassesG3Obj);
            DestroyObject(ref _dracHeadbandG1Obj);
            DestroyObject(ref _dracHatG3Obj);
            DestroyObject(ref _dracHeartGlassesG3Obj);

            if (_activeYandere != null)
            {
                Transform head = ResolveHeadTransform(_activeYandere);
                if (head != null)
                    PurgeExistingAttachmentChildren(head);
            }
        }

        private void ClearTintCache()
        {
            foreach (KeyValuePair<string, Texture2D> kv in _tintCache)
            {
                if (kv.Value != null)
                    UnityEngine.Object.Destroy(kv.Value);
            }
            _tintCache.Clear();
        }

        private static void DestroyObject(ref GameObject go)
        {
            if (go != null)
            {
                MeshRenderer ren = go.GetComponent<MeshRenderer>();
                if (ren != null && ren.sharedMaterials != null)
                {
                    Material[] mats = ren.sharedMaterials;
                    for (int i = 0; i < mats.Length; i++)
                    {
                        if (mats[i] != null)
                            UnityEngine.Object.Destroy(mats[i]);
                    }
                }

                go.SetActive(false);
                go.transform.SetParent(null, false);
                UnityEngine.Object.Destroy(go);
                go = null;
            }
        }

        private static bool IsModTexture(Texture tex)
        {
            if (tex == null || string.IsNullOrEmpty(tex.name))
                return false;

            return tex.name.StartsWith("MonsterHighMod_", StringComparison.Ordinal) ||
                   tex.name.StartsWith("ClawdeenMod_", StringComparison.Ordinal);
        }

        private static void AddIfNotNull(List<Renderer> list, Renderer ren)
        {
            if (ren != null && !list.Contains(ren))
                list.Add(ren);
        }

        private void ShowToast(string message)
        {
            _toastText = message;
            _toastUntilRealtime = Time.realtimeSinceStartup + ToastDurationSeconds;
        }

        private void OnGUI()
        {
            if (string.IsNullOrEmpty(_toastText) || Time.realtimeSinceStartup > _toastUntilRealtime)
                return;

            if (_toastStyle == null)
            {
                _toastBgTex = new Texture2D(1, 1, TextureFormat.RGBA32, false);
                _toastBgTex.SetPixel(0, 0, new Color(0.11f, 0.05f, 0.16f, 0.88f));
                _toastBgTex.Apply();

                _toastStyle = new GUIStyle(GUI.skin.box)
                {
                    fontSize = 15,
                    fontStyle = FontStyle.Bold,
                    alignment = TextAnchor.MiddleLeft,
                    padding = new RectOffset(14, 14, 8, 8)
                };
                _toastStyle.normal.textColor = new Color(0.99f, 0.72f, 0.86f, 1f);
                _toastStyle.normal.background = _toastBgTex;
            }

            var content = new GUIContent(_toastText);
            Vector2 size = _toastStyle.CalcSize(content);
            var rect = new Rect(18f, 18f, Mathf.Max(size.x + 12f, 360f), size.y + 6f);
            GUI.Box(rect, content, _toastStyle);
        }
    }
}
