using System;
using System.Collections.Generic;
using UnityEngine;

namespace MonsterHighMod
{
    /// <summary>
    /// Zero-dependency GTA-style radial character selection wheel rendered via Unity OnGUI
    /// with procedurally generated anti-aliased ring/wedge Texture2D assets.
    /// </summary>
    public sealed class RadialMenuUI : MonoBehaviour
    {
        private const int WheelTexSize = 512;
        private const int BadgeTexSize = 128;

        // Normalized radii (in [0..1] where 1.0 = half of WheelTexSize)
        private const float HubOuterNorm = 0.315f;
        private const float RingInnerNorm = 0.365f;
        private const float RingOuterNorm = 0.945f;

        private const int HoverNone = -2;
        private const int HoverCenterHub = -1;

        private ClawdeenController _controller;
        private bool _isOpen;
        private float _openAnim; // 0..1 smooth pop-in

        private CursorLockMode _savedLockState;
        private bool _savedCursorVisible;
        private bool _stateSaved;

        private int _hoveredIndex = HoverNone;
        private int _builtWedgeCount = -1;

        // Procedurally generated anti-aliased textures
        private Texture2D _wheelBaseTex;
        private Texture2D _wedgeHighlightTex;
        private Texture2D _centerHubMaskTex;
        private Texture2D _circleBadgeTex;
        private Texture2D _pillBgTex;

        // Cached GUIStyles
        private GUIStyle _wedgeLabelStyle;
        private GUIStyle _wedgeLabelSelectedStyle;
        private GUIStyle _hubTitleStyle;
        private GUIStyle _hubSubStyle;
        private GUIStyle _bannerTitleStyle;
        private GUIStyle _bannerSubStyle;
        private GUIStyle _hintStyle;
        private GUIStyle _monogramStyle;

        public bool IsOpen => _isOpen;

        public void Initialize(ClawdeenController controller)
        {
            _controller = controller;
        }

        public void NotifyCharactersChanged()
        {
            _builtWedgeCount = -1;
        }

        public void Open()
        {
            if (_isOpen)
                return;

            _savedLockState = Cursor.lockState;
            _savedCursorVisible = Cursor.visible;
            _stateSaved = true;

            _isOpen = true;
            _openAnim = 0.15f;
            _hoveredIndex = HoverNone;

            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;

            Plugin.Log?.LogInfo("[RadialMenuUI] Character wheel opened.");
        }

        public void Close(bool applyHoveredSelection)
        {
            if (!_isOpen)
                return;

            int selection = _hoveredIndex;
            _isOpen = false;
            _openAnim = 0f;
            _hoveredIndex = HoverNone;

            RestoreGameState();

            if (applyHoveredSelection && _controller != null)
            {
                if (selection == HoverCenterHub)
                {
                    _controller.SelectCharacter(null, showToast: true);
                }
                else if (selection >= 0 && selection < _controller.Characters.Count)
                {
                    _controller.SelectCharacter(_controller.Characters[selection], showToast: true);
                }
            }
        }

        private void RestoreGameState()
        {
            Time.timeScale = 1.0f;

            if (_stateSaved)
            {
                Cursor.lockState = _savedLockState;
                Cursor.visible = _savedCursorVisible;
                _stateSaved = false;
            }
        }

        private void OnDisable()
        {
            if (_isOpen || _stateSaved)
            {
                _isOpen = false;
                RestoreGameState();
            }
        }

        private void OnDestroy()
        {
            if (_isOpen || _stateSaved)
            {
                _isOpen = false;
                RestoreGameState();
            }

            DestroyTex(ref _wheelBaseTex);
            DestroyTex(ref _wedgeHighlightTex);
            DestroyTex(ref _centerHubMaskTex);
            DestroyTex(ref _circleBadgeTex);
            DestroyTex(ref _pillBgTex);
        }

