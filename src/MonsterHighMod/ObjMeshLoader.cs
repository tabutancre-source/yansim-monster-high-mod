using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace MonsterHighMod
{
    public sealed class ObjMeshResult
    {
        public Mesh Mesh;
        public string[] MaterialNames;
    }

    /// <summary>
    /// Pure C# runtime Wavefront .obj parser with zero external dependencies.
    /// Supports v, vt, vn, f (triangles, quads, n-gons via fan triangulation),
    /// negative indices, v/vt/vn, v//vn, v/vt, v, and usemtl submeshes.
    /// </summary>
    public static class ObjMeshLoader
    {
        private struct VertexKey : IEquatable<VertexKey>
        {
            public readonly int V;
            public readonly int Vt;
            public readonly int Vn;

            public VertexKey(int v, int vt, int vn)
            {
                V = v;
                Vt = vt;
                Vn = vn;
            }

            public bool Equals(VertexKey other) => V == other.V && Vt == other.Vt && Vn == other.Vn;
            public override bool Equals(object obj) => obj is VertexKey other && Equals(other);

            public override int GetHashCode()
            {
                unchecked
                {
                    int hash = 17;
                    hash = hash * 31 + V;
                    hash = hash * 31 + Vt;
                    hash = hash * 31 + Vn;
                    return hash;
                }
            }
        }

        public static ObjMeshResult LoadFromFile(string filePath)
        {
            if (string.IsNullOrEmpty(filePath) || !File.Exists(filePath))
            {
                Plugin.Log?.LogWarning($"[ObjMeshLoader] File not found: {filePath}");
                return null;
            }

            try
            {
                string[] lines = File.ReadAllLines(filePath);
                return Parse(lines, Path.GetFileNameWithoutExtension(filePath));
            }
            catch (Exception ex)
            {
                Plugin.Log?.LogError($"[ObjMeshLoader] Failed loading '{filePath}': {ex}");
                return null;
            }
        }

        public static ObjMeshResult Parse(string[] lines, string meshName)
        {
            var rawPositions = new List<Vector3>(512);
            var rawUVs = new List<Vector2>(512);
            var rawNormals = new List<Vector3>(512);

            var outPositions = new List<Vector3>(1024);
            var outUVs = new List<Vector2>(1024);
            var outNormals = new List<Vector3>(1024);
            var vertexMap = new Dictionary<VertexKey, int>(1024);

            var submeshNames = new List<string>();
            var submeshTriangles = new List<List<int>>();
            var materialToSubmesh = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);

            int currentSubmesh = GetOrCreateSubmesh("default", submeshNames, submeshTriangles, materialToSubmesh);
            bool anyNormalSupplied = false;
            bool anyUvSupplied = false;

            var faceIndices = new List<int>(8);

            for (int lineIdx = 0; lineIdx < lines.Length; lineIdx++)
            {
                string line = lines[lineIdx];
                if (string.IsNullOrWhiteSpace(line))
                    continue;

                line = line.Trim();
                if (line.Length == 0 || line[0] == '#')
                    continue;

                if (line.StartsWith("v ", StringComparison.Ordinal))
                {
                    string[] parts = SplitWhitespace(line);
                    if (parts.Length >= 4 &&
                        TryParseFloat(parts[1], out float x) &&
                        TryParseFloat(parts[2], out float y) &&
                        TryParseFloat(parts[3], out float z))
                    {
                        rawPositions.Add(new Vector3(x, y, z));
                    }
                }
                else if (line.StartsWith("vt ", StringComparison.Ordinal))
                {
                    string[] parts = SplitWhitespace(line);
                    if (parts.Length >= 3 &&
                        TryParseFloat(parts[1], out float u) &&
                        TryParseFloat(parts[2], out float v))
                    {
                        rawUVs.Add(new Vector2(u, v));
                        anyUvSupplied = true;
                    }
                }
                else if (line.StartsWith("vn ", StringComparison.Ordinal))
                {
                    string[] parts = SplitWhitespace(line);
                    if (parts.Length >= 4 &&
                        TryParseFloat(parts[1], out float nx) &&
                        TryParseFloat(parts[2], out float ny) &&
                        TryParseFloat(parts[3], out float nz))
                    {
                        rawNormals.Add(new Vector3(nx, ny, nz).normalized);
                        anyNormalSupplied = true;
                    }
                }
                else if (line.StartsWith("usemtl ", StringComparison.Ordinal))
                {
                    string matName = line.Substring(7).Trim();
                    if (string.IsNullOrEmpty(matName))
                        matName = "default";
                    currentSubmesh = GetOrCreateSubmesh(matName, submeshNames, submeshTriangles, materialToSubmesh);
                }
                else if (line.StartsWith("f ", StringComparison.Ordinal))
                {
                    string[] parts = SplitWhitespace(line);
                    if (parts.Length < 4)
                        continue;

                    faceIndices.Clear();
                    for (int i = 1; i < parts.Length; i++)
                    {
                        int vi = -1, ti = -1, ni = -1;
                        ParseFaceToken(parts[i], rawPositions.Count, rawUVs.Count, rawNormals.Count, out vi, out ti, out ni);
                        if (vi < 0 || vi >= rawPositions.Count)
                            continue;

                        var key = new VertexKey(vi, ti, ni);
                        if (!vertexMap.TryGetValue(key, out int outIdx))
                        {
                            outIdx = outPositions.Count;
                            vertexMap[key] = outIdx;
                            outPositions.Add(rawPositions[vi]);
                            outUVs.Add(ti >= 0 && ti < rawUVs.Count ? rawUVs[ti] : Vector2.zero);
                            outNormals.Add(ni >= 0 && ni < rawNormals.Count ? rawNormals[ni] : Vector3.up);
                        }
                        faceIndices.Add(outIdx);
                    }

                    if (faceIndices.Count < 3)
                        continue;

                    List<int> tris = submeshTriangles[currentSubmesh];
                    int v0 = faceIndices[0];
                    for (int i = 1; i < faceIndices.Count - 1; i++)
                    {
                        tris.Add(v0);
                        tris.Add(faceIndices[i]);
                        tris.Add(faceIndices[i + 1]);
                    }
                }
            }

            if (outPositions.Count == 0)
            {
                Plugin.Log?.LogWarning($"[ObjMeshLoader] Mesh '{meshName}' contained zero vertices.");
                return null;
            }

            // Filter out empty submeshes (e.g. "default" if usemtl appeared before first face)
            var activeNames = new List<string>();
            var activeSubmeshes = new List<List<int>>();
            for (int i = 0; i < submeshTriangles.Count; i++)
            {
                if (submeshTriangles[i].Count > 0)
                {
                    activeNames.Add(submeshNames[i]);
                    activeSubmeshes.Add(submeshTriangles[i]);
                }
            }

            if (activeSubmeshes.Count == 0)
                return null;

            var mesh = new Mesh
            {
                name = meshName
            };

            if (outPositions.Count > 65535)
                mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;

            mesh.SetVertices(outPositions);
            if (anyUvSupplied)
                mesh.SetUVs(0, outUVs);
            if (anyNormalSupplied)
                mesh.SetNormals(outNormals);

            mesh.subMeshCount = activeSubmeshes.Count;
            for (int s = 0; s < activeSubmeshes.Count; s++)
            {
                mesh.SetTriangles(activeSubmeshes[s], s);
            }

            if (!anyNormalSupplied)
                mesh.RecalculateNormals();

            mesh.RecalculateBounds();

            return new ObjMeshResult
            {
                Mesh = mesh,
                MaterialNames = activeNames.ToArray()
            };
        }

        /// <summary>
        /// Resolves a clean lit/toon-compatible shader for 3D accessories that never washes out to white.
        /// </summary>
        public static Shader ResolveAccessoryShader()
        {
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

        /// <summary>
        /// Instantiates a 3D accessory GameObject parented to a character bone, binding texturePath cleanly
        /// with Color.white and matte/satin Standard properties (or transparent lens shader when matched).
        /// </summary>
        public static GameObject BuildAccessoryObject(
            string objectName,
            Transform parent,
            ObjMeshResult meshResult,
            Texture2D mainTex,
            string transparentSubmesh,
            Color? transparentColor,
            Color fallbackColor)
        {
            var go = new GameObject(objectName);
            go.transform.SetParent(parent, false);

            var filter = go.AddComponent<MeshFilter>();
            filter.sharedMesh = meshResult.Mesh;

            var renderer = go.AddComponent<MeshRenderer>();
            int subCount = meshResult.MaterialNames != null && meshResult.MaterialNames.Length > 0
                ? meshResult.MaterialNames.Length
                : 1;

            Shader opaqueShader = ResolveAccessoryShader();
            var mats = new Material[subCount];

            for (int i = 0; i < subCount; i++)
            {
                string subName = meshResult.MaterialNames != null && i < meshResult.MaterialNames.Length
                    ? meshResult.MaterialNames[i]
                    : "default";

                var mat = new Material(opaqueShader)
                {
                    name = $"{objectName}_Mat_{subName}"
                };

                string lower = subName.ToLowerInvariant();
                bool isTransparent =
                    (!string.IsNullOrWhiteSpace(transparentSubmesh) &&
                     lower.IndexOf(transparentSubmesh.Trim(), StringComparison.OrdinalIgnoreCase) >= 0) ||
                    lower.Contains("lens");

                if (isTransparent)
                {
                    Shader transShader = Shader.Find("Legacy Shaders/Transparent/Diffuse")
                        ?? Shader.Find("Sprites/Default")
                        ?? Shader.Find("Unlit/Transparent")
                        ?? opaqueShader;
                    mat.shader = transShader;
                    if (transparentColor.HasValue)
                    {
                        mat.color = transparentColor.Value;
                    }
                    else
                    {
                        mat.color = lower.Contains("pink")
                            ? new Color(0.98f, 0.36f, 0.68f, 0.26f)
                            : new Color(0.78f, 0.64f, 0.96f, 0.26f);
                    }
                    mat.renderQueue = 3000;
                }
                else
                {
                    // Bind texturePath cleanly with Color.white so textured accessories NEVER wash out white
                    if (mainTex != null)
                    {
                        mat.color = Color.white;
                        mat.mainTexture = mainTex;
                        if (mat.HasProperty("_MainTex"))
                            mat.SetTexture("_MainTex", mainTex);
                    }
                    else
                    {
                        mat.color = fallbackColor;
                    }

                    // Matte/satin finish by default (metallic=0, glossiness=0.1); subtle sheen on metallic submeshes
                    bool isMetallic = lower.Contains("gold") || lower.Contains("silver") ||
                                      lower.Contains("metal") || lower.Contains("hoop") ||
                                      lower.Contains("bolt") || lower.Contains("buckle") ||
                                      lower.Contains("diadem") || lower.Contains("tiara") ||
                                      lower.Contains("crown");
                    float metallic = isMetallic ? 0.35f : 0.0f;
                    float glossiness = isMetallic ? 0.55f : 0.10f;

                    if (mat.HasProperty("_Metallic"))
                        mat.SetFloat("_Metallic", metallic);
                    if (mat.HasProperty("_Glossiness"))
                        mat.SetFloat("_Glossiness", glossiness);
                    if (mat.HasProperty("_Smoothness"))
                        mat.SetFloat("_Smoothness", glossiness);
                }

                mats[i] = mat;
            }

            renderer.sharedMaterials = mats;
            return go;
        }

        private static int GetOrCreateSubmesh(
            string matName,
            List<string> names,
            List<List<int>> triangles,
            Dictionary<string, int> lookup)
        {
            if (lookup.TryGetValue(matName, out int existing))
                return existing;

            int idx = names.Count;
            names.Add(matName);
            triangles.Add(new List<int>(512));
            lookup[matName] = idx;
            return idx;
        }

        private static void ParseFaceToken(
            string token,
            int vCount,
            int vtCount,
            int vnCount,
            out int vi,
            out int ti,
            out int ni)
        {
            vi = -1;
            ti = -1;
            ni = -1;

            string[] segs = token.Split('/');
            if (segs.Length >= 1 && int.TryParse(segs[0], NumberStyles.Integer, CultureInfo.InvariantCulture, out int rawV))
                vi = ResolveIndex(rawV, vCount);

            if (segs.Length >= 2 && !string.IsNullOrEmpty(segs[1]) &&
                int.TryParse(segs[1], NumberStyles.Integer, CultureInfo.InvariantCulture, out int rawVt))
                ti = ResolveIndex(rawVt, vtCount);

            if (segs.Length >= 3 && !string.IsNullOrEmpty(segs[2]) &&
                int.TryParse(segs[2], NumberStyles.Integer, CultureInfo.InvariantCulture, out int rawVn))
                ni = ResolveIndex(rawVn, vnCount);
        }

        private static int ResolveIndex(int objIndex, int count)
        {
            if (objIndex > 0)
                return objIndex - 1;
            if (objIndex < 0)
                return count + objIndex;
            return -1;
        }

        private static string[] SplitWhitespace(string s)
        {
            return s.Split(new[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries);
        }

        private static bool TryParseFloat(string s, out float value)
        {
            return float.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out value);
        }
    }
}
