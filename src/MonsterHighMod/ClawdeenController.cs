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
            public Texture2D EarsTex;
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
                DestroyTex(ref EarsTex);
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

        private ObjMeshResult _earsG1Mesh;
        private ObjMeshResult _earsG3Mesh;
        private ObjMeshResult _glassesG3Mesh;

        private GameObject _earsG1Obj;
        private GameObject _earsG3Obj;
        private GameObject _glassesG3Obj;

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

        private void OnDestroy()
        {
            SceneManager.sceneUnloaded -= OnSceneUnloaded;
            CleanupAttachments();
            DestroyLoadedMeshes();
            _g1Assets.DestroyAll();
            _g3Assets.DestroyAll();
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
                if (Input.GetKeyDown(Plugin.Settings.ToggleHotkey.Value))
                {
                    CycleMode();
                }
                else if (Input.GetKeyDown(Plugin.Settings.ReloadHotkey.Value))
                {
                    ReloadConfigAndAssets();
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

                if ((_currentMode == ClawdeenMode.G1 && _earsG1Obj == null && _earsG1Mesh != null) ||
                    (_currentMode == ClawdeenMode.G3 && ((_earsG3Obj == null && _earsG3Mesh != null) || (_glassesG3Obj == null && _glassesG3Mesh != null))))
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

        public void OnYandereStart(YandereScript yandere)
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
                ClawdeenMode.G3 => ClawdeenMode.Off,
                _ => ClawdeenMode.G1
            };

            if (_activeYandere != null)
            {
                EnsureAttachmentsBuilt(_activeYandere);
                ApplyHairstyleOverride(_activeYandere);
                ApplyCurrentModeToYandere(_activeYandere);
            }

            string label = _currentMode switch
            {
                ClawdeenMode.G1 => "Clawdeen Wolf G1 (Classic 2010)",
                ClawdeenMode.G3 => "Clawdeen Wolf G3 (Modern Reboot)",
                _ => "Vanilla Ayano (Mod Off)"
            };

            string msg = $"[Clawdeen Mod] Active: {label} — Press {Plugin.Settings.ToggleHotkey.Value} to switch";
            ShowToast(msg);
            Plugin.Log?.LogInfo(msg);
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

                string msg = "[Clawdeen Mod] Reloaded config, PNG textures, and OBJ meshes!";
                ShowToast(msg);
                Plugin.Log?.LogInfo(msg);
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[ClawdeenController] Reload failed: {ex}");
                ShowToast("[Clawdeen Mod] Reload failed — check BepInEx/LogOutput.log");
            }
        }

        private void LoadAllAssets()
        {
            string assetsRoot = Plugin.AssetsRootDir;
            if (string.IsNullOrEmpty(assetsRoot))
                return;

            LoadModeBundle(_g1Assets, Path.Combine(assetsRoot, "G1"));
            LoadModeBundle(_g3Assets, Path.Combine(assetsRoot, "G3"));

            string meshesDir = Path.Combine(assetsRoot, "Meshes");
            DestroyLoadedMeshes();
            _earsG1Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "wolf_ears_g1.obj"));
            _earsG3Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "wolf_ears_g3.obj"));
            _glassesG3Mesh = ObjMeshLoader.LoadFromFile(Path.Combine(meshesDir, "glasses_g3.obj"));
        }

        private void DestroyLoadedMeshes()
        {
            DestroyMeshResult(ref _earsG1Mesh);
            DestroyMeshResult(ref _earsG3Mesh);
            DestroyMeshResult(ref _glassesG3Mesh);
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
            bundle.EarsTex = LoadPng(Path.Combine(dir, "ears_tex.png"));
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
                    tex.name = "ClawdeenMod_" + Path.GetFileNameWithoutExtension(filePath);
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

            ModeAssetBundle bundle = _currentMode == ClawdeenMode.G1 ? _g1Assets : _g3Assets;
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

                // Preserve Ayano's UV island separation: warm peach pixels map to Clawdeen skin,
                // while clothing pixels map to Clawdeen's G1/G3 garment palette.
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
            readable.name = "ClawdeenMod_Tint_" + key;
            _tintCache[key] = readable;
            return readable;
        }

        private static Color GetModeTint(ClawdeenMode mode, SlotKind kind)
        {
            if (mode == ClawdeenMode.G1)
            {
                return kind switch
                {
                    SlotKind.Face => new Color(0.55f, 0.29f, 0.18f),
                    SlotKind.Skin => new Color(0.54f, 0.28f, 0.17f),
                    _ => new Color(0.42f, 0.20f, 0.52f)
                };
            }

            return kind switch
            {
                SlotKind.Face => new Color(0.80f, 0.49f, 0.26f),
                SlotKind.Skin => new Color(0.79f, 0.48f, 0.25f),
                _ => new Color(0.64f, 0.54f, 0.75f)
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

            Texture2D targetHair = _currentMode == ClawdeenMode.G1
                ? _g1Assets.Hair
                : (_currentMode == ClawdeenMode.G3 ? _g3Assets.Hair : null);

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

            if (_earsG1Obj != null && _earsG1Obj.transform.parent != head)
                DestroyObject(ref _earsG1Obj);
            if (_earsG3Obj != null && _earsG3Obj.transform.parent != head)
                DestroyObject(ref _earsG3Obj);
            if (_glassesG3Obj != null && _glassesG3Obj.transform.parent != head)
                DestroyObject(ref _glassesG3Obj);

            if (_earsG1Obj == null && _earsG1Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "WolfEars_G1");
                _earsG1Obj = BuildAccessoryObject("WolfEars_G1", head, _earsG1Mesh, baseShader, _g1Assets.EarsTex, new Color(0.32f, 0.16f, 0.10f));
            }

            if (_earsG3Obj == null && _earsG3Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "WolfEars_G3");
                _earsG3Obj = BuildAccessoryObject("WolfEars_G3", head, _earsG3Mesh, baseShader, _g3Assets.EarsTex, new Color(0.45f, 0.25f, 0.14f));
            }

            if (_glassesG3Obj == null && _glassesG3Mesh != null)
            {
                PurgeExistingAttachmentChildren(head, "Glasses_G3");
                _glassesG3Obj = BuildAccessoryObject("Glasses_G3", head, _glassesG3Mesh, baseShader, _g3Assets.GlassesTex, new Color(0.95f, 0.78f, 0.28f));
            }

            UpdateAttachmentVisibilityAndTransforms(yandere);
        }

        private static void PurgeExistingAttachmentChildren(Transform head, string childName)
        {
            if (head == null)
                return;

            for (int i = head.childCount - 1; i >= 0; i--)
            {
                Transform child = head.GetChild(i);
                if (child != null && string.Equals(child.name, childName, StringComparison.Ordinal))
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
                _earsG1Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.G1EarsPosition.Value, new Vector3(0f, 0.115f, 0.005f));
                _earsG1Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.G1EarsRotation.Value, Vector3.zero);
                _earsG1Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.G1EarsScale.Value, Vector3.one);
                _earsG1Obj.SetActive(_currentMode == ClawdeenMode.G1);
            }

            if (_earsG3Obj != null)
            {
                _earsG3Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.G3EarsPosition.Value, new Vector3(0f, 0.115f, 0.005f));
                _earsG3Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.G3EarsRotation.Value, Vector3.zero);
                _earsG3Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.G3EarsScale.Value, Vector3.one);
                _earsG3Obj.SetActive(_currentMode == ClawdeenMode.G3);
            }

            if (_glassesG3Obj != null)
            {
                _glassesG3Obj.transform.localPosition = ModConfig.ParseVector3(Plugin.Settings.G3GlassesPosition.Value, new Vector3(0f, 0.068f, 0.072f));
                _glassesG3Obj.transform.localEulerAngles = ModConfig.ParseVector3(Plugin.Settings.G3GlassesRotation.Value, Vector3.zero);
                _glassesG3Obj.transform.localScale = ModConfig.ParseVector3(Plugin.Settings.G3GlassesScale.Value, Vector3.one);
                _glassesG3Obj.SetActive(_currentMode == ClawdeenMode.G3);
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
                if (lower.Contains("gold") || lower.Contains("hoop") || lower.Contains("metal") || lower.Contains("frame"))
                {
                    mat.color = new Color(0.98f, 0.80f, 0.28f, 1f);
                    if (mainTex != null && lower.Contains("frame"))
                        mat.mainTexture = mainTex;
                    if (mat.HasProperty("_Metallic"))
                        mat.SetFloat("_Metallic", 0.75f);
                    if (mat.HasProperty("_Glossiness"))
                        mat.SetFloat("_Glossiness", 0.72f);
                }
                else if (lower.Contains("inner"))
                {
                    mat.color = Color.white;
                    if (mainTex != null)
                        mat.mainTexture = mainTex;
                    else
                        mat.color = new Color(0.85f, 0.56f, 0.58f, 1f);
                }
                else if (lower.Contains("lens"))
                {
                    Shader transShader = Shader.Find("Legacy Shaders/Transparent/Diffuse")
                        ?? Shader.Find("Sprites/Default")
                        ?? Shader.Find("Unlit/Transparent")
                        ?? shader;
                    mat.shader = transShader;
                    mat.color = new Color(0.78f, 0.64f, 0.96f, 0.26f);
                    mat.renderQueue = 3000;
                }
                else
                {
                    mat.color = mainTex != null ? Color.white : fallbackColor;
                    if (mainTex != null)
                        mat.mainTexture = mainTex;
                }

                mats[i] = mat;
            }

            renderer.sharedMaterials = mats;
            return go;
        }

        private static Transform ResolveHeadTransform(YandereScript yandere)
        {
            if (yandere.Head != null)
                return yandere.Head;

            return yandere.transform.Find(FallbackHeadPath);
        }

        private static Shader ResolveAccessoryShader(YandereScript yandere)
        {
            if (yandere != null && yandere.MyRenderer != null &&
                yandere.MyRenderer.sharedMaterials != null &&
                yandere.MyRenderer.sharedMaterials.Length > 0 &&
                yandere.MyRenderer.sharedMaterials[0] != null &&
                yandere.MyRenderer.sharedMaterials[0].shader != null)
            {
                return yandere.MyRenderer.sharedMaterials[0].shader;
            }

            Shader std = Shader.Find("Standard");
            return std != null ? std : Shader.Find("Sprites/Default");
        }

        private void CleanupAttachments()
        {
            DestroyObject(ref _earsG1Obj);
            DestroyObject(ref _earsG3Obj);
            DestroyObject(ref _glassesG3Obj);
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
            return tex != null && tex.name != null && tex.name.StartsWith("ClawdeenMod_", StringComparison.Ordinal);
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
                _toastStyle.normal.textColor = new Color(0.98f, 0.86f, 0.42f, 1f);
                _toastStyle.normal.background = _toastBgTex;
            }

            var content = new GUIContent(_toastText);
            Vector2 size = _toastStyle.CalcSize(content);
            var rect = new Rect(18f, 18f, Mathf.Max(size.x + 12f, 340f), size.y + 6f);
            GUI.Box(rect, content, _toastStyle);
        }
    }
}