        private void Update()
        {
            if (!_isOpen)
                return;

            // Keep cursor unlocked & visible while wheel is open (overrides YanSim camera locks)
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;

            float dt = Mathf.Min(Time.unscaledDeltaTime, 0.1f);
            _openAnim = Mathf.MoveTowards(_openAnim, 1f, dt * 7.5f);

            float targetScale = Plugin.Settings != null
                ? Mathf.Clamp(Plugin.Settings.WheelSlowMoScale.Value, 0.05f, 1.0f)
                : 0.2f;
            Time.timeScale = Mathf.Lerp(Time.timeScale, targetScale, dt * 12f);

            UpdateHoverFromMouse();

            if (Input.GetKeyDown(KeyCode.Escape))
            {
                Close(applyHoveredSelection: false);
                return;
            }

            if (Input.GetMouseButtonDown(0))
            {
                // Click inside hub or wedge -> select; click outside -> cancel/close
                Close(applyHoveredSelection: _hoveredIndex != HoverNone);
            }
        }

        private void UpdateHoverFromMouse()
        {
            int count = _controller != null ? _controller.Characters.Count : 0;
            float wheelDiameter = GetWheelDiameter();
            float half = wheelDiameter * 0.5f;
            float cx = Screen.width * 0.5f;
            float cy = Screen.height * 0.5f;

            float mx = Input.mousePosition.x;
            float my = Screen.height - Input.mousePosition.y;
            float dx = mx - cx;
            float dy = my - cy;
            float dist = Mathf.Sqrt(dx * dx + dy * dy);

            float hubRadius = half * HubOuterNorm;
            float ringInner = half * RingInnerNorm;
            float ringOuter = half * RingOuterNorm * 1.04f; // slight outer forgiveness

            if (dist <= hubRadius)
            {
                _hoveredIndex = HoverCenterHub;
            }
            else if (dist >= ringInner * 0.92f && dist <= ringOuter && count > 0)
            {
                float step = 360f / count;
                float angleDeg = Mathf.Atan2(dx, -dy) * Mathf.Rad2Deg;
                if (angleDeg < 0f)
                    angleDeg += 360f;

                float shifted = (angleDeg + step * 0.5f) % 360f;
                int idx = Mathf.FloorToInt(shifted / step);
                _hoveredIndex = Mathf.Clamp(idx, 0, count - 1);
            }
            else
            {
                _hoveredIndex = HoverNone;
            }
        }

