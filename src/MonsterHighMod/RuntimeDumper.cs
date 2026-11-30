using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MonsterHighMod
{
    /// <summary>
    /// Writes runtime_dump.json and exports non-readable GPU textures to DumpedUVs/
    /// on the first frame YandereScript is encountered.
    /// </summary>
    public static class RuntimeDumper
    {
        private static bool _hasDumpedThisSession;

        public static void TryDumpOnce(YandereScript yandere)
        {
            if (_hasDumpedThisSession || yandere == null)
                return;

            if (Plugin.Settings != null && !Plugin.Settings.DumpRuntimeDiagnostics.Value)
                return;

            _hasDumpedThisSession = true;

            try
            {
                string rootDir = Plugin.PluginRootDir;
                if (string.IsNullOrEmpty(rootDir))
                    return;

                Directory.CreateDirectory(rootDir);
                string dumpJsonPath = Path.Combine(rootDir, "runtime_dump.json");
                string uvDir = Path.Combine(rootDir, "DumpedUVs");
                Directory.CreateDirectory(uvDir);

                var sb = new StringBuilder(4096);
                sb.AppendLine("{");
                sb.Append("  \"scene\": ").Append(JsonString(SceneManager.GetActiveScene().name)).AppendLine(",");
                sb.Append("  \"schoolwear\": ").Append(yandere.Schoolwear).AppendLine(",");
                sb.Append("  \"hairstyle\": ").Append(yandere.Hairstyle).AppendLine(",");

                Transform head = yandere.Head;
                sb.Append("  \"headPath\": ").Append(JsonString(GetTransformPath(head, yandere.transform))).AppendLine(",");

                sb.Append("  \"memeGlasses\": ");
                AppendGameObjectTransformJson(sb, yandere.MemeGlasses, yandere.transform);
                sb.AppendLine(",");

                sb.Append("  \"konGlasses\": ");
                AppendGameObjectTransformJson(sb, yandere.KONGlasses, yandere.transform);
                sb.AppendLine(",");

                // Shared materials & UV export
                sb.AppendLine("  \"myRendererMaterials\": [");
                if (yandere.MyRenderer != null && yandere.MyRenderer.sharedMaterials != null)
                {
                    Material[] mats = yandere.MyRenderer.sharedMaterials;
                    var dumpedTexNames = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

                    for (int i = 0; i < mats.Length; i++)
                    {
                        Material m = mats[i];
                        string matName = m != null ? m.name : "<null>";
                        string shaderName = (m != null && m.shader != null) ? m.shader.name : "<null>";
                        Texture mainTex = m != null ? m.mainTexture : null;
                        string texName = mainTex != null ? mainTex.name : "<null>";
                        int width = mainTex != null ? mainTex.width : 0;
                        int height = mainTex != null ? mainTex.height : 0;

                        sb.Append("    { ");
                        sb.Append("\"index\": ").Append(i).Append(", ");
                        sb.Append("\"materialName\": ").Append(JsonString(matName)).Append(", ");
                        sb.Append("\"shaderName\": ").Append(JsonString(shaderName)).Append(", ");
                        sb.Append("\"mainTextureName\": ").Append(JsonString(texName)).Append(", ");
                        sb.Append("\"width\": ").Append(width).Append(", ");
                        sb.Append("\"height\": ").Append(height);
                        sb.Append(" }");
                        if (i < mats.Length - 1)
                            sb.Append(",");
                        sb.AppendLine();

                        if (mainTex != null)
                        {
                            string safeName = SanitizeFileName($"slot{i}_{texName}");
                            if (dumpedTexNames.Add(safeName))
                            {
                                string pngPath = Path.Combine(uvDir, safeName + ".png");
                                if (!File.Exists(pngPath))
                                {
                                    DumpTextureToPng(mainTex, pngPath);
                                }
                            }
                        }
                    }
                }
                sb.AppendLine("  ],");

                // Hairstyles array
                sb.AppendLine("  \"hairstyles\": [");
                if (yandere.Hairstyles != null)
                {
                    for (int i = 0; i < yandere.Hairstyles.Length; i++)
                    {
                        GameObject hairObj = yandere.Hairstyles[i];
                        string name = hairObj != null ? hairObj.name : "<null>";
                        sb.Append("    { \"index\": ").Append(i).Append(", \"name\": ").Append(JsonString(name)).Append(" }");
                        if (i < yandere.Hairstyles.Length - 1)
                            sb.Append(",");
                        sb.AppendLine();
                    }
                }
                sb.AppendLine("  ]");
                sb.AppendLine("}");

                File.WriteAllText(dumpJsonPath, sb.ToString(), Encoding.UTF8);
                Plugin.Log?.LogInfo($"[RuntimeDumper] Wrote diagnostics to {dumpJsonPath}");
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[RuntimeDumper] Failed during runtime dump: {ex.Message}");
            }
        }

        public static Texture2D CopyTextureReadable(Texture source)
        {
            if (source == null || source.width <= 0 || source.height <= 0)
                return null;

            RenderTexture prevActive = RenderTexture.active;
            RenderTexture rt = RenderTexture.GetTemporary(
                source.width,
                source.height,
                0,
                RenderTextureFormat.ARGB32,
                RenderTextureReadWrite.sRGB);

            try
            {
                Graphics.Blit(source, rt);
                RenderTexture.active = rt;

                var readable = new Texture2D(source.width, source.height, TextureFormat.RGBA32, false);
                readable.ReadPixels(new Rect(0, 0, source.width, source.height), 0, 0);
                readable.Apply(false, false);
                readable.name = source.name + "_ReadableCopy";
                return readable;
            }
            finally
            {
                RenderTexture.active = prevActive;
                RenderTexture.ReleaseTemporary(rt);
            }
        }

        private static void DumpTextureToPng(Texture tex, string outputPath)
        {
            Texture2D readable = null;
            try
            {
                readable = CopyTextureReadable(tex);
                if (readable == null)
                    return;

                byte[] pngBytes = ImageConversion.EncodeToPNG(readable);
                if (pngBytes != null && pngBytes.Length > 0)
                {
                    File.WriteAllBytes(outputPath, pngBytes);
                }
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogWarning($"[RuntimeDumper] Could not dump texture '{tex.name}': {ex.Message}");
            }
            finally
            {
                if (readable != null)
                    UnityEngine.Object.Destroy(readable);
            }
        }

        private static void AppendGameObjectTransformJson(StringBuilder sb, GameObject go, Transform root)
        {
            if (go == null)
            {
                sb.Append("null");
                return;
            }

            Transform t = go.transform;
            Vector3 p = t.localPosition;
            Vector3 r = t.localEulerAngles;
            Vector3 s = t.localScale;

            sb.Append("{ ");
            sb.Append("\"name\": ").Append(JsonString(go.name)).Append(", ");
            sb.Append("\"path\": ").Append(JsonString(GetTransformPath(t, root))).Append(", ");
            sb.Append("\"localPosition\": ").Append(FormatVec3(p)).Append(", ");
            sb.Append("\"localEulerAngles\": ").Append(FormatVec3(r)).Append(", ");
            sb.Append("\"localScale\": ").Append(FormatVec3(s));
            sb.Append(" }");
        }

        private static string FormatVec3(Vector3 v)
        {
            return string.Format(
                CultureInfo.InvariantCulture,
                "[{0:F4}, {1:F4}, {2:F4}]",
                v.x, v.y, v.z);
        }

        public static string GetTransformPath(Transform target, Transform stopAt)
        {
            if (target == null)
                return "<null>";

            var stack = new Stack<string>();
            Transform cur = target;
            while (cur != null && cur != stopAt)
            {
                stack.Push(cur.name);
                cur = cur.parent;
            }
            return string.Join("/", stack);
        }

        private static string SanitizeFileName(string name)
        {
            if (string.IsNullOrEmpty(name))
                return "unnamed";

            char[] invalid = Path.GetInvalidFileNameChars();
            var sb = new StringBuilder(name.Length);
            for (int i = 0; i < name.Length; i++)
            {
                char c = name[i];
                bool bad = Array.IndexOf(invalid, c) >= 0 || c == ' ';
                sb.Append(bad ? '_' : c);
            }
            return sb.ToString();
        }

        private static string JsonString(string value)
        {
            if (value == null)
                return "null";

            var sb = new StringBuilder(value.Length + 2);
            sb.Append('"');
            for (int i = 0; i < value.Length; i++)
            {
                char c = value[i];
                switch (c)
                {
                    case '\\': sb.Append("\\\\"); break;
                    case '"': sb.Append("\\\""); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default: sb.Append(c); break;
                }
            }
            sb.Append('"');
            return sb.ToString();
        }
    }
}
