// Складає гру Haviton у Unity: читає level.json (що це за рівні) і level_N/world.json + world.bytes (форми),
// створює сцени Assets/Haviton/Level_N.unity. Запускається сам при першому відкритті; ще раз — меню Haviton.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
#if HAVITON_PP
using UnityEngine.Rendering.PostProcessing;
#endif

namespace Haviton
{
    [InitializeOnLoad]
    public static class HvBuild
    {
        const string Version = "2";
        const string Root = "Assets/Haviton";
        const string Data = Root + "/Data/";
        const string Made = Root + "/Generated";
        const string Stamp = Made + "/built.txt";

        static string _data = Data, _made = Made;          // теки рівня, який складається зараз

        static string ScenePath(int n) { return Root + "/Level_" + n + ".unity"; }

        static HvBuild() { EditorApplication.delayCall += First; }

        static void First()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (EditorApplication.isCompiling || EditorApplication.isUpdating) { EditorApplication.delayCall += First; return; }
            if (File.Exists(Stamp) && File.ReadAllText(Stamp).Trim() == Version && File.Exists(ScenePath(1))) return;
            if (SessionState.GetString("HavitonTried", "") == Version) return;
            SessionState.SetString("HavitonTried", Version);
            Build();
        }

        [MenuItem("Haviton/Скласти рівні наново")]
        static void Again()
        {
            if (EditorUtility.DisplayDialog("Haviton", "Скласти всі рівні наново? Ваші зміни у сценах Level_… зникнуть.", "Скласти", "Ні")) Build();
        }

        public static void Build()
        {
            Note(null);
            try
            {
                Make();
                Note("Готово");
                _wait = 12;
                EditorApplication.update += Later;
            }
            catch (Exception e)
            {
                Note("ПОМИЛКА: " + e);
                Debug.LogException(e);
            }
            finally { EditorUtility.ClearProgressBar(); }
        }