        private void OnGUI()
        {
            if (!_isOpen || _controller == null)
                return;

            IReadOnlyList<CharacterProfile> chars = _controller.Characters;
            int count = chars.Count;

            EnsureTexturesBuilt(count);
            EnsureStylesBuilt();

            float animScale = Mathf.Lerp(0.88f, 1.0f, SmoothStep01(_openAnim));
            float wheelDiameter = GetWheelDiameter() * animScale;
            float half = wheelDiameter * 0.5f;
            float cx = Screen.width * 0.5f;
            float cy = Screen.height * 0.5f;
            var wheelRect = new Rect(cx - half, cy - half, wheelDiameter, wheelDiameter);

            Color prevColor = GUI.color;
            Matrix4x4 prevMatrix = GUI.matrix;

            // Subtle full-screen dark vignette backdrop
            GUI.color = new Color(0.03f, 0.01f, 0.06f, 0.42f * _openAnim);
            GUI.DrawTexture(new Rect(0f, 0f, Screen.width, Screen.height), _pillBgTex);

            // Base wheel ring + hub
            GUI.color = new Color(1f, 1f, 1f, _openAnim);
            GUI.DrawTexture(wheelRect, _wheelBaseTex);

            // Draw active character persistent accent glow (subtle) + hovered wedge bright accent glow
            if (count > 0 && _wedgeHighlightTex != null)
            {
                float step = 360f / count;
                CharacterProfile active = _controller.ActiveCharacter;

                for (int i = 0; i < count; i++)
                {
                    bool isHovered = (_hoveredIndex == i);
                    bool isActive = (active != null && active == chars[i]);
                    if (!isHovered && !isActive)
                        continue;

                    Color accent = chars[i].AccentColor;
                    float alpha = isHovered ? 0.82f * _openAnim : 0.30f * _openAnim;

                    GUI.matrix = prevMatrix;
                    GUIUtility.RotateAroundPivot(i * step, new Vector2(cx, cy));
                    GUI.color = new Color(accent.r, accent.g, accent.b, alpha);
                    GUI.DrawTexture(wheelRect, _wedgeHighlightTex);
                }

                GUI.matrix = prevMatrix;
            }

            // Center hub highlight (hovered or currently Ayano Original)
            bool hubHovered = (_hoveredIndex == HoverCenterHub);
            bool hubActive = (_controller.ActiveCharacter == null);
            if (_centerHubMaskTex != null && (hubHovered || hubActive))
            {
                Color hubTint = hubHovered
                    ? new Color(0.95f, 0.82f, 0.98f, 0.32f * _openAnim)
                    : new Color(0.76f, 0.64f, 0.88f, 0.16f * _openAnim);
                GUI.color = hubTint;
                GUI.DrawTexture(wheelRect, _centerHubMaskTex);
            }

            // Draw each character wedge's icon (or monogram badge) and short label
            GUI.color = new Color(1f, 1f, 1f, _openAnim);
            if (count > 0)
            {
                float step = 360f / count;
                float midNorm = (RingInnerNorm + RingOuterNorm) * 0.5f;
                float midRadius = half * midNorm;
                float iconSize = Mathf.Clamp(wheelDiameter * (count <= 6 ? 0.135f : 0.105f), 42f, 76f);

                for (int i = 0; i < count; i++)
                {
                    CharacterProfile c = chars[i];
                    bool isHovered = (_hoveredIndex == i);
                    bool isActive = (_controller.ActiveCharacter == c);

                    float rad = i * step * Mathf.Deg2Rad;
                    float wx = cx + Mathf.Sin(rad) * midRadius;
                    float wy = cy - Mathf.Cos(rad) * midRadius;

                    float drawIconSize = isHovered ? iconSize * 1.12f : iconSize;
                    var iconRect = new Rect(wx - drawIconSize * 0.5f, wy - drawIconSize * 0.5f - 10f, drawIconSize, drawIconSize);

                    // Accent ring behind icon
                    var ringRect = new Rect(iconRect.x - 3f, iconRect.y - 3f, iconRect.width + 6f, iconRect.height + 6f);
                    Color ringCol = isHovered
                        ? new Color(1f, 1f, 1f, 0.95f * _openAnim)
                        : new Color(c.AccentColor.r, c.AccentColor.g, c.AccentColor.b, (isActive ? 0.95f : 0.65f) * _openAnim);
                    GUI.color = ringCol;
                    GUI.DrawTexture(ringRect, _circleBadgeTex);

                    if (c.Icon != null)
                    {
                        GUI.color = new Color(1f, 1f, 1f, _openAnim);
                        GUI.DrawTexture(iconRect, c.Icon, ScaleMode.ScaleToFit, true);
                    }
                    else
                    {
                        // Stylish circular monogram fallback when icon.png is absent
                        GUI.color = new Color(c.AccentColor.r * 0.45f, c.AccentColor.g * 0.45f, c.AccentColor.b * 0.45f, 0.92f * _openAnim);
                        GUI.DrawTexture(iconRect, _circleBadgeTex);

                        GUI.color = new Color(1f, 1f, 1f, _openAnim);
                        GUI.Label(iconRect, c.GetInitials(), _monogramStyle);
                    }

                    // Character short name under icon
                    GUI.color = new Color(1f, 1f, 1f, _openAnim);
                    var labelRect = new Rect(wx - 70f, iconRect.yMax + 2f, 140f, 22f);
                    GUI.Label(labelRect, ShortLabel(c.DisplayName), isHovered ? _wedgeLabelSelectedStyle : _wedgeLabelStyle);
                }
            }

            // Center Hub Label: Ayano (Original)
            float hubBoxW = half * HubOuterNorm * 1.75f;
            var hubTitleRect = new Rect(cx - hubBoxW * 0.5f, cy - 22f, hubBoxW, 24f);
            var hubSubRect = new Rect(cx - hubBoxW * 0.5f, cy + 2f, hubBoxW, 20f);
            GUI.color = new Color(1f, 1f, 1f, _openAnim);
            GUI.Label(hubTitleRect, "Ayano", _hubTitleStyle);
            GUI.color = hubHovered
                ? new Color(1f, 0.88f, 0.98f, _openAnim)
                : new Color(0.82f, 0.76f, 0.88f, 0.9f * _openAnim);
            GUI.Label(hubSubRect, "(Original)", _hubSubStyle);

            // Top Banner: Hovered (or Active) Character Name + Subtitle
            DrawTopBanner(cx, wheelRect.y - 68f, chars);

            // Bottom Hint Bar
            DrawBottomHint(cx, wheelRect.yMax + 16f, count);

            GUI.matrix = prevMatrix;
            GUI.color = prevColor;
        }

