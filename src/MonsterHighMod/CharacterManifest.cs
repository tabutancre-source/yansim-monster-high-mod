using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace MonsterHighMod
{
    [Serializable]
    public sealed class CharacterManifestDto
    {
        public string id = string.Empty;
        public string displayName = string.Empty;
        public string subtitle = string.Empty;
        public string accentColorHex = "#A855F7";
        public int defaultHairstyleId = -1;
        public string iconPath = string.Empty;
        public string skinTintHex = string.Empty;
        public string garmentTintHex = string.Empty;
        public string eyeColorHex = string.Empty;
        public string leftEyeColorHex = string.Empty;
        public string rightEyeColorHex = string.Empty;
        public TextureManifestDto textures = new TextureManifestDto();
        public AttachmentManifestDto[] attachments = Array.Empty<AttachmentManifestDto>();
    }

    [Serializable]
    public sealed class TextureManifestDto
    {
        public string face = string.Empty;
        public string uniform = string.Empty;
        public string sweater = string.Empty;
        public string blazer = string.Empty;
        public string gym = string.Empty;
        public string swimsuit = string.Empty;
        public string nude = string.Empty;
        public string skin = string.Empty;
        public string hair = string.Empty;
    }

    [Serializable]
    public sealed class AttachmentManifestDto
    {
        public string name = string.Empty;
        public string meshPath = string.Empty;
        public string texturePath = string.Empty;
        public string bone = "Head";
        public float[] localPosition;
        public float[] localEuler;
        public float[] localScale;
        public string transparentSubmesh = string.Empty;
        public string transparentColorHex = string.Empty;
    }

    public sealed class CharacterAttachmentData
    {
        public string Name;
        public string Bone;
        public Vector3 LocalPosition;
        public Vector3 LocalEuler;
        public Vector3 LocalScale;
        public string TransparentSubmesh;
        public Color? TransparentColor;
        public ObjMeshResult Mesh;
        public Texture2D Texture;

        public void Dispose()
        {
            if (Mesh != null)
            {
                if (Mesh.Mesh != null)
                {
                    UnityEngine.Object.Destroy(Mesh.Mesh);
                    Mesh.Mesh = null;
                }
                Mesh = null;
            }

            if (Texture != null)
            {
                UnityEngine.Object.Destroy(Texture);
                Texture = null;
            }
        }
    }

    public sealed class CharacterProfile
    {
        public string Id;
        public string DisplayName;
        public string Subtitle;
        public string RootDir;
        public Color AccentColor;
        public Color SkinTint;
        public Color GarmentTint;
        public Color? EyeColor;
        public Color? LeftEyeColor;
        public Color? RightEyeColor;
        public int DefaultHairstyleId;

        public Texture2D Icon;
        public Texture2D Face;
        public Texture2D Uniform;
        public Texture2D Sweater;
        public Texture2D Blazer;
        public Texture2D Gym;
        public Texture2D Swimsuit;
        public Texture2D Nude;
        public Texture2D Skin;
        public Texture2D Hair;

        public readonly List<CharacterAttachmentData> Attachments = new List<CharacterAttachmentData>();

        public string GetInitials()
        {
            if (string.IsNullOrWhiteSpace(DisplayName))
                return "?";

            string[] parts = DisplayName.Split(new[] { ' ', '-', '_' }, StringSplitOptions.RemoveEmptyEntries);
            if (parts.Length >= 2)
                return (char.ToUpperInvariant(parts[0][0]).ToString() + char.ToUpperInvariant(parts[1][0]));

            return parts[0].Length >= 2
                ? parts[0].Substring(0, 2).ToUpperInvariant()
                : parts[0].ToUpperInvariant();
        }

        public void Dispose()
        {
            DestroyTex(ref Icon);
            DestroyTex(ref Face);
            DestroyTex(ref Uniform);
            DestroyTex(ref Sweater);
            DestroyTex(ref Blazer);
            DestroyTex(ref Gym);
            DestroyTex(ref Swimsuit);
            DestroyTex(ref Nude);
            DestroyTex(ref Skin);
            DestroyTex(ref Hair);

            for (int i = 0; i < Attachments.Count; i++)
            {
                Attachments[i]?.Dispose();
            }
            Attachments.Clear();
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

    /// <summary>
    /// Discovers and loads Characters/&lt;id&gt;/character.json packs dynamically at runtime.
    /// </summary>
    public static class CharacterLoader
    {
        public static List<CharacterProfile> DiscoverAndLoadAll(string charactersRootDir)
        {
            var results = new List<CharacterProfile>();
            if (string.IsNullOrEmpty(charactersRootDir) || !Directory.Exists(charactersRootDir))
            {
                Plugin.Log?.LogWarning($"[CharacterLoader] Characters directory not found: {charactersRootDir}");
                return results;
            }

            string[] subDirs;
            try
            {
                subDirs = Directory.GetDirectories(charactersRootDir);
                Array.Sort(subDirs, StringComparer.OrdinalIgnoreCase);
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[CharacterLoader] Failed scanning '{charactersRootDir}': {ex.Message}");
                return results;
            }

            var seenIds = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            for (int i = 0; i < subDirs.Length; i++)
            {
                string dir = subDirs[i];
                string manifestPath = Path.Combine(dir, "character.json");
                if (!File.Exists(manifestPath))
                    continue;

                CharacterProfile profile = LoadCharacterFolder(dir, manifestPath);
                if (profile == null)
                    continue;

                if (seenIds.Contains(profile.Id))
                {
                    Plugin.Log?.LogWarning($"[CharacterLoader] Duplicate character id '{profile.Id}' in '{dir}'; skipping.");
                    profile.Dispose();
                    continue;
                }

                seenIds.Add(profile.Id);
                results.Add(profile);
            }

            Plugin.Log?.LogInfo($"[CharacterLoader] Discovered {results.Count} character pack(s) in '{charactersRootDir}'.");
            return results;
        }

        private static CharacterProfile LoadCharacterFolder(string charDir, string manifestPath)
        {
            try
            {
                string json = File.ReadAllText(manifestPath);
                CharacterManifestDto dto = JsonUtility.FromJson<CharacterManifestDto>(json);
                if (dto == null)
                {
                    Plugin.Log?.LogWarning($"[CharacterLoader] Failed to parse JSON: {manifestPath}");
                    return null;
                }

                string folderName = Path.GetFileName(charDir);
                string id = string.IsNullOrWhiteSpace(dto.id) ? folderName : dto.id.Trim();
                string displayName = string.IsNullOrWhiteSpace(dto.displayName) ? id : dto.displayName.Trim();
                Color accent = ParseHexColor(dto.accentColorHex, new Color(0.66f, 0.33f, 0.97f, 1f));
                Color skinTint = ParseHexColor(dto.skinTintHex, new Color(0.85f, 0.72f, 0.65f, 1f));
                Color garmentTint = ParseHexColor(dto.garmentTintHex, accent);

                var profile = new CharacterProfile
                {
                    Id = id,
                    DisplayName = displayName,
                    Subtitle = dto.subtitle ?? string.Empty,
                    RootDir = charDir,
                    AccentColor = accent,
                    SkinTint = skinTint,
                    GarmentTint = garmentTint,
                    EyeColor = ParseOptionalHexColor(dto.eyeColorHex),
                    LeftEyeColor = ParseOptionalHexColor(dto.leftEyeColorHex),
                    RightEyeColor = ParseOptionalHexColor(dto.rightEyeColorHex),
                    DefaultHairstyleId = dto.defaultHairstyleId
                };

                // UI icons use Clamp; all 3D character/accessory textures MUST use Repeat because
                // YanSim female head/face/eye submeshes have negative U coordinates (u in [-0.994, -0.013])!
                profile.Icon = LoadPngRelative(charDir, dto.iconPath, id + "_icon", mipChain: false, wrapRepeat: false);

                if (dto.textures != null)
                {
                    profile.Face = LoadPngRelative(charDir, dto.textures.face, id + "_face");
                    profile.Uniform = LoadPngRelative(charDir, dto.textures.uniform, id + "_uniform");
                    profile.Sweater = LoadPngRelative(charDir, dto.textures.sweater, id + "_sweater");
                    profile.Blazer = LoadPngRelative(charDir, dto.textures.blazer, id + "_blazer");
                    profile.Gym = LoadPngRelative(charDir, dto.textures.gym, id + "_gym");
                    profile.Swimsuit = LoadPngRelative(charDir, dto.textures.swimsuit, id + "_swimsuit");
                    profile.Nude = LoadPngRelative(charDir, dto.textures.nude, id + "_nude");
                    profile.Skin = LoadPngRelative(charDir, dto.textures.skin, id + "_skin");
                    profile.Hair = LoadPngRelative(charDir, dto.textures.hair, id + "_hair");
                }

                if (dto.attachments != null)
                {
                    for (int a = 0; a < dto.attachments.Length; a++)
                    {
                        AttachmentManifestDto attDto = dto.attachments[a];
                        if (attDto == null || string.IsNullOrWhiteSpace(attDto.meshPath))
                            continue;

                        string meshFull = ResolveRelativePath(charDir, attDto.meshPath);
                        ObjMeshResult meshResult = ObjMeshLoader.LoadFromFile(meshFull);
                        if (meshResult == null)
                            continue;

                        string attName = string.IsNullOrWhiteSpace(attDto.name)
                            ? Path.GetFileNameWithoutExtension(attDto.meshPath)
                            : attDto.name.Trim();

                        Color? transColor = null;
                        if (!string.IsNullOrWhiteSpace(attDto.transparentColorHex) &&
                            ColorUtility.TryParseHtmlString(attDto.transparentColorHex.Trim(), out Color parsedTrans))
                        {
                            transColor = parsedTrans;
                        }

                        var attData = new CharacterAttachmentData
                        {
                            Name = attName,
                            Bone = string.IsNullOrWhiteSpace(attDto.bone) ? "Head" : attDto.bone.Trim(),
                            LocalPosition = ToVector3(attDto.localPosition, Vector3.zero),
                            LocalEuler = ToVector3(attDto.localEuler, Vector3.zero),
                            LocalScale = ToVector3(attDto.localScale, Vector3.one),
                            TransparentSubmesh = attDto.transparentSubmesh ?? string.Empty,
                            TransparentColor = transColor,
                            Mesh = meshResult,
                            Texture = LoadPngRelative(charDir, attDto.texturePath, $"{id}_{attName}_tex")
                        };

                        profile.Attachments.Add(attData);
                    }
                }

                Plugin.Log?.LogInfo(
                    $"[CharacterLoader] Loaded '{profile.DisplayName}' (id='{profile.Id}', attachments={profile.Attachments.Count}, icon={(profile.Icon != null ? "yes" : "no")}).");
                return profile;
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[CharacterLoader] Error loading '{manifestPath}': {ex}");
                return null;
            }
        }

        public static string ResolveRelativePath(string baseDir, string relativePath)
        {
            if (string.IsNullOrWhiteSpace(relativePath))
                return string.Empty;

            string normalized = relativePath
                .Trim()
                .Replace('/', Path.DirectorySeparatorChar)
                .Replace('\\', Path.DirectorySeparatorChar);

            if (Path.IsPathRooted(normalized))
                return normalized;

            return Path.GetFullPath(Path.Combine(baseDir, normalized));
        }

        private static Texture2D LoadPngRelative(string baseDir, string relativePath, string texTag, bool mipChain = true, bool wrapRepeat = true)
        {
            if (string.IsNullOrWhiteSpace(relativePath))
                return null;

            string fullPath = ResolveRelativePath(baseDir, relativePath);
            if (!File.Exists(fullPath))
            {
                Plugin.Log?.LogWarning($"[CharacterLoader] Missing texture '{relativePath}' (resolved: '{fullPath}').");
                return null;
            }

            try
            {
                byte[] bytes = File.ReadAllBytes(fullPath);
                var tex = new Texture2D(2, 2, TextureFormat.RGBA32, mipChain);
                if (ImageConversion.LoadImage(tex, bytes, markNonReadable: false))
                {
                    tex.name = "MonsterHighMod_" + texTag;
                    tex.wrapMode = wrapRepeat ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
                    tex.filterMode = FilterMode.Bilinear;
                    return tex;
                }
                UnityEngine.Object.Destroy(tex);
                return null;
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[CharacterLoader] Failed loading PNG '{fullPath}': {ex.Message}");
                return null;
            }
        }

        private static Color? ParseOptionalHexColor(string hex)
        {
            if (string.IsNullOrWhiteSpace(hex))
                return null;

            string trimmed = hex.Trim();
            if (!trimmed.StartsWith("#", StringComparison.Ordinal))
                trimmed = "#" + trimmed;

            return ColorUtility.TryParseHtmlString(trimmed, out Color parsed) ? parsed : (Color?)null;
        }

        private static Vector3 ToVector3(float[] values, Vector3 fallback)
        {
            if (values == null || values.Length == 0)
                return fallback;
            if (values.Length == 1)
                return new Vector3(values[0], values[0], values[0]);
            if (values.Length >= 3)
                return new Vector3(values[0], values[1], values[2]);
            return fallback;
        }

        private static Color ParseHexColor(string hex, Color fallback)
        {
            if (string.IsNullOrWhiteSpace(hex))
                return fallback;

            string trimmed = hex.Trim();
            if (!trimmed.StartsWith("#", StringComparison.Ordinal))
                trimmed = "#" + trimmed;

            return ColorUtility.TryParseHtmlString(trimmed, out Color parsed) ? parsed : fallback;
        }
    }
}