        [MenuItem("Haviton/Відкрити перший рівень")]
        static void Open()
        {
            if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) EditorSceneManager.OpenScene(ScenePath(1));
        }

        [MenuItem("Haviton/Зібрати гру (.exe)")]
        static void Player()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            string name = PlayerSettings.productName;
            foreach (var c in Path.GetInvalidFileNameChars()) name = name.Replace(c, '_');
            bool mac = Application.platform == RuntimePlatform.OSXEditor;
            string file = Path.Combine("Gra", name + (mac ? ".app" : ".exe"));
            var r = BuildPipeline.BuildPlayer(EditorBuildSettings.scenes, file, mac ? BuildTarget.StandaloneOSX : BuildTarget.StandaloneWindows64, BuildOptions.None);
            bool ok = r.summary.result == UnityEditor.Build.Reporting.BuildResult.Succeeded;
            Directory.CreateDirectory("Znimky");
            File.WriteAllText("Znimky/gra_exe.txt", r.summary.result + " · помилок " + r.summary.totalErrors + " · " + file + "\n");
            if (ok) EditorUtility.RevealInFinder(file);
            EditorUtility.DisplayDialog("Haviton", ok ? "Гру зібрано: " + file : "Гру не зібрано — причина у вкладці Console.", "Гаразд");
        }

        static void Note(string text)
        {
            Directory.CreateDirectory("Znimky");
            if (text == null) File.WriteAllText("Znimky/zbirka.txt", "Складання: " + DateTime.Now + " · Unity " + Application.unityVersion + " · версія " + Version + "\n");
            else File.AppendAllText("Znimky/zbirka.txt", text + "\n");
        }

        // ------------------------------------------------------------------ числа з файлів
        static byte[] _raw;

        static float[] Raw(Dictionary<string, object> d, string k)
        {
            var at = HvJson.Floats(d, k);
            if (at.Length < 2) return null;
            var r = new float[(int)at[1] / 4];
            Buffer.BlockCopy(_raw, (int)(double)HvJson.List(d, k)[0], r, 0, r.Length * 4);
            return r;
        }

        static int[] RawInt(Dictionary<string, object> d, string k)
        {
            var at = HvJson.List(d, k);
            if (at.Count < 2) return null;
            var r = new int[(int)(double)at[1] / 4];
            Buffer.BlockCopy(_raw, (int)(double)at[0], r, 0, r.Length * 4);
            return r;
        }

        static Color Col(Dictionary<string, object> d, string k, Color def)
        {
            var f = HvJson.Floats(d, k);
            return f.Length < 3 ? def : new Color(f[0], f[1], f[2], f.Length > 3 ? f[3] : 1f);
        }

        // Файл рівня — у правосторонніх координатах, Unity — у лівосторонніх: вісь Z міняє знак
        static Matrix4x4 Matrix(float[] m, int o = 0)
        {
            var r = Matrix4x4.identity;
            r.SetColumn(0, new Vector4(m[o], m[o + 1], -m[o + 2], 0f));
            r.SetColumn(1, new Vector4(m[o + 3], m[o + 4], -m[o + 5], 0f));
            r.SetColumn(2, new Vector4(-m[o + 6], -m[o + 7], m[o + 8], 0f));
            r.SetColumn(3, new Vector4(m[o + 9], m[o + 10], -m[o + 11], 1f));
            return r;
        }

        static void Place(Transform t, Matrix4x4 m)
        {
            Vector3 x = m.GetColumn(0), y = m.GetColumn(1), z = m.GetColumn(2);
            var s = new Vector3(x.magnitude, y.magnitude, z.magnitude);
            if (Vector3.Dot(Vector3.Cross(x, y), z) < 0f) s.x = -s.x;
            t.localPosition = m.GetColumn(3);
            t.localRotation = z.sqrMagnitude > 1e-10f && y.sqrMagnitude > 1e-10f ? Quaternion.LookRotation(z, y) : Quaternion.identity;
            t.localScale = s;
        }

        // ------------------------------------------------------------------ складання
        static void Make()
        {
            Progress("Читаю гру", 0.02f);
            var game = HvJson.Dict(HvJson.Parse(File.ReadAllText(Data + "game.json")));
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.productName = HvJson.Text(game, "title", "Haviton");
            PlayerSettings.companyName = "haviton";
            PlayerSettings.fullScreenMode = FullScreenMode.FullScreenWindow;
            var levels = HvJson.List(HvJson.Dict(HvJson.Parse(File.ReadAllText(Data + "level.json"))), "levels");
            int n = Mathf.Min(levels.Count, (int)HvJson.Num(game, "levels", 1f));

            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            AssetDatabase.DeleteAsset(Made);
            AssetDatabase.CreateFolder(Root, "Generated");
            foreach (var path in Directory.GetFiles(Root + "/Data", "*.png")) Texture(path.Replace('\\', '/'));
            var scenes = new List<EditorBuildSettingsScene>();
            for (int i = 1; i <= n; i++)
            {
                Level(i, n, HvJson.Dict(levels[i - 1]));
                scenes.Add(new EditorBuildSettingsScene(ScenePath(i), true));
            }
            EditorBuildSettings.scenes = scenes.ToArray();
            File.WriteAllText(Stamp, Version);
            EditorSceneManager.OpenScene(ScenePath(1));
        }

        static void Level(int number, int count, Dictionary<string, object> level)
        {
            _data = Data + "level_" + number + "/";
            _made = Made + "/level_" + number;
            _done = (number - 1f) / count;
            _part = 1f / count;
            AssetDatabase.CreateFolder(Made, "level_" + number);
            Progress("Рівень " + number + ": читаю", 0.05f);
            var world = HvJson.Dict(HvJson.Parse(File.ReadAllText(_data + "world.json")));
            _raw = File.ReadAllBytes(_data + "world.bytes");
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            Progress("Рівень " + number + ": текстури", 0.1f);
            foreach (var path in Directory.GetFiles(_data.TrimEnd('/'), "*.png")) Texture(path.Replace('\\', '/'));
            Progress("Рівень " + number + ": матеріали", 0.25f);
            var mats = HvJson.List(world, "mats").Select(x => Mat(HvJson.Dict(x))).ToArray();
            Progress("Рівень " + number + ": форми", 0.35f);
            var meshes = Meshes(HvJson.List(world, "meshes"));
            Progress("Рівень " + number + ": сцена", 0.6f);
            string title = HvJson.Text(level, "title", "Рівень " + number);
            var root = new GameObject("Рівень · " + title).transform;
            var nodes = HvJson.List(world, "nodes").Select(HvJson.Dict).ToArray();
            var made = Nodes(nodes, root, meshes, mats, world, level);
            Instances(HvJson.List(world, "insts"), root, meshes, mats);
            Colliders(HvJson.List(world, "cols"), root);
            var h = HvJson.Dict(world["hero"]);
            var hero = Hero(h, nodes, made);
            Goals(level, root, hero);
            Lamps(HvJson.List(world, "lights"), root);
            Light(HvJson.Dict(world["sky"]));
            Camera(hero, h, HvJson.Dict(world["room"]), HvJson.Dict(world["sky"]));
            Air(HvJson.List(world, "parts"), hero.transform);
            new GameObject("Підказка й знімки").AddComponent<HvShow>().title = title;

            Progress("Рівень " + number + ": зберігаю", 0.95f);
            AssetDatabase.SaveAssets();
            EditorSceneManager.SaveScene(EditorSceneManager.GetActiveScene(), ScenePath(number));
            _raw = null;
            Note("Рівень " + number + " «" + title + "»: форм " + meshes.Length + " · матеріалів " + mats.Length + " · речей " + made.Length);
        }

        static float _done, _part = 1f;

        static void Progress(string what, float k) { EditorUtility.DisplayProgressBar("Haviton", what + "…", _done + k * _part); }

        static void Texture(string path)
        {
            var im = AssetImporter.GetAtPath(path) as TextureImporter;
            if (im == null) { Note("Немає текстури " + path); return; }
            string n = Path.GetFileNameWithoutExtension(path);
            im.sRGBTexture = n != "noise";
            im.wrapMode = n == "leaf" || n == "needle" ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
            im.mipmapEnabled = n != "clouds" && n != "stars" && n != "panorama";
            im.alphaIsTransparency = n == "leaf" || n == "needle";
            im.mipMapsPreserveCoverage = n == "leaf" || n == "needle";
            im.alphaTestReferenceValue = 0.42f;
            im.anisoLevel = 8;
            im.maxTextureSize = 2048;
            im.textureCompression = n == "noise" ? TextureImporterCompression.Uncompressed : TextureImporterCompression.CompressedHQ;
            im.SaveAndReimport();
        }

        static Texture2D Tex(string name)
        {
            if (string.IsNullOrEmpty(name)) return null;
            var own = AssetDatabase.LoadAssetAtPath<Texture2D>(_data + name + ".png");
            return own != null ? own : AssetDatabase.LoadAssetAtPath<Texture2D>(Data + name + ".png");
        }

        static Shader Find(string name)
        {
            var s = Shader.Find(name);
            if (s == null) throw new Exception("Немає шейдера " + name);
            return s;
        }

        static Material Mat(Dictionary<string, object> d)
        {
            string kind = HvJson.Text(d, "kind");
            Material m;
            switch (kind)
            {
                case "ground":
                    m = new Material(Find("Haviton/Ground"));
                    m.SetColor("_Dirt", Col(d, "dirt", Color.gray));
                    var p = HvJson.Floats(d, "play");
                    if (p.Length == 4) m.SetVector("_Play", new Vector4(p[0], p[1], p[2], p[3]));
                    m.SetFloat("_Fields", HvJson.Num(d, "fields"));
                    m.SetColor("_Wood", Col(d, "wood", new Color(0.27f, 0.23f, 0.11f)));
                    foreach (var k in new[] { "Stony", "Paved", "Shore", "Winter", "Rocky", "Moss", "Peaks", "Wet" }) m.SetFloat("_" + k, HvJson.Num(d, k.ToLowerInvariant()));
                    var det = Tex(HvJson.Text(d, "tex"));
                    if (det != null) { m.SetTexture("_Detail", det); m.SetFloat("_DetailOn", HvJson.Num(d, "detail_on")); }
                    break;
                case "grass":
                    m = new Material(Find("Haviton/Grass"));
                    m.SetFloat("_Gale", HvJson.Num(d, "gale", 1f));
                    break;
                case "leaf":
                    m = new Material(Find("Haviton/Leaf"));
                    m.SetTexture("_MainTex", Tex(HvJson.Text(d, "tex", "leaf")));
                    m.SetFloat("_Sway", HvJson.Num(d, "sway", 0.02f));
                    m.SetFloat("_Gale", HvJson.Num(d, "gale", 1f));
                    break;
                case "stuff":
                    m = new Material(Find("Haviton/Stuff"));
                    var g = HvJson.Floats(d, "grain");
                    if (g.Length == 2) m.SetVector("_Grain", new Vector4(g[0], g[1], 0f, 0f));
                    m.SetFloat("_Amount", HvJson.Num(d, "amount", 0.5f));
                    break;
                case "water":
                    m = new Material(Find("Haviton/Water"));
                    var hf = HvJson.Floats(d, "half");
                    if (hf.Length == 2) m.SetVector("_Half", new Vector4(hf[0], hf[1], 0f, 0f));
                    m.SetFloat("_Wave", HvJson.Num(d, "wave"));
                    m.SetFloat("_Span", HvJson.Num(d, "span", 9f));
                    var cm = HvJson.Floats(d, "calm");
                    if (cm.Length == 4) m.SetVector("_Calm", new Vector4(cm[0], cm[1], cm[2], cm[3]));
                    break;
                case "figure":
                case "glow":
                    m = new Material(Find("Haviton/Figure"));
                    if (kind == "glow") m.SetFloat("_Glow", 1.6f);
                    break;
                default:
                    m = new Material(Find(HvJson.Num(d, "alpha") > 0.5f ? "Haviton/PlainAlpha" : "Haviton/Plain"));
                    var c = Col(d, "a", Color.gray);
                    var t = Tex(HvJson.Text(d, "tex"));
                    if (t != null && c.maxColorComponent < 0.02f) c = Color.white;      // чорний колір поверх текстури — помилка моделі
                    m.SetColor("_Color", c);
                    if (t != null) m.SetTexture("_MainTex", t);
                    var u = HvJson.Floats(d, "uvs");
                    if (u.Length == 3) m.SetVector("_UvScale", new Vector4(u[0], u[1], u[2], 0f));
                    m.SetFloat("_VCol", HvJson.Num(d, "vcol"));
                    m.SetFloat("_Tri", HvJson.Num(d, "tri"));
                    m.SetFloat("_TriWorld", HvJson.Num(d, "trw"));
                    m.SetFloat("_Unlit", HvJson.Num(d, "unlit"));
                    m.SetFloat("_Smooth", Mathf.Clamp01(1f - HvJson.Num(d, "rough", 0.8f)));
                    m.SetFloat("_Metal", HvJson.Num(d, "metal"));
                    m.SetColor("_Glow", Col(d, "glow", Color.black));
                    m.SetFloat("_Cull", HvJson.Num(d, "two") > 0.5f ? 0f : 2f);
                    break;
            }
            if (m.HasProperty("_ColA")) m.SetColor("_ColA", Col(d, "a", Color.white));
            if (m.HasProperty("_ColB")) m.SetColor("_ColB", Col(d, "b", Color.gray));
            if (m.HasProperty("_Snow")) m.SetFloat("_Snow", HvJson.Num(d, "snow"));
            if (m.HasProperty("_Noise")) m.SetTexture("_Noise", Tex("noise"));
            m.enableInstancing = true;
            m.name = HvJson.Text(d, "name", "mat");
            AssetDatabase.CreateAsset(m, _made + "/" + m.name + ".mat");
            return m;
        }

        static int[][] _slots;                             // яким поверхням форми які матеріали

        static Mesh[] Meshes(List<object> list)
        {
            var res = new Mesh[list.Count];
            _slots = new int[list.Count][];
            string file = _made + "/forms.asset";
            for (int i = 0; i < res.Length; i++)
            {
                var vs = new List<Vector3>();
                var ns = new List<Vector3>();
                var us = new List<Vector2>();
                var cs = new List<Color>();
                var tris = new List<int[]>();
                var slot = new List<int>();
                bool bare = false;
                foreach (var so in HvJson.List(HvJson.Dict(list[i]), "subs"))
                {
                    var s = HvJson.Dict(so);
                    float[] v = Raw(s, "v"), n = Raw(s, "nn"), u = Raw(s, "u"), c = Raw(s, "c");
                    int at = vs.Count, count = v.Length / 3;
                    for (int k = 0; k < count; k++)
                    {
                        vs.Add(new Vector3(v[k * 3], v[k * 3 + 1], -v[k * 3 + 2]));
                        ns.Add(n != null ? new Vector3(n[k * 3], n[k * 3 + 1], -n[k * 3 + 2]) : Vector3.up);
                        us.Add(u != null ? new Vector2(u[k * 2], u[k * 2 + 1]) : Vector2.zero);
                        cs.Add(c != null ? new Color(c[k * 4], c[k * 4 + 1], c[k * 4 + 2], c[k * 4 + 3]) : Color.white);
                    }
                    if (n == null) bare = true;
                    var ix = RawInt(s, "i") ?? Enumerable.Range(0, count).ToArray();
                    for (int k = 0; k < ix.Length; k++) ix[k] += at;
                    tris.Add(ix);
                    slot.Add((int)HvJson.Num(s, "mat"));
                }
                var m = new Mesh { name = "form_" + i };
                if (vs.Count > 65000) m.indexFormat = IndexFormat.UInt32;
                m.SetVertices(vs);
                m.SetNormals(ns);
                m.SetUVs(0, us);
                m.SetColors(cs);
                m.subMeshCount = tris.Count;
                for (int k = 0; k < tris.Count; k++) m.SetTriangles(tris[k], k);
                if (bare) m.RecalculateNormals();
                m.RecalculateBounds();
                if (i == 0) AssetDatabase.CreateAsset(m, file);
                else AssetDatabase.AddObjectToAsset(m, file);
                res[i] = m;
                _slots[i] = slot.ToArray();
            }
            return res;
        }

        static Material[] Wear(Dictionary<string, object> d, int mesh, Material[] mats)
        {
            var l = HvJson.Floats(d, "mats");
            return _slots[mesh].Select(s => mats[(int)l[Mathf.Min(s, l.Length - 1)]]).ToArray();
        }

        static Transform[] Nodes(Dictionary<string, object>[] list, Transform root, Mesh[] meshes, Material[] mats, Dictionary<string, object> world, Dictionary<string, object> level)
        {
            var res = new Transform[list.Length];
            var ground = HvJson.List(world, "mats").Select(HvJson.Dict).FirstOrDefault(x => HvJson.Text(x, "kind") == "ground");
            for (int i = 0; i < res.Length; i++)
            {
                var d = list[i];
                int p = (int)HvJson.Num(d, "p", -1f);
                var go = new GameObject(HvJson.Text(d, "name", "річ"));
                go.transform.SetParent(p < 0 ? root : res[p], false);
                Place(go.transform, Matrix(HvJson.Floats(d, "m")));
                res[i] = go.transform;
                if (!d.ContainsKey("mesh")) continue;
                int mi = (int)HvJson.Num(d, "mesh");
                go.AddComponent<MeshFilter>().sharedMesh = meshes[mi];
                var r = go.AddComponent<MeshRenderer>();
                r.sharedMaterials = Wear(d, mi, mats);
                r.shadowCastingMode = HvJson.Flag(d, "shadow") ? ShadowCastingMode.On : ShadowCastingMode.Off;
                if (go.name == "GroundMesh")
                {
                    go.AddComponent<MeshCollider>().sharedMesh = meshes[mi];
                    if (ground != null) Ground(go.AddComponent<HvGround>(), ground);
                }
            }
            Names(list, res, level);
            return res;
        }

        static void Ground(HvGround g, Dictionary<string, object> d)
        {
            float[] p = HvJson.Floats(d, "paths"), w = HvJson.Floats(d, "widths"), y = HvJson.Floats(d, "yards");
            for (int i = 0; i < 16 && i * 4 + 3 < p.Length; i++) g.paths[i] = new Vector4(p[i * 4], p[i * 4 + 1], p[i * 4 + 2], p[i * 4 + 3]);
            for (int i = 0; i < 16 && i < w.Length; i++) g.widths[i] = w[i];
            for (int i = 0; i < 8 && i * 4 + 3 < y.Length; i++) g.yards[i] = new Vector4(y[i * 4], y[i * 4 + 1], y[i * 4 + 2], y[i * 4 + 3]);
            float[] z = HvJson.Floats(d, "zones"), za = HvJson.Floats(d, "zone_a"), zb = HvJson.Floats(d, "zone_b");
            for (int i = 0; i < 8; i++)
            {
                if (i * 4 + 3 < z.Length) g.zones[i] = new Vector4(z[i * 4], z[i * 4 + 1], z[i * 4 + 2], z[i * 4 + 3]);
                if (i * 4 + 3 < za.Length) g.zoneA[i] = (Vector4)new Color(za[i * 4], za[i * 4 + 1], za[i * 4 + 2], za[i * 4 + 3]).linear;
                if (i * 4 + 3 < zb.Length) g.zoneB[i] = (Vector4)new Color(zb[i * 4], zb[i * 4 + 1], zb[i * 4 + 2], zb[i * 4 + 3]).linear;
            }
            g.zoneCount = (int)HvJson.Num(d, "zone_n");
            g.pathCount = (int)HvJson.Num(d, "path_n");
            g.yardCount = (int)HvJson.Num(d, "yard_n");
            g.Apply();
        }

        // Речі в сцені називаються так, як у level.json
        static void Names(Dictionary<string, object>[] list, Transform[] made, Dictionary<string, object> level)
        {
            foreach (var o in HvJson.List(level, "objects").Select(HvJson.Dict))
            {
                var at = HvJson.Floats(o, "position");
                string id = HvJson.Text(o, "name", HvJson.Text(o, "id"));
                if (at.Length < 3 || id == "") continue;
                var pos = new Vector3(at[0], at[1], -at[2]);
                for (int i = 0; i < made.Length; i++)
                    if ((int)HvJson.Num(list[i], "p", -1f) == 0 && made[i].name.StartsWith("_")
                        && Vector2.Distance(new Vector2(made[i].position.x, made[i].position.z), new Vector2(pos.x, pos.z)) < 0.02f)
                    {
                        made[i].name = id;
                        break;
                    }
            }
        }

        static void Instances(List<object> list, Transform root, Mesh[] meshes, Material[] mats)
        {
            var home = new GameObject("Гаї, трава, квіти").transform;
            home.SetParent(root, false);
            for (int i = 0; i < list.Count; i++)
            {
                var d = HvJson.Dict(list[i]);
                int mi = (int)HvJson.Num(d, "mesh"), n = (int)HvJson.Num(d, "n");
                if (n == 0) continue;
                float[] m = Raw(d, "m"), c = Raw(d, "c");
                var go = new GameObject("гурт_" + i);
                go.transform.SetParent(home, false);
                var h = go.AddComponent<HvInstances>();
                h.enabled = false;
                h.mesh = meshes[mi];
                h.materials = Wear(d, mi, mats);
                h.places = new Matrix4x4[n];
                h.tints = new Vector4[n];
                var b = new Bounds();
                for (int k = 0; k < n; k++)
                {
                    h.places[k] = Matrix(m, k * 12);
                    h.tints[k] = new Vector4(c[k * 4], c[k * 4 + 1], c[k * 4 + 2], c[k * 4 + 3]);
                    Vector3 at = h.places[k].GetColumn(3);
                    if (k == 0) b = new Bounds(at, Vector3.one); else b.Encapsulate(at);
                }
                h.bounds = b;
                h.plainTint = !HvJson.Flag(d, "custom");
                h.far = HvJson.Num(d, "far") > 0f ? HvJson.Num(d, "far") * 1.6f : 0f;      // настільний комп'ютер: траву видно далі
                h.shadows = HvJson.Flag(d, "shadow") || h.materials.Any(x => x.shader.name == "Haviton/Leaf");
                h.enabled = true;
            }
        }

        static void Colliders(List<object> list, Transform root)
        {
            var home = new GameObject("Перешкоди").transform;
            home.SetParent(root, false);
            foreach (var d in list.Select(HvJson.Dict))
            {
                var s = HvJson.Floats(d, "s");
                var go = new GameObject(HvJson.Text(d, "k"));
                go.transform.SetParent(home, false);
                Place(go.transform, Matrix(HvJson.Floats(d, "m")));
                switch (go.name)
                {
                    case "box": go.AddComponent<BoxCollider>().size = new Vector3(s[0], s[1], s[2]); break;
                    case "mesh":
                        var f = Raw(d, "f");
                        if (f == null || f.Length < 9) { UnityEngine.Object.DestroyImmediate(go); break; }
                        var mesh = new Mesh { name = "перешкода", indexFormat = IndexFormat.UInt32 };
                        var vs = new Vector3[f.Length / 3];
                        for (int k = 0; k < vs.Length; k++) vs[k] = new Vector3(f[k * 3], f[k * 3 + 1], -f[k * 3 + 2]);
                        mesh.vertices = vs;
                        mesh.triangles = Enumerable.Range(0, vs.Length).ToArray();
                        AssetDatabase.AddObjectToAsset(mesh, _made + "/forms.asset");
                        go.AddComponent<MeshCollider>().sharedMesh = mesh;
                        break;
                    case "ball": go.AddComponent<SphereCollider>().radius = s[0]; break;
                    default:
                        var c = go.AddComponent<CapsuleCollider>();
                        c.radius = s[0];
                        c.height = Mathf.Max(s[1], s[0] * 2f);
                        break;
                }
            }
        }

        static HvRig Rig(Transform body, bool animal)
        {
            var torso = Deep(body, "Torso");
            if (torso == null) return null;
            var r = body.gameObject.AddComponent<HvRig>();
            r.torso = torso;
            r.armL = Deep(body, "ArmL");
            r.armR = Deep(body, "ArmR");
            r.legL = Deep(body, "LegL");
            r.legR = Deep(body, "LegR");
            r.animal = animal;
            return r;
        }

        static Transform Deep(Transform t, string name)
        {
            return t.GetComponentsInChildren<Transform>(true).FirstOrDefault(x => x.name == name);
        }

        static HvHero Hero(Dictionary<string, object> h, Dictionary<string, object>[] world, Transform[] made)
        {
            HvHero hero = null;
            for (int i = 0; i < made.Length; i++)
            {
                if (HvJson.Text(world[i], "role") != "player") continue;
                var t = made[i];
                t.name = "Герой";
                var at = HvJson.Floats(h, "pos");
                t.position = new Vector3(at[0], at[1] + 0.05f, -at[2]);
                Physics.SyncTransforms();
                RaycastHit floor;                          // став просто на землю, а не над нею
                if (Physics.Raycast(t.position + Vector3.up * 0.4f, Vector3.down, out floor, 10f))
                    t.position = new Vector3(t.position.x, floor.point.y + HvJson.Num(h, "h", 1.6f) * 0.5f - HvJson.Num(h, "cy") + 0.03f, t.position.z);
                var body = t.gameObject.AddComponent<CharacterController>();
                body.radius = HvJson.Num(h, "r", 0.3f);
                body.height = HvJson.Num(h, "h", 1.6f);
                body.center = new Vector3(0f, HvJson.Num(h, "cy") + 0.03f, 0f);
                body.skinWidth = 0.03f;
                body.stepOffset = 0.35f;
                hero = t.gameObject.AddComponent<HvHero>();
                hero.speed = HvJson.Num(h, "speed", 5.5f);
                hero.jump = HvJson.Num(h, "jump", 5f);
                hero.gravity = HvJson.Num(h, "grav", 9.8f);
                hero.yaw = -HvJson.Num(h, "yaw") * Mathf.Rad2Deg;
                t.rotation = Quaternion.Euler(0f, hero.yaw, 0f);
                hero.rig = Rig(t, false);
                hero.roll = HvJson.Flag(h, "small");
            }
            if (hero == null) throw new Exception("У рівні немає героя");
            for (int i = 0; i < made.Length; i++)
            {
                if (HvJson.Text(world[i], "role") == "critter")
                {
                    var w = made[i].gameObject.AddComponent<HvWander>();
                    w.radius = HvJson.Num(world[i], "radius", 2f);
                    w.speed = HvJson.Num(world[i], "speed", 1f);
                    w.hero = hero.transform;
                    w.rig = Rig(made[i], true);
                }
                else if (HvJson.Text(world[i], "rig") == "npc" || HvJson.Text(world[i], "rig") == "enemy") Rig(made[i], false);
            }
            return hero;
        }

        static Color Dim(Color c, float k)                // яскравість — у лінійному просторі, як у рушії Haviton
        {
            var l = c.linear * k;
            l.a = 1f;
            return l.gamma;
        }

        static void Light(Dictionary<string, object> s)
        {
            var go = new GameObject("Сонце");
            var m = Matrix(HvJson.Floats(s, "sun_m"));
            go.transform.rotation = Quaternion.LookRotation(m.GetColumn(2), m.GetColumn(1));
            var sun = go.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = Col(s, "sun_c", Color.white);
            sun.intensity = HvJson.Num(s, "sun_e", 1.4f);
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = 0.94f;
            sun.shadowBias = 0.03f;
            sun.shadowNormalBias = 0.3f;
            RenderSettings.sun = sun;
            var hor = Col(s, "hor", new Color(0.7f, 0.83f, 0.93f));
            var pano = Tex(HvJson.Text(s, "pano"));

            var sky = new Material(Find("Haviton/Sky"));
            sky.SetColor("_Top", Col(s, "top", new Color(0.16f, 0.4f, 0.8f)));
            sky.SetColor("_Hor", hor);
            sky.SetColor("_Low", Color.Lerp(hor, Col(s, "low", new Color(0.45f, 0.52f, 0.42f)), 0.5f));
            sky.SetFloat("_Curve", HvJson.Num(s, "curve", 0.12f));
            sky.SetColor("_CloudPow", Col(s, "cover", Color.white));
            sky.SetTexture("_Clouds", pano != null ? pano : Tex(HvJson.Text(s, "tex")));
            sky.SetFloat("_Pano", pano != null ? 1f : 0f);
            sky.SetFloat("_Drift", pano != null || HvJson.Text(s, "tex") == "stars" ? 0f : 0.0012f);
            sky.SetFloat("_Fog", HvJson.Num(s, "fog_sky"));
            sky.SetColor("_FogCol", Col(s, "fog", Color.gray));
            sky.SetColor("_SunCol", Dim(sun.color, Mathf.Clamp01(sun.intensity)));
            sky.SetVector("_SunDir", -go.transform.forward);
            AssetDatabase.CreateAsset(sky, _made + "/sky.mat");
            RenderSettings.skybox = sky;

            var amb = Col(s, "amb", Color.white);
            float e = HvJson.Num(s, "amb_e", 0.55f);
            if (HvJson.Flag(s, "amb_sky")) { amb = new Color(0.78f, 0.84f, 0.95f); e = 0.6f; }
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = Dim(amb, e * 1.15f);
            RenderSettings.ambientEquatorColor = Dim(Color.Lerp(amb, amb * new Color(1.15f, 1.06f, 0.88f), 0.5f), e * 0.85f);
            RenderSettings.ambientGroundColor = Dim(amb * new Color(0.78f, 0.8f, 0.5f), e * 0.65f);
            float fog = HvJson.Num(s, "fog_d");
            RenderSettings.fog = fog > 0f;
            RenderSettings.fogMode = FogMode.Exponential;
            RenderSettings.fogColor = Col(s, "fog", Color.white);
            RenderSettings.fogDensity = fog < 0.004f ? fog * 1.5f : fog;
            RenderSettings.reflectionIntensity = 0.4f;
            DynamicGI.UpdateEnvironment();
        }

        static void Camera(HvHero hero, Dictionary<string, object> h, Dictionary<string, object> room, Dictionary<string, object> sky)
        {
            var go = new GameObject("Камера") { tag = "MainCamera" };
            var cam = go.AddComponent<Camera>();
            cam.fieldOfView = HvJson.Num(h, "fov", 60f);
            cam.nearClipPlane = 0.1f;
            cam.farClipPlane = 700f;
            cam.allowHDR = true;
            cam.allowMSAA = true;
            cam.renderingPath = RenderingPath.Forward;
            go.AddComponent<AudioListener>();
            var c = go.AddComponent<HvCamera>();
            c.hero = hero;
            c.mode = HvJson.Text(h, "mode", "third");
            c.small = HvJson.Flag(h, "small");
            if (room.ContainsKey("x0"))                    // z у файлі — з іншим знаком
            {
                c.indoor = true;
                c.room = new Vector4(HvJson.Num(room, "x0"), -HvJson.Num(room, "z1"), HvJson.Num(room, "x1"), -HvJson.Num(room, "z0"));
                c.roomHeight = HvJson.Num(room, "h", 3f);
            }
            Physics.SyncTransforms();
            c.Place(1f);
#if HAVITON_PP
            var res = AssetDatabase.LoadAssetAtPath<PostProcessResources>("Packages/com.unity.postprocessing/PostProcessing/PostProcessResources.asset");
            if (res == null) { Note("Обробку кадру не знайдено — картинка без світіння й тіней у кутках"); return; }
            var layer = go.AddComponent<PostProcessLayer>();
            layer.Init(res);
            layer.volumeTrigger = go.transform;
            layer.volumeLayer = ~0;
            layer.antialiasingMode = PostProcessLayer.Antialiasing.SubpixelMorphologicalAntialiasing;
            var prof = ScriptableObject.CreateInstance<PostProcessProfile>();
            AssetDatabase.CreateAsset(prof, _made + "/post.asset");
            var ao = Effect<AmbientOcclusion>(prof);
            ao.mode.Override(AmbientOcclusionMode.MultiScaleVolumetricObscurance);
            ao.intensity.Override(0.7f);
            ao.thicknessModifier.Override(1.2f);
            ao.ambientOnly.Override(false);
            var bloom = Effect<Bloom>(prof);
            bloom.intensity.Override(Mathf.Clamp(HvJson.Num(sky, "glow", 0.35f) * 4.5f, 0.5f, 4f));
            bloom.threshold.Override(1.1f);
            bloom.softKnee.Override(0.5f);
            bloom.diffusion.Override(6.5f);
            var grade = Effect<ColorGrading>(prof);
            grade.gradingMode.Override(GradingMode.HighDefinitionRange);
            grade.tonemapper.Override(Tonemapper.Neutral);
            grade.postExposure.Override(0.25f + Mathf.Log(Mathf.Clamp(HvJson.Num(sky, "bri", 1f), 0.5f, 1.5f), 2f));
            grade.saturation.Override(Mathf.Clamp((HvJson.Num(sky, "sat", 1.1f) - 1f) * 100f, -60f, 40f));
            grade.contrast.Override(Mathf.Clamp((HvJson.Num(sky, "con", 1.04f) - 1f) * 100f + 4f, -30f, 30f));
            grade.temperature.Override(room.ContainsKey("x0") ? 0f : 3f);
            var vig = Effect<Vignette>(prof);
            vig.intensity.Override(0.22f);
            vig.smoothness.Override(0.5f);
            EditorUtility.SetDirty(prof);
            var vol = new GameObject("Обробка кадру").AddComponent<PostProcessVolume>();
            vol.isGlobal = true;
            vol.sharedProfile = prof;
#else
            Note("Пакет Post Processing не завантажився (немає інтернету?) — картинка без світіння й тіней у кутках");
#endif
        }