        private void DrawTopBanner(float cx, float topY, IReadOnlyList<CharacterProfile> chars)
        {
            string title;
            string subtitle;
            Color accent;

            if (_hoveredIndex == HoverCenterHub)
            {
                title = "Ayano Aishi";
                subtitle = "Original Vanilla Character";
                accent = new Color(0.92f, 0.82f, 0.98f, 1f);
            }
            else if (_hoveredIndex >= 0 && _hoveredIndex < chars.Count)
            {
                CharacterProfile c = chars[_hoveredIndex];
                title = c.DisplayName;
                subtitle = string.IsNullOrWhiteSpace(c.Subtitle) ? $"ID: {c.Id}" : c.Subtitle;
                accent = c.AccentColor;
            }
            else if (_controller.ActiveCharacter != null)
            {
                CharacterProfile c = _controller.ActiveCharacter;
                title = c.DisplayName;
                subtitle = string.IsNullOrWhiteSpace(c.Subtitle) ? "Currently Active" : $"Active • {c.Subtitle}";
                accent = c.AccentColor;
            }
            else
            {
                title = "Monster High Wheel";
                subtitle = chars.Count > 0 ? "Move mouse over a character to select" : "No Characters/*/character.json found";
                accent = new Color(0.75f, 0.45f, 0.98f, 1f);
            }

            float bannerW = 360f;
            float bannerH = 54f;
            float y = Mathf.Max(14f, topY);
            var bgRect = new Rect(cx - bannerW * 0.5f, y, bannerW, bannerH);

            GUI.color = new Color(0.08f, 0.04f, 0.12f, 0.88f * _openAnim);
            GUI.DrawTexture(bgRect, _pillBgTex);

            // Accent underline
            GUI.color = new Color(accent.r, accent.g, accent.b, 0.95f * _openAnim);
            GUI.DrawTexture(new Rect(bgRect.x, bgRect.yMax - 3f, bgRect.width, 3f), _pillBgTex);

            GUI.color = new Color(1f, 1f, 1f, _openAnim);
            GUI.Label(new Rect(bgRect.x, bgRect.y + 4f, bgRect.width, 26f), title, _bannerTitleStyle);
            GUI.color = new Color(accent.r * 0.55f + 0.45f, accent.g * 0.55f + 0.45f, accent.b * 0.55f + 0.45f, 0.95f * _openAnim);
            GUI.Label(new Rect(bgRect.x, bgRect.y + 28f, bgRect.width, 20f), subtitle, _bannerSubStyle);
        }

        private void DrawBottomHint(float cx, float y, int count)
        {
            string wheelKey = Plugin.Settings != null ? Plugin.Settings.WheelHotkey.Value.ToString() : "F9";
            string hairKey = Plugin.Settings != null ? Plugin.Settings.HairstyleHotkey.Value.ToString() : "F8";
            string reloadKey = Plugin.Settings != null ? Plugin.Settings.ReloadHotkey.Value.ToString() : "F10";
            string hint = $"Left-Click / {wheelKey}: Select   •   Esc: Close   •   {hairKey}: Hairstyle   •   {reloadKey}: Reload ({count})";

            float hintW = 540f;
            float clampedY = Mathf.Min(Screen.height - 34f, y);
            var rect = new Rect(cx - hintW * 0.5f, clampedY, hintW, 24f);

            GUI.color = new Color(0.07f, 0.03f, 0.11f, 0.78f * _openAnim);
            GUI.DrawTexture(rect, _pillBgTex);

            GUI.color = new Color(0.92f, 0.86f, 0.96f, 0.92f * _openAnim);
            GUI.Label(rect, hint, _hintStyle);
        }

