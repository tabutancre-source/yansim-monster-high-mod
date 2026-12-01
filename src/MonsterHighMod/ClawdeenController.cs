using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MonsterHighMod
{
    public sealed class ClawdeenController : MonoBehaviour
    {
        private const string AttachmentPrefix = "MHM_Attach_";
        private const float ToastDurationSeconds = 2.6f;

        private const string PathHead = "Character/PelvisRoot/Hips/Spine/Spine1/Spine2/Spine3/Neck/Head";
        private const string PathNeck = "Character/PelvisRoot/Hips/Spine/Spine1/Spine2/Spine3/Neck";
        private const string PathSpine3 = "Character/PelvisRoot/Hips/Spine/Spine1/Spine2/Spine3";
        private const string PathSpine2 = "Character/PelvisRoot/Hips/Spine/Spine1/Spine2";
        private const string PathLeftHand = "Character/PelvisRoot/Hips/Spine/Spine1/Spine2/Spine3/LeftShoulder/LeftArm/LeftForeArm/LeftHand";
        private const string PathRightHand = "Character/PelvisRoot/Hips/Spine/Spine1/Spine2/Spine3/RightShoulder/RightArm/RightForeArm/RightHand";

        private static readonly string[] KnownBoneNames =
        {
            "Head", "Neck", "Spine2", "Spine3", "LeftHand", "RightHand"
        };

        public static ClawdeenController Instance { get; private set; }

        public IReadOnlyList<CharacterProfile> Characters => _characters;
        public CharacterProfile ActiveCharacter => _activeCharacter;

        private enum SlotKind
        {
            Uniform,
            Face,
            Skin
        }

        private readonly List<CharacterProfile> _characters = new List<CharacterProfile>();
        private CharacterProfile _activeCharacter;
        private string _activeCharacterId = string.Empty;

        private YandereScript _activeYandere;
        private RadialMenuUI _radialMenu;

        private readonly List<GameObject> _spawnedAttachments = new List<GameObject>();
        private readonly Dictionary<string, Transform> _boneCache = new Dictionary<string, Transform>(StringComparer.OrdinalIgnoreCase);

        // Cached original textures from Ayano so Vanilla Ayano restores cleanly
        private Texture[] _originalBodyTextures;
        private string[] _originalBodyTextureNames;
        private string[] _originalBodyMaterialNames;
        private Texture[] _expectedBodyTextures;

        // Cached original RightEyeRenderer / LeftEyeRenderer state for heterochromia & clean Vanilla restore
        private bool _eyeBaselineCaptured;
        private bool _origRightEyeActive;
        private bool _origLeftEyeActive;
        private Color _origRightEyeColor = Color.white;
        private Color _origLeftEyeColor = Color.white;
        private bool _expectedEyeOverlayActive;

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
            _radialMenu = GetComponent<RadialMenuUI>();
            if (_radialMenu == null)
            {
                _radialMenu = gameObject.AddComponent<RadialMenuUI>();
            }
            _radialMenu.Initialize(this);

            SceneManager.sceneUnloaded += OnSceneUnloaded;
            LoadAllCharacters(selectDefault: true);
        }

        private void Start()
        {
            string wheelKeys = Plugin.Settings != null
                ? $"{Plugin.Settings.WheelHotkey.Value}/{Plugin.Settings.FallbackWheelHotkey.Value}"
                : "F9/PageUp";
            string reloadKeys = Plugin.Settings != null
                ? $"{Plugin.Settings.ReloadHotkey.Value}/{Plugin.Settings.FallbackReloadHotkey.Value}"
                : "F10/PageDown";
            string hairKeys = Plugin.Settings != null
                ? $"{Plugin.Settings.HairstyleHotkey.Value}/{Plugin.Settings.FallbackHairstyleHotkey.Value}"
                : "F8/Home";
            string activeLabel = _activeCharacter != null ? _activeCharacter.DisplayName : "Ayano (Original)";

            Plugin.Log?.LogInfo(
                $"[ClawdeenController] Alive v{Plugin.PluginVersion}. Characters={_characters.Count}, Active='{activeLabel}', Wheel={wheelKeys}, Reload={reloadKeys}, Hair={hairKeys}");
            TryFindAndBindYandere("Controller.Start");
        }

        public void OnSceneLoaded(Scene scene)
        {
            _nextYandereScanTime = Time.unscaledTime + 0.5f;
            if (_radialMenu != null && _radialMenu.IsOpen)
            {
                _radialMenu.Close(applyHoveredSelection: false);
            }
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
            DisposeAllCharacters();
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
                if (_radialMenu != null && _radialMenu.IsOpen)
                {
                    _radialMenu.Close(applyHoveredSelection: false);
                }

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
            _eyeBaselineCaptured = false;
            _expectedEyeOverlayActive = false;
            _originalHairTextures.Clear();
            _boneCache.Clear();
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

                KeyCode primaryWheel = Plugin.Settings.WheelHotkey.Value;
                KeyCode fallbackWheel = Plugin.Settings.FallbackWheelHotkey.Value;
                KeyCode primaryReload = Plugin.Settings.ReloadHotkey.Value;
                KeyCode fallbackReload = Plugin.Settings.FallbackReloadHotkey.Value;
                KeyCode primaryHair = Plugin.Settings.HairstyleHotkey.Value;
                KeyCode fallbackHair = Plugin.Settings.FallbackHairstyleHotkey.Value;

                bool wheelPressed = Input.GetKeyDown(primaryWheel) ||
                    (fallbackWheel != KeyCode.None && fallbackWheel != primaryWheel && Input.GetKeyDown(fallbackWheel));

                if (wheelPressed)
                {
                    if (_radialMenu != null)
                    {
                        if (_radialMenu.IsOpen)
                        {
                            _radialMenu.Close(applyHoveredSelection: true);
                        }
                        else
                        {
                            _radialMenu.Open();
                        }
                    }
                    return;
                }

                if (Input.GetKeyDown(primaryReload) ||
                    (fallbackReload != KeyCode.None && fallbackReload != primaryReload && Input.GetKeyDown(fallbackReload)))
                {
                    Plugin.Log?.LogInfo("[ClawdeenController] Reload hotkey pressed.");
                    ReloadConfigAndAssets();
                }
                else if (Input.GetKeyDown(primaryHair) ||
                    (fallbackHair != KeyCode.None && fallbackHair != primaryHair && Input.GetKeyDown(fallbackHair)))
                {
                    Plugin.Log?.LogInfo("[ClawdeenController] Hairstyle hotkey pressed.");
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

                if (_activeCharacter == null)
                    return;

                bool needsReapply = false;

                if (IsAnyActiveAttachmentMissing())
                {
                    RebuildAttachments(_activeYandere);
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
                    ApplyActiveCharacterToYandere(_activeYandere);
                }
                else if (IsEyeOverlayOutOfSync(_activeYandere))
                {
                    ApplyEyeRenderers(_activeYandere);
                }
            }
            catch (Exception)
            {
                // Suppress per-frame log spam during scene transitions
            }
        }

        private bool IsAnyActiveAttachmentMissing()
        {
            if (_activeCharacter == null || _activeCharacter.Attachments.Count == 0)
                return false;

            if (_spawnedAttachments.Count != _activeCharacter.Attachments.Count)
                return true;

            for (int i = 0; i < _spawnedAttachments.Count; i++)
            {
                if (_spawnedAttachments[i] == null)
                    return true;
            }
            return false;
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
            CaptureEyeBaseline(yandere);
            CaptureBodyBaseline(yandere, forceRefresh: isNewInstance);
            RebuildAttachments(yandere);

            if (_activeCharacter != null)
            {
                ApplyHairstyleOverride(yandere);
            }
            ApplyActiveCharacterToYandere(yandere);

            if (isNewInstance)
            {
                int matCount = yandere.MyRenderer != null && yandere.MyRenderer.sharedMaterials != null
                    ? yandere.MyRenderer.sharedMaterials.Length
                    : 0;
                string activeLabel = _activeCharacter != null ? _activeCharacter.DisplayName : "Ayano (Original)";
                Plugin.Log?.LogInfo(
                    $"[ClawdeenController] Bound & applied '{activeLabel}' via {source} " +
                    $"(MyRenderer mats={matCount}, AttachmentsSpawned={_spawnedAttachments.Count}, Schoolwear={yandere.Schoolwear}).");
            }
        }

        public void OnYandereSchoolwearChanged(YandereScript yandere)
        {
            if (yandere == null)
                return;

            _activeYandere = yandere;
            _lastSchoolwear = yandere.Schoolwear;
            CaptureBodyBaseline(yandere, forceRefresh: true);
            ApplyActiveCharacterToYandere(yandere);
        }

        public void OnYandereHairUpdated(YandereScript yandere)
        {
            if (yandere == null)
                return;

            _activeYandere = yandere;
            _lastHairstyle = yandere.Hairstyle;
            ApplyHairTextures(yandere);
        }

        public void OnYandereEyeColorUpdated(YandereScript yandere)
        {
            if (yandere == null)
                return;

            _activeYandere = yandere;
            if (_activeCharacter != null)
            {
                ApplyEyeRenderers(yandere);
            }
        }

        /// <summary>
        /// Selects a character profile immediately (or null to revert cleanly to Vanilla Ayano).
        /// </summary>
        public void SelectCharacter(CharacterProfile profile, bool showToast = true)
        {
            _activeCharacter = profile;
            _activeCharacterId = profile != null ? profile.Id : string.Empty;

            if (_activeYandere == null)
            {
                TryFindAndBindYandere("SelectCharacter");
            }

            if (_activeYandere != null)
            {
                RebuildAttachments(_activeYandere);
                ApplyHairstyleOverride(_activeYandere);
                ApplyActiveCharacterToYandere(_activeYandere);
            }

            if (showToast)
            {
                string msg = profile != null
                    ? (string.IsNullOrWhiteSpace(profile.Subtitle)
                        ? $"[MonsterHighMod] Selected: {profile.DisplayName}"
                        : $"[MonsterHighMod] Selected: {profile.DisplayName} ({profile.Subtitle})")
                    : "[MonsterHighMod] Reverted to Ayano (Original)";
                ShowToast(msg);
                Plugin.Log?.LogInfo(msg);
            }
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
                string previousId = _activeCharacterId;
                Plugin.Settings?.Reload();

                CleanupAttachments();
                ClearTintCache();
                LoadAllCharacters(selectDefault: false);

                // Re-bind previous character by id (or stay on Vanilla Ayano if none)
                _activeCharacter = FindCharacterById(previousId);
                _activeCharacterId = _activeCharacter != null ? _activeCharacter.Id : string.Empty;

                _radialMenu?.NotifyCharactersChanged();

                if (_activeYandere != null)
                {
                    RebuildAttachments(_activeYandere);
                    ApplyHairstyleOverride(_activeYandere);
                    ApplyActiveCharacterToYandere(_activeYandere);
                }

                string msg = $"[MonsterHighMod] Reloaded {_characters.Count} character(s), textures & 3D meshes!";
                ShowToast(msg);
                Plugin.Log?.LogInfo(msg);
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[ClawdeenController] Reload failed: {ex}");
                ShowToast("[MonsterHighMod] Reload failed — check BepInEx/LogOutput.log");
            }
        }

        private void LoadAllCharacters(bool selectDefault)
        {
            DisposeAllCharacters();

            List<CharacterProfile> loaded = CharacterLoader.DiscoverAndLoadAll(Plugin.CharactersRootDir);
            _characters.AddRange(loaded);

            if (selectDefault)
            {
                string defaultId = Plugin.Settings != null ? Plugin.Settings.DefaultCharacterId.Value : string.Empty;
                if (string.IsNullOrWhiteSpace(defaultId) ||
                    string.Equals(defaultId, "none", StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(defaultId, "off", StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(defaultId, "ayano", StringComparison.OrdinalIgnoreCase))
                {
                    _activeCharacter = null;
                    _activeCharacterId = string.Empty;
                }
                else
                {
                    _activeCharacter = FindCharacterById(defaultId);
                    _activeCharacterId = _activeCharacter != null ? _activeCharacter.Id : string.Empty;
                }
            }

            _radialMenu?.NotifyCharactersChanged();
        }

        private CharacterProfile FindCharacterById(string id)
        {
            if (string.IsNullOrWhiteSpace(id))
                return null;

            for (int i = 0; i < _characters.Count; i++)
            {
                if (string.Equals(_characters[i].Id, id, StringComparison.OrdinalIgnoreCase))
                    return _characters[i];
            }
            return null;
        }

        private void DisposeAllCharacters()
        {
            for (int i = 0; i < _characters.Count; i++)
            {
                _characters[i]?.Dispose();
            }
            _characters.Clear();
            _activeCharacter = null;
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

        private void ApplyActiveCharacterToYandere(YandereScript yandere)
        {
            if (yandere == null)
                return;

            ApplyBodyTextures(yandere);
            ApplyEyeRenderers(yandere);
            ApplyHairTextures(yandere);
        }

        private void ApplyBodyTextures(YandereScript yandere)
        {
            if (yandere.MyRenderer == null)
                return;

            Material[] mats = yandere.MyRenderer.materials;
            if (mats == null || _originalBodyTextures == null)
                return;

            if (_activeCharacter == null)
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

                SlotKind kind = ClassifySlot(yandere, origTex, matName, texName, i, mats.Length, yandere.Schoolwear);
                Texture targetTex = null;

                if (preferDirect)
                {
                    targetTex = ResolveCharacterTexture(_activeCharacter, kind, yandere.Schoolwear, matName, texName);
                }

                if (targetTex == null && allowTintFallback && origTex != null)
                {
                    targetTex = GetOrCreateLuminanceTintedTexture(origTex, kind, _activeCharacter);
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

        private static SlotKind ClassifySlot(
            YandereScript yandere,
            Texture origTex,
            string matName,
            string texName,
            int slotIndex,
            int totalSlots,
            int schoolwear)
        {
            // 1. Exact reference or asset-name match for YandereScript.FaceTexture
            //    (In SchoolScene, YandereScript.FaceTexture is named "YandereHair" and holds face+eyes in top half)
            if (origTex != null && yandere != null && yandere.FaceTexture != null && origTex == yandere.FaceTexture)
                return SlotKind.Face;

            if (!string.IsNullOrEmpty(texName) &&
                string.Equals(texName, "YandereHair", StringComparison.OrdinalIgnoreCase))
            {
                return SlotKind.Face;
            }

            string combined = ((matName ?? string.Empty) + " " + (texName ?? string.Empty)).ToLowerInvariant();

            if (combined.Contains("face") || combined.Contains("eye") || combined.Contains("head"))
                return SlotKind.Face;

            // 2. NudeMesh uses 2 materials: [0] = NudeTexture (body), [1] = FaceTexture (face+eyes)
            if (yandere != null && yandere.MyRenderer != null && yandere.NudeMesh != null &&
                yandere.MyRenderer.sharedMesh == yandere.NudeMesh && slotIndex == 1)
            {
                return SlotKind.Face;
            }

            // 3. All 3-submesh YanSim uniform/swimsuit/gym/towel meshes assign Submesh[2] = Head/Face
            if (totalSlots >= 3 && slotIndex == 2)
                return SlotKind.Face;

            if (combined.Contains("nude") || combined.Contains("skin") || combined.Contains("body") || combined.Contains("towel"))
                return SlotKind.Skin;

            if (schoolwear == 0)
                return SlotKind.Skin;

            return SlotKind.Uniform;
        }

        private void CaptureEyeBaseline(YandereScript yandere)
        {
            if (_eyeBaselineCaptured || yandere == null)
                return;

            try
            {
                if (yandere.RightEyeRenderer != null)
                {
                    _origRightEyeActive = yandere.RightEyeRenderer.gameObject.activeSelf;
                    Material rm = yandere.RightEyeRenderer.sharedMaterial;
                    if (rm != null && rm.HasProperty("_Color"))
                        _origRightEyeColor = rm.color;
                }

                if (yandere.LeftEyeRenderer != null)
                {
                    _origLeftEyeActive = yandere.LeftEyeRenderer.gameObject.activeSelf;
                    Material lm = yandere.LeftEyeRenderer.sharedMaterial;
                    if (lm != null && lm.HasProperty("_Color"))
                        _origLeftEyeColor = lm.color;
                }

                _eyeBaselineCaptured = true;
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[ClawdeenController] CaptureEyeBaseline warning: {ex.Message}");
            }
        }

        private bool IsEyeOverlayOutOfSync(YandereScript yandere)
        {
            if (yandere == null || _activeCharacter == null)
                return false;

            if (yandere.RightEyeRenderer != null &&
                yandere.RightEyeRenderer.gameObject.activeSelf != _expectedEyeOverlayActive)
            {
                return true;
            }

            if (yandere.LeftEyeRenderer != null &&
                yandere.LeftEyeRenderer.gameObject.activeSelf != _expectedEyeOverlayActive)
            {
                return true;
            }

            return false;
        }

        private void ApplyEyeRenderers(YandereScript yandere)
        {
            if (yandere == null)
                return;

            CaptureEyeBaseline(yandere);

            try
            {
                if (_activeCharacter == null)
                {
                    if (yandere.RightEyeRenderer != null)
                    {
                        yandere.RightEyeRenderer.gameObject.SetActive(_origRightEyeActive);
                        if (_origRightEyeActive)
                            yandere.RightEyeRenderer.material.color = _origRightEyeColor;
                    }

                    if (yandere.LeftEyeRenderer != null)
                    {
                        yandere.LeftEyeRenderer.gameObject.SetActive(_origLeftEyeActive);
                        if (_origLeftEyeActive)
                            yandere.LeftEyeRenderer.material.color = _origLeftEyeColor;
                    }

                    _expectedEyeOverlayActive = _origRightEyeActive || _origLeftEyeActive;
                    return;
                }

                Color? leftCol = _activeCharacter.LeftEyeColor ?? _activeCharacter.EyeColor;
                Color? rightCol = _activeCharacter.RightEyeColor ?? _activeCharacter.EyeColor;

                bool hasHeterochromia = leftCol.HasValue && rightCol.HasValue &&
                    !ColorsApproximatelyEqual(leftCol.Value, rightCol.Value);
                bool useOverlay = hasHeterochromia || (_activeCharacter.Face == null && (leftCol.HasValue || rightCol.HasValue));

                _expectedEyeOverlayActive = useOverlay;

                if (useOverlay)
                {
                    Color finalRight = rightCol ?? leftCol ?? Color.white;
                    Color finalLeft = leftCol ?? rightCol ?? Color.white;

                    if (yandere.RightEyeRenderer != null)
                    {
                        yandere.RightEyeRenderer.gameObject.SetActive(true);
                        yandere.RightEyeRenderer.material.color = finalRight;
                    }

                    if (yandere.LeftEyeRenderer != null)
                    {
                        yandere.LeftEyeRenderer.gameObject.SetActive(true);
                        yandere.LeftEyeRenderer.material.color = finalLeft;
                    }
                }
                else
                {
                    // Keep separate GrayscaleEye overlays disabled so face.png's multi-stop anime iris shines cleanly
                    if (yandere.RightEyeRenderer != null)
                        yandere.RightEyeRenderer.gameObject.SetActive(false);
                    if (yandere.LeftEyeRenderer != null)
                        yandere.LeftEyeRenderer.gameObject.SetActive(false);
                }
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[ClawdeenController] ApplyEyeRenderers warning: {ex.Message}");
            }
        }

        private static bool ColorsApproximatelyEqual(Color a, Color b)
        {
            return Mathf.Abs(a.r - b.r) < 0.01f &&
                   Mathf.Abs(a.g - b.g) < 0.01f &&
                   Mathf.Abs(a.b - b.b) < 0.01f;
        }

        private static Texture2D ResolveCharacterTexture(
            CharacterProfile profile,
            SlotKind kind,
            int schoolwear,
            string matName,
            string texName)
        {
            string combined = ((matName ?? string.Empty) + " " + (texName ?? string.Empty)).ToLowerInvariant();

            switch (kind)
            {
                case SlotKind.Face:
                    return profile.Face;

                case SlotKind.Skin:
                    return profile.Nude != null ? profile.Nude : profile.Skin;

                case SlotKind.Uniform:
                default:
                    if (combined.Contains("swim"))
                        return profile.Swimsuit ?? profile.Uniform;
                    if (combined.Contains("gym"))
                        return profile.Gym ?? profile.Uniform;
                    if (combined.Contains("sweater") || combined.Contains("cardigan"))
                        return profile.Sweater ?? profile.Uniform;
                    if (combined.Contains("blazer"))
                        return profile.Blazer ?? profile.Uniform;
                    if (combined.Contains("nude") || combined.Contains("towel"))
                        return profile.Nude ?? profile.Skin ?? profile.Uniform;

                    return schoolwear switch
                    {
                        0 => profile.Nude ?? profile.Skin ?? profile.Uniform,
                        2 => profile.Swimsuit ?? profile.Uniform,
                        3 => profile.Gym ?? profile.Uniform,
                        4 => profile.Sweater ?? profile.Uniform,
                        5 => profile.Blazer ?? profile.Uniform,
                        _ => profile.Uniform
                    };
            }
        }

        private Texture2D GetOrCreateLuminanceTintedTexture(Texture origTex, SlotKind kind, CharacterProfile profile)
        {
            string key = $"{profile.Id}_{kind}_{origTex.GetInstanceID()}";
            if (_tintCache.TryGetValue(key, out Texture2D cached) && cached != null)
                return cached;

            Texture2D readable = RuntimeDumper.CopyTextureReadable(origTex);
            if (readable == null)
                return null;

            Color skinTint = profile.SkinTint;
            Color garmentTint = profile.GarmentTint;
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
            readable.wrapMode = TextureWrapMode.Repeat;
            readable.name = "MonsterHighMod_Tint_" + key;
            _tintCache[key] = readable;
            return readable;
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

            Texture2D targetHair = _activeCharacter != null ? _activeCharacter.Hair : null;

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

                    if (_activeCharacter == null)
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
            if (yandere == null || yandere.Hairstyles == null)
                return;

            int desired = _activeCharacter != null
                ? _activeCharacter.DefaultHairstyleId
                : _originalHairstyleBeforeMod;

            if (desired >= 0 && desired < yandere.Hairstyles.Length && yandere.Hairstyle != desired)
            {
                yandere.Hairstyle = desired;
                yandere.UpdateHair();
                _lastHairstyle = yandere.Hairstyle;
            }
        }

        private void RebuildAttachments(YandereScript yandere)
        {
            CleanupAttachments();
            if (yandere == null || _activeCharacter == null)
                return;

            for (int i = 0; i < _activeCharacter.Attachments.Count; i++)
            {
                CharacterAttachmentData att = _activeCharacter.Attachments[i];
                if (att == null || att.Mesh == null || att.Mesh.Mesh == null)
                    continue;

                Transform bone = ResolveBoneTransform(yandere, att.Bone);
                if (bone == null)
                {
                    Plugin.Log?.LogWarning(
                        $"[ClawdeenController] Could not resolve bone '{att.Bone}' for attachment '{att.Name}' on '{_activeCharacter.Id}'.");
                    continue;
                }

                string goName = $"{AttachmentPrefix}{_activeCharacter.Id}_{att.Name}";
                PurgePrefixedChildren(bone, goName);

                GameObject go = ObjMeshLoader.BuildAccessoryObject(
                    goName,
                    bone,
                    att.Mesh,
                    att.Texture,
                    att.TransparentSubmesh,
                    att.TransparentColor,
                    _activeCharacter.AccentColor);

                go.transform.localPosition = att.LocalPosition;
                go.transform.localEulerAngles = att.LocalEuler;
                go.transform.localScale = att.LocalScale;
                go.SetActive(true);
                _spawnedAttachments.Add(go);
            }
        }

        private Transform ResolveBoneTransform(YandereScript yandere, string boneName)
        {
            if (yandere == null)
                return null;

            string key = string.IsNullOrWhiteSpace(boneName) ? "Head" : boneName.Trim();
            if (_boneCache.TryGetValue(key, out Transform cached) && cached != null)
                return cached;

            Transform resolved = null;
            string lower = key.ToLowerInvariant();

            switch (lower)
            {
                case "head":
                    resolved = yandere.Head != null ? yandere.Head : yandere.transform.Find(PathHead);
                    break;
                case "neck":
                    resolved = (yandere.Head != null && yandere.Head.parent != null)
                        ? yandere.Head.parent
                        : yandere.transform.Find(PathNeck);
                    break;
                case "spine3":
                    resolved = yandere.transform.Find(PathSpine3);
                    break;
                case "spine2":
                    resolved = yandere.transform.Find(PathSpine2);
                    break;
                case "lefthand":
                    resolved = yandere.transform.Find(PathLeftHand);
                    break;
                case "righthand":
                    resolved = yandere.transform.Find(PathRightHand);
                    break;
                default:
                    resolved = yandere.transform.Find(key);
                    break;
            }

            if (resolved == null)
            {
                resolved = FindChildRecursive(yandere.transform, key);
            }

            if (resolved != null)
            {
                _boneCache[key] = resolved;
            }

            return resolved;
        }

        private static Transform FindChildRecursive(Transform root, string targetName)
        {
            if (root == null || string.IsNullOrEmpty(targetName))
                return null;

            var queue = new Queue<Transform>(64);
            queue.Enqueue(root);

            while (queue.Count > 0)
            {
                Transform current = queue.Dequeue();
                if (string.Equals(current.name, targetName, StringComparison.OrdinalIgnoreCase))
                    return current;

                int childCount = current.childCount;
                for (int i = 0; i < childCount; i++)
                {
                    queue.Enqueue(current.GetChild(i));
                }
            }

            return null;
        }

        private void CleanupAttachments()
        {
            for (int i = 0; i < _spawnedAttachments.Count; i++)
            {
                GameObject go = _spawnedAttachments[i];
                DestroyAttachmentObject(ref go);
            }
            _spawnedAttachments.Clear();

            if (_activeYandere != null)
            {
                for (int b = 0; b < KnownBoneNames.Length; b++)
                {
                    Transform bone = ResolveBoneTransform(_activeYandere, KnownBoneNames[b]);
                    if (bone != null)
                        PurgePrefixedChildren(bone, null);
                }

                foreach (KeyValuePair<string, Transform> kv in _boneCache)
                {
                    if (kv.Value != null)
                        PurgePrefixedChildren(kv.Value, null);
                }
            }
        }

        private static void PurgePrefixedChildren(Transform parent, string exactName)
        {
            if (parent == null)
                return;

            for (int i = parent.childCount - 1; i >= 0; i--)
            {
                Transform child = parent.GetChild(i);
                if (child == null)
                    continue;

                bool match = !string.IsNullOrEmpty(exactName)
                    ? string.Equals(child.name, exactName, StringComparison.Ordinal)
                    : child.name.StartsWith(AttachmentPrefix, StringComparison.Ordinal);

                if (match)
                {
                    GameObject staleGo = child.gameObject;
                    DestroyAttachmentObject(ref staleGo);
                }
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

        private static void DestroyAttachmentObject(ref GameObject go)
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

        public void ShowToast(string message)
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
                _toastBgTex.SetPixel(0, 0, new Color(0.11f, 0.05f, 0.16f, 0.90f));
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