#if HAVITON_PP
        static T Effect<T>(PostProcessProfile prof) where T : PostProcessEffectSettings
        {
            var e = prof.AddSettings<T>();
            e.enabled.Override(true);
            e.name = typeof(T).Name;
            AssetDatabase.AddObjectToAsset(e, prof);
            return e;
        }
#endif

        static void Goals(Dictionary<string, object> level, Transform root, HvHero hero)
        {
            foreach (var o in HvJson.List(level, "objects").Select(HvJson.Dict))
            {
                float[] p = HvJson.Floats(o, "position"), z = HvJson.Floats(o, "size");
                if (HvJson.Text(o, "role") != "goal" || p.Length < 3 || z.Length < 3) continue;
                var go = new GameObject("Ціль · " + HvJson.Text(o, "name", HvJson.Text(o, "id")));
                go.transform.SetParent(root, false);
                go.transform.position = new Vector3(p[0], p[1], -p[2]);
                var g = go.AddComponent<HvGoal>();
                g.hero = hero.transform;
                g.half = new Vector3(z[0], z[1], z[2]) * 0.5f;
            }
        }

        static void Lamps(List<object> list, Transform root)
        {
            foreach (var d in list.Select(HvJson.Dict))
            {
                var p = HvJson.Floats(d, "pos");
                var l = new GameObject("Лампа").AddComponent<Light>();
                l.transform.SetParent(root, false);
                l.transform.position = new Vector3(p[0], p[1], -p[2]);
                l.type = LightType.Point;
                l.color = Col(d, "c", Color.white);
                l.intensity = HvJson.Num(d, "e", 1f) * 1.3f;
                l.range = HvJson.Num(d, "r", 8f);
                l.shadows = LightShadows.Soft;
                l.shadowStrength = 0.6f;
            }
        }

        static void Air(List<object> list, Transform hero)
        {
            for (int i = 0; i < list.Count; i++)
            {
                var d = HvJson.Dict(list[i]);
                float[] b = HvJson.Floats(d, "box"), g = HvJson.Floats(d, "g"), at = HvJson.Floats(d, "at");
                var go = new GameObject("Повітря_" + i);
                var f = go.AddComponent<HvFollow>();
                f.hero = hero;
                f.offset = new Vector3(at[0], at[1], -at[2]);
                go.transform.position = hero.position + f.offset;
                var ps = go.AddComponent<ParticleSystem>();
                var main = ps.main;
                float life = HvJson.Num(d, "life", 3f), n = HvJson.Num(d, "n", 40f);
                main.startLifetime = life;
                main.startSpeed = 0f;
                main.startSize = new ParticleSystem.MinMaxCurve(HvJson.Num(d, "size", 0.05f) * 0.7f, HvJson.Num(d, "size", 0.05f) * 1.2f);
                main.startColor = Col(d, "c", Color.white);
                main.maxParticles = (int)n * 2;
                main.simulationSpace = ParticleSystemSimulationSpace.World;
                main.prewarm = true;
                var em = ps.emission;
                em.rateOverTime = n / Mathf.Max(life, 0.1f);
                var sh = ps.shape;
                sh.shapeType = ParticleSystemShapeType.Box;
                sh.scale = new Vector3(b[0], b[1], b[2]) * 2f;
                var v = ps.velocityOverLifetime;
                v.enabled = true;
                v.space = ParticleSystemSimulationSpace.World;
                float s = HvJson.Num(d, "v1", 0.3f), fall = HvJson.Num(d, "tall") > 0.5f ? -14f : Mathf.Clamp(g[1] * 1.2f, -3f, 1f);
                v.x = new ParticleSystem.MinMaxCurve(g[0] * 0.5f - s * 0.5f, g[0] * 0.5f + s * 0.5f);
                v.y = new ParticleSystem.MinMaxCurve(fall - s * 0.3f, fall + s * 0.3f);
                v.z = new ParticleSystem.MinMaxCurve(-g[2] * 0.5f - s * 0.5f, -g[2] * 0.5f + s * 0.5f);
                var r = go.GetComponent<ParticleSystemRenderer>();
                var m = new Material(Find("Haviton/Dot"));
                AssetDatabase.CreateAsset(m, _made + "/air_" + i + ".mat");
                r.sharedMaterial = m;
                r.shadowCastingMode = ShadowCastingMode.Off;
                if (HvJson.Num(d, "tall") > 0.5f)          // дощ — рисками
                {
                    r.renderMode = ParticleSystemRenderMode.Stretch;
                    r.lengthScale = 1f;
                    r.velocityScale = 0.03f;
                }
            }
        }

        // ------------------------------------------------------------------ знімок і перевірка матеріалів
        static int _wait;

        static void Later()
        {
            if (--_wait > 0) { EditorApplication.QueuePlayerLoopUpdate(); return; }
            EditorApplication.update -= Later;
            try
            {
                for (int i = 1; i <= EditorBuildSettings.scenes.Length && i <= 12; i++)
                {
                    EditorSceneManager.OpenScene(ScenePath(i));
                    Shots();
                }
                EditorSceneManager.OpenScene(ScenePath(1));
            }
            catch (Exception e) { Note("Знімок не вдався: " + e.Message); }
            foreach (var n in new[] { "Stuff", "Figure", "Plain", "PlainAlpha", "Leaf", "Grass", "Ground", "Water", "Dot", "Sky" })
            {
                var sh = Shader.Find("Haviton/" + n);
                if (sh == null) { Note("Шейдера немає: " + n); continue; }
                foreach (var m in ShaderUtil.GetShaderMessages(sh))
                    Note("Шейдер " + n + " | " + m.severity + " | " + m.file + ":" + m.line + " | " + m.message + " " + m.messageDetails);
            }
        }

        [MenuItem("Haviton/Зняти кадр")]
        static void Shots()
        {
            bool was = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            try
            {
                var cam = UnityEngine.Camera.main;
                if (cam == null) return;
                QualitySettings.shadowDistance = 90f;
                QualitySettings.shadowCascades = 4;
                QualitySettings.shadowResolution = UnityEngine.ShadowResolution.VeryHigh;
                string n = EditorSceneManager.GetActiveScene().name;
                Shot(cam, n + "_heroi.png");
                var t = cam.transform;
                Vector3 p = t.position;
                var q = t.rotation;
                var look = cam.GetComponent<HvCamera>().hero.transform.position;
                t.position = look + new Vector3(-9f, 9f, -12f);
                t.rotation = Quaternion.LookRotation(look + new Vector3(0f, 0f, 8f) - t.position);
                Shot(cam, n + "_zhory.png");
                t.position = p;
                t.rotation = q;
            }
            finally { ShaderUtil.allowAsyncCompilation = was; }
        }

        static void Shot(Camera cam, string name)
        {
            var rt = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 };
            foreach (var g in UnityEngine.Object.FindObjectsOfType<HvInstances>()) g.Draw(cam.transform.position);
            cam.targetTexture = rt;
            cam.Render();
            cam.targetTexture = null;
            var old = RenderTexture.active;
            RenderTexture.active = rt;
            var t = new Texture2D(1600, 900, TextureFormat.RGB24, false);
            t.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0);
            t.Apply();
            RenderTexture.active = old;
            File.WriteAllBytes("Znimky/" + name, t.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(t);
            UnityEngine.Object.DestroyImmediate(rt);
            Note("Знімок: " + name);
        }
    }
}