        private void EnsureTexturesBuilt(int wedgeCount)
        {
            if (_pillBgTex == null)
            {
                _pillBgTex = new Texture2D(1, 1, TextureFormat.RGBA32, false);
                _pillBgTex.SetPixel(0, 0, Color.white);
                _pillBgTex.Apply();
            }

            if (_circleBadgeTex == null)
            {
                _circleBadgeTex = GenerateCircleTexture(BadgeTexSize);
            }

            if (_centerHubMaskTex == null)
            {
                _centerHubMaskTex = GenerateCenterHubMask(WheelTexSize);
            }

            if (_builtWedgeCount != wedgeCount || _wheelBaseTex == null)
            {
                DestroyTex(ref _wheelBaseTex);
                DestroyTex(ref _wedgeHighlightTex);

                _wheelBaseTex = GenerateWheelBaseTexture(WheelTexSize, wedgeCount);
                if (wedgeCount > 0)
                {
                    _wedgeHighlightTex = GenerateSingleWedgeHighlightTexture(WheelTexSize, wedgeCount);
                }
                _builtWedgeCount = wedgeCount;
            }
        }

        private void EnsureStylesBuilt()
        {
            if (_wedgeLabelStyle != null)
                return;

            _wedgeLabelStyle = new GUIStyle(GUI.skin.label)
            {
                fontSize = 13,
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleCenter
            };
            _wedgeLabelStyle.normal.textColor = new Color(0.92f, 0.90f, 0.96f, 1f);

            _wedgeLabelSelectedStyle = new GUIStyle(_wedgeLabelStyle)
            {
                fontSize = 14
            };
            _wedgeLabelSelectedStyle.normal.textColor = Color.white;

            _hubTitleStyle = new GUIStyle(GUI.skin.label)
            {
                fontSize = 17,
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleCenter
            };
            _hubTitleStyle.normal.textColor = Color.white;

            _hubSubStyle = new GUIStyle(GUI.skin.label)
            {
                fontSize = 12,
                fontStyle = FontStyle.Normal,
                alignment = TextAnchor.MiddleCenter
            };
            _hubSubStyle.normal.textColor = new Color(0.86f, 0.80f, 0.92f, 1f);

            _bannerTitleStyle = new GUIStyle(GUI.skin.label)
            {
                fontSize = 19,
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleCenter
            };
            _bannerTitleStyle.normal.textColor = Color.white;

            _bannerSubStyle = new GUIStyle(GUI.skin.label)
            {
                fontSize = 13,
                fontStyle = FontStyle.Normal,
                alignment = TextAnchor.MiddleCenter
            };
            _bannerSubStyle.normal.textColor = new Color(0.90f, 0.84f, 0.96f, 1f);

            _hintStyle = new GUIStyle(GUI.skin.label)
            {
                fontSize = 12,
                fontStyle = FontStyle.Normal,
                alignment = TextAnchor.MiddleCenter
            };
            _hintStyle.normal.textColor = new Color(0.90f, 0.86f, 0.96f, 1f);

            _monogramStyle = new GUIStyle(GUI.skin.label)
            {
                fontSize = 18,
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleCenter
            };
            _monogramStyle.normal.textColor = Color.white;
        }

        private static Texture2D GenerateWheelBaseTexture(int size, int wedgeCount)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear
            };

            Color32[] pixels = new Color32[size * size];
            float half = size * 0.5f;
            float aa = 1.6f / half; // ~1.6px smooth anti-aliasing in normalized radius units
            float dividerHalfWidthPx = 2.0f;

            float stepRad = wedgeCount > 0 ? (2f * Mathf.PI / wedgeCount) : 0f;

            for (int y = 0; y < size; y++)
            {
                float ny = (y + 0.5f - half) / half;
                int row = y * size;

                for (int x = 0; x < size; x++)
                {
                    float nx = (x + 0.5f - half) / half;
                    float r = Mathf.Sqrt(nx * nx + ny * ny);

                    // Center Hub disc
                    float hubAlpha = 1f - SmoothStep(HubOuterNorm - aa, HubOuterNorm + aa, r);

                    // Outer Ring annulus
                    float ringIn = SmoothStep(RingInnerNorm - aa, RingInnerNorm + aa, r);
                    float ringOut = 1f - SmoothStep(RingOuterNorm - aa, RingOuterNorm + aa, r);
                    float ringAlpha = ringIn * ringOut;

                    // Subtle crisp border highlights on hub & ring edges
                    float hubBorder = BandMask(r, HubOuterNorm - 0.008f, 0.008f, aa);
                    float ringInnerBorder = BandMask(r, RingInnerNorm + 0.005f, 0.006f, aa);
                    float ringOuterBorder = BandMask(r, RingOuterNorm - 0.006f, 0.007f, aa);

                    // Radial divider lines between wedges (in outer ring only)
                    float dividerCut = 1f;
                    if (wedgeCount > 1 && ringAlpha > 0.001f)
                    {
                        float angle = Mathf.Atan2(nx, ny); // clockwise from 12 o'clock (+Y)
                        if (angle < 0f) angle += 2f * Mathf.PI;

                        // Dividers sit at (k + 0.5) * stepRad
                        float shifted = angle + stepRad * 0.5f;
                        float mod = shifted % stepRad;
                        float distToDivAngle = Mathf.Min(mod, stepRad - mod);
                        float distToDivPx = distToDivAngle * r * half;
                        dividerCut = SmoothStep(dividerHalfWidthPx - 0.8f, dividerHalfWidthPx + 0.8f, distToDivPx);
                    }

                    float finalAlpha = Mathf.Max(hubAlpha * 0.88f, ringAlpha * dividerCut * 0.82f);
                    if (finalAlpha <= 0.001f)
                    {
                        pixels[row + x] = new Color32(0, 0, 0, 0);
                        continue;
                    }

                    // Deep obsidian-violet base with subtle radial shading
                    float rCol = Mathf.Lerp(0.08f, 0.13f, r);
                    float gCol = Mathf.Lerp(0.05f, 0.07f, r);
                    float bCol = Mathf.Lerp(0.13f, 0.20f, r);

                    float borderGlow = Mathf.Max(hubBorder, Mathf.Max(ringInnerBorder, ringOuterBorder));
                    rCol = Mathf.Lerp(rCol, 0.72f, borderGlow * 0.65f);
                    gCol = Mathf.Lerp(gCol, 0.56f, borderGlow * 0.65f);
                    bCol = Mathf.Lerp(bCol, 0.86f, borderGlow * 0.65f);
                    finalAlpha = Mathf.Clamp01(Mathf.Max(finalAlpha, borderGlow * 0.75f));

                    pixels[row + x] = new Color32(
                        (byte)Mathf.RoundToInt(rCol * 255f),
                        (byte)Mathf.RoundToInt(gCol * 255f),
                        (byte)Mathf.RoundToInt(bCol * 255f),
                        (byte)Mathf.RoundToInt(finalAlpha * 255f));
                }
            }

            tex.SetPixels32(pixels);
            tex.Apply(false, true);
            return tex;
        }

        private static Texture2D GenerateSingleWedgeHighlightTexture(int size, int wedgeCount)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear
            };

            Color32[] pixels = new Color32[size * size];
            float half = size * 0.5f;
            float aa = 1.6f / half;
            float halfSpanRad = Mathf.PI / wedgeCount;
            float marginPx = 2.4f;

            for (int y = 0; y < size; y++)
            {
                float ny = (y + 0.5f - half) / half;
                int row = y * size;

                for (int x = 0; x < size; x++)
                {
                    float nx = (x + 0.5f - half) / half;
                    float r = Mathf.Sqrt(nx * nx + ny * ny);

                    float ringIn = SmoothStep(RingInnerNorm - aa, RingInnerNorm + aa, r);
                    float ringOut = 1f - SmoothStep(RingOuterNorm + 0.012f - aa, RingOuterNorm + 0.012f + aa, r);
                    float radialMask = ringIn * ringOut;

                    if (radialMask <= 0.001f)
                    {
                        pixels[row + x] = new Color32(255, 255, 255, 0);
                        continue;
                    }

                    float angleMask = 1f;
                    if (wedgeCount > 1)
                    {
                        // Centered at 12 o'clock (+Y): abs(atan2(nx, ny)) <= halfSpanRad
                        float absAngle = Mathf.Abs(Mathf.Atan2(nx, ny));
                        float distInsidePx = (halfSpanRad - absAngle) * r * half;
                        angleMask = SmoothStep(marginPx - 1.0f, marginPx + 1.0f, distInsidePx);
                    }

                    // Stronger glow near outer rim for sleek GTA-style accent arc
                    float rimBoost = SmoothStep(RingOuterNorm - 0.055f, RingOuterNorm - 0.005f, r);
                    float intensity = Mathf.Lerp(0.46f, 1.0f, rimBoost);
                    float alpha = radialMask * angleMask * intensity;

                    pixels[row + x] = new Color32(255, 255, 255, (byte)Mathf.Clamp(Mathf.RoundToInt(alpha * 255f), 0, 255));
                }
            }

            tex.SetPixels32(pixels);
            tex.Apply(false, true);
            return tex;
        }

        private static Texture2D GenerateCenterHubMask(int size)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear
            };

            Color32[] pixels = new Color32[size * size];
            float half = size * 0.5f;
            float aa = 1.6f / half;

            for (int y = 0; y < size; y++)
            {
                float ny = (y + 0.5f - half) / half;
                int row = y * size;
                for (int x = 0; x < size; x++)
                {
                    float nx = (x + 0.5f - half) / half;
                    float r = Mathf.Sqrt(nx * nx + ny * ny);
                    float alpha = 1f - SmoothStep(HubOuterNorm - aa, HubOuterNorm + aa, r);
                    pixels[row + x] = new Color32(255, 255, 255, (byte)Mathf.Clamp(Mathf.RoundToInt(alpha * 255f), 0, 255));
                }
            }

            tex.SetPixels32(pixels);
            tex.Apply(false, true);
            return tex;
        }

        private static Texture2D GenerateCircleTexture(int size)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear
            };

            Color32[] pixels = new Color32[size * size];
            float half = size * 0.5f;
            float aa = 1.8f / half;

            for (int y = 0; y < size; y++)
            {
                float ny = (y + 0.5f - half) / half;
                int row = y * size;
                for (int x = 0; x < size; x++)
                {
                    float nx = (x + 0.5f - half) / half;
                    float r = Mathf.Sqrt(nx * nx + ny * ny);
                    float alpha = 1f - SmoothStep(0.94f - aa, 0.94f + aa, r);
                    pixels[row + x] = new Color32(255, 255, 255, (byte)Mathf.Clamp(Mathf.RoundToInt(alpha * 255f), 0, 255));
                }
            }

            tex.SetPixels32(pixels);
            tex.Apply(false, true);
            return tex;
        }

        private static float GetWheelDiameter()
        {
            return Mathf.Clamp(Mathf.Min(Screen.width, Screen.height) * 0.62f, 360f, 620f);
        }

        private static string ShortLabel(string displayName)
        {
            if (string.IsNullOrWhiteSpace(displayName))
                return string.Empty;

            int space = displayName.IndexOf(' ');
            return space > 0 ? displayName.Substring(0, space) : displayName;
        }

        private static float BandMask(float value, float center, float halfWidth, float aa)
        {
            float d = Mathf.Abs(value - center);
            return 1f - SmoothStep(halfWidth - aa, halfWidth + aa, d);
        }

        private static float SmoothStep(float edge0, float edge1, float x)
        {
            float t = Mathf.Clamp01((x - edge0) / Mathf.Max(edge1 - edge0, 1e-5f));
            return t * t * (3f - 2f * t);
        }

        private static float SmoothStep01(float x)
        {
            float t = Mathf.Clamp01(x);
            return t * t * (3f - 2f * t);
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
}
