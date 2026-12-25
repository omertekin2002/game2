using System.Collections.Generic;
using TowerWar.Sim;
using UnityEngine;

namespace TowerWar.Game
{
    /// <summary>Accumulates flat-shaded, vertex-coloured geometry. A colour's alpha is its faction tint.</summary>
    public class MeshBuilder
    {
        readonly List<Vector3> v = new List<Vector3>(); readonly List<Color> c = new List<Color>(); readonly List<int> t = new List<int>();

        void Tri(Vector3 a, Vector3 b, Vector3 d, Color col)
        {
            int i = v.Count;
            v.Add(a); v.Add(b); v.Add(d); c.Add(col); c.Add(col); c.Add(col);
            t.Add(i); t.Add(i + 1); t.Add(i + 2);
        }

        void Quad(Vector3 a, Vector3 b, Vector3 d, Vector3 e, Color col) { Tri(a, b, d, col); Tri(a, d, e, col); }

        public MeshBuilder Frustum(int sides, float r0, float r1, float y0, float y1, Color col, Vector3 at = default, float turn = 0f)
        {
            for (int i = 0; i < sides; i++)
            {
                float a = (i + turn) * Mathf.PI * 2 / sides, b = (i + 1 + turn) * Mathf.PI * 2 / sides;
                Vector3 da = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)), db = new Vector3(Mathf.Cos(b), 0, Mathf.Sin(b));
                Vector3 p0 = at + da * r0 + Vector3.up * y0, p1 = at + db * r0 + Vector3.up * y0;
                Vector3 q0 = at + da * r1 + Vector3.up * y1, q1 = at + db * r1 + Vector3.up * y1;
                if (r1 > 0.001f) { Quad(p0, q0, q1, p1, col); Tri(at + Vector3.up * y1, q1, q0, col); }
                else Tri(p0, at + Vector3.up * y1, p1, col);
            }
            return this;
        }

        public MeshBuilder Box(Vector3 centre, Vector3 size, Color col, float yaw = 0f)
        {
            Quaternion q = Quaternion.Euler(0, yaw, 0);
            Vector3 P(float x, float y, float z) => centre + q * Vector3.Scale(new Vector3(x, y, z) * 0.5f, size);
            Quad(P(-1, 1, -1), P(-1, 1, 1), P(1, 1, 1), P(1, 1, -1), col);
            Quad(P(-1, -1, -1), P(-1, 1, -1), P(1, 1, -1), P(1, -1, -1), col);
            Quad(P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1), P(-1, -1, 1), col);
            Quad(P(-1, -1, 1), P(-1, 1, 1), P(-1, 1, -1), P(-1, -1, -1), col);
            Quad(P(1, -1, -1), P(1, 1, -1), P(1, 1, 1), P(1, -1, 1), col);
            return this;
        }

        /// <summary>Pitched roof whose ridge runs along x.</summary>
        public MeshBuilder Gable(float width, float depth, float y, float height, Color roof, Color ends)
        {
            float x = width / 2, z = depth / 2; Vector3 l = new Vector3(-x, y + height, 0), r = new Vector3(x, y + height, 0);
            Vector3 a = new Vector3(-x, y, -z), b = new Vector3(x, y, -z), c2 = new Vector3(x, y, z), d = new Vector3(-x, y, z);
            Quad(a, l, r, b, roof); Quad(c2, r, l, d, roof); Tri(b, r, c2, ends); Tri(d, l, a, ends);
            return this;
        }

        public MeshBuilder Battlements(int count, float radius, float y, float size, Color col)
        {
            for (int i = 0; i < count; i++)
            {
                float a = i * Mathf.PI * 2 / count;
                Box(new Vector3(Mathf.Cos(a) * radius, y + size * 0.5f, Mathf.Sin(a) * radius), new Vector3(size * 0.8f, size, size), col, -a * Mathf.Rad2Deg);
            }
            return this;
        }

        public Mesh Build(string name)
        {
            var m = new Mesh { name = name, indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
            m.SetVertices(v); m.SetColors(c); m.SetUVs(0, new Vector2[v.Count]); m.SetTriangles(t, 0); m.RecalculateNormals(); m.RecalculateBounds();
            return m;
        }
    }

    public enum Ambient { Meadow, Sand, Snow, Ember, Petals }

    public class Theme
    {
        public string Name; public Color Ground, TileA, TileB, Edge, Leaf, Trunk;
        /// <summary>Light in linear space: the sun, the sky above, light bounced from below, and distance haze (alpha is its strength).</summary>
        public Vector4 Sun, Sky, Bounce, Haze;
        /// <summary>What the playfield is multiplied by, in linear space (alpha is the depth of cloud shadows).</summary>
        public Vector4 Board;
        /// <summary>Unclaimed towers: chosen against the board, so grey stays readable on ice as well as on basalt.</summary>
        public Color Neutral;
        /// <summary>Contact shade, dust from boots and hooves, and falling masonry.</summary>
        public Color32 Shadow, Dust, Rubble;
        public Ambient Life;
    }

    public static class Art
    {
        public static readonly Color[] Teams =
        {
            new Color(0.70f, 0.70f, 0.75f), new Color(0.10f, 0.50f, 1f), new Color(1f, 0.20f, 0.24f),
            new Color(1f, 0.76f, 0.05f), new Color(0.66f, 0.28f, 0.98f)
        };

        static Color C(string hex) { ColorUtility.TryParseHtmlString("#" + hex, out var c); return c; }

        public static readonly Theme[] Themes =
        {
            new Theme { Name = "Greenmarch", Ground = C("6CC46B"), TileA = C("A5E082"), TileB = C("9AD877"), Edge = C("B98A5A"), Leaf = C("3FA45C"), Trunk = C("8A5D3B"),
                Sun = new Vector4(0.74f, 0.63f, 0.45f), Sky = new Vector4(0.36f, 0.45f, 0.60f), Bounce = new Vector4(0.33f, 0.34f, 0.27f), Haze = new Vector4(0.42f, 0.70f, 0.72f, 0.35f),
                Board = new Vector4(0.80f, 0.86f, 0.84f, 0.20f), Neutral = C("B4B3BE"), Shadow = new Color32(16, 44, 40, 135), Dust = new Color32(240, 232, 200, 190), Rubble = new Color32(206, 200, 204, 255), Life = Ambient.Meadow },
            new Theme { Name = "Dune Reach", Ground = C("EBB866"), TileA = C("FBE0A0"), TileB = C("F6D691"), Edge = C("C98850"), Leaf = C("6FAE5A"), Trunk = C("9A6B3F"),
                Sun = new Vector4(0.78f, 0.62f, 0.41f), Sky = new Vector4(0.38f, 0.43f, 0.57f), Bounce = new Vector4(0.42f, 0.33f, 0.25f), Haze = new Vector4(0.95f, 0.72f, 0.45f, 0.35f),
                Board = new Vector4(0.86f, 0.80f, 0.76f, 0.15f), Neutral = C("A9AFC0"), Shadow = new Color32(66, 32, 34, 135), Dust = new Color32(255, 238, 200, 200), Rubble = new Color32(226, 196, 160, 255), Life = Ambient.Sand },
            new Theme { Name = "Frosthold", Ground = C("9CCBEA"), TileA = C("EAF6FF"), TileB = C("DDEFFC"), Edge = C("7FA3C7"), Leaf = C("4F9FA8"), Trunk = C("6D5B57"),
                Sun = new Vector4(0.74f, 0.62f, 0.46f), Sky = new Vector4(0.38f, 0.44f, 0.56f), Bounce = new Vector4(0.38f, 0.40f, 0.46f), Haze = new Vector4(0.55f, 0.76f, 0.95f, 0.40f),
                Board = new Vector4(1.04f, 0.93f, 0.83f, 0.14f), Neutral = C("A6A0A1"), Shadow = new Color32(18, 34, 74, 140), Dust = new Color32(255, 255, 255, 215), Rubble = new Color32(206, 216, 236, 255), Life = Ambient.Snow },
            new Theme { Name = "Emberfall", Ground = C("6B4A5E"), TileA = C("A9808A"), TileB = C("9F7681"), Edge = C("4B3144"), Leaf = C("E0713F"), Trunk = C("3D2A33"),
                Sun = new Vector4(0.86f, 0.60f, 0.40f), Sky = new Vector4(0.42f, 0.38f, 0.54f), Bounce = new Vector4(0.48f, 0.28f, 0.22f), Haze = new Vector4(0.42f, 0.14f, 0.16f, 0.40f),
                Board = new Vector4(0.80f, 0.74f, 0.80f, 0.20f), Neutral = C("B9BDCB"), Shadow = new Color32(20, 8, 24, 160), Dust = new Color32(196, 172, 180, 180), Rubble = new Color32(160, 138, 150, 255), Life = Ambient.Ember },
            new Theme { Name = "Blossom Vale", Ground = C("7CC7A8"), TileA = C("C9EFC8"), TileB = C("BEE8BE"), Edge = C("A98078"), Leaf = C("F58FB4"), Trunk = C("7A5548"),
                Sun = new Vector4(0.74f, 0.62f, 0.49f), Sky = new Vector4(0.39f, 0.45f, 0.61f), Bounce = new Vector4(0.39f, 0.36f, 0.34f), Haze = new Vector4(0.95f, 0.62f, 0.74f, 0.35f),
                Board = new Vector4(0.92f, 0.86f, 0.82f, 0.16f), Neutral = C("A6A9B8"), Shadow = new Color32(52, 28, 48, 135), Dust = new Color32(255, 244, 232, 200), Rubble = new Color32(214, 206, 210, 255), Life = Ambient.Petals }
        };

        public static Theme ThemeFor(int level) => Themes[(level - 1) / 10 % Themes.Length];

        public static void UseTheme(Theme th)
        {
            Shader.SetGlobalVector("_KfSun", th.Sun); Shader.SetGlobalVector("_KfSky", th.Sky);
            Shader.SetGlobalVector("_KfBounce", th.Bounce); Shader.SetGlobalVector("_KfHaze", th.Haze);
            Shader.SetGlobalVector("_KfBoard", th.Board); Gloom(0); Teams[0] = th.Neutral;
            for (int i = 0; i < Teams.Length; i++) { Dress(Solid(i), i); Solid(i).SetColor("_Team", Teams[i]); Solid(i).SetColor("_Aura", Color.clear); Solid(i).SetColor("_Blade", Color.clear); }
        }

        /// <summary>0 to 1: drains the colour from the world.</summary>
        public static void Gloom(float amount) => Shader.SetGlobalFloat("_KfGloom", amount);

        /// <summary>
        /// Gold trim turns ivory on the gold faction, so gold only ever means one owner. Unclaimed towers have grey metal and
        /// dark windows.
        /// </summary>
        public static void Dress(Material m, int team)
        {
            m.SetColor("_Trim", team == 3 ? new Color(1f, 0.97f, 0.90f, 1f) : team == 0 ? new Color(0.60f, 0.61f, 0.66f, 1f) : Color.clear);
            m.SetFloat("_Calm", team == 0 ? 1 : 0);
        }

        /// <summary>Paint for the roofs and banners of a tower: duller when nobody owns it.</summary>
        public static Color Roof(int team) { var c = Teams[team]; return team == 0 ? new Color(c.r * 0.85f, c.g * 0.85f, c.b * 0.85f, 1) : c; }

        public static Color Solid(Color c) => new Color(c.r, c.g, c.b, 0f);
        static readonly Color Team = new Color(1, 1, 1, 1), TeamDark = new Color(0.74f, 0.74f, 0.80f, 1), Stone = new Color(0.90f, 0.89f, 0.93f, 0.10f),
            StoneDark = new Color(0.60f, 0.60f, 0.68f, 0.12f), Dark = new Color(0.22f, 0.20f, 0.28f, 0f), Skin = new Color(1f, 0.84f, 0.68f, 0f);

        static Material[] solids;
        static Shader toon, path;
        static Mesh soldier, quad; static Sprite badge;
        static readonly Dictionary<int, Mesh> towers = new Dictionary<int, Mesh>();

        public static Material Solid(int team)
        {
            if (solids == null || solids[0] == null)
            {
                solids = new Material[Teams.Length];
                for (int i = 0; i < solids.Length; i++) { solids[i] = NewSolid(Teams[i]); solids[i].enableInstancing = true; solids[i].SetFloat("_Mark", 1); }
            }
            return solids[team];
        }

        public static Material NewSolid(Color team)
        {
            if (toon == null) toon = Resources.Load<Material>("Toon").shader;
            var m = new Material(toon); m.SetColor("_Team", team); return m;
        }

        static Mesh crown, emblem;
        /// <summary>Stand-ins for the boss's floating crown and the seal under his tower.</summary>
        public static Mesh Crown
        {
            get
            {
                if (crown != null) return crown;
                Color gold = new Color(1f, 0.80f, 0.26f, 0), pale = new Color(1f, 0.90f, 0.55f, 0);
                var b = new MeshBuilder().Frustum(12, 0.36f, 0.38f, 0, 0.12f, gold).Frustum(12, 0.39f, 0.39f, 0.10f, 0.15f, pale).Frustum(12, 0.31f, 0.25f, 0.12f, 0.24f, Team);
                for (int i = 0; i < 6; i++)
                {
                    float a = i * Mathf.PI / 3 + Mathf.PI / 6; var at = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * 0.34f;
                    b.Frustum(4, 0.11f, 0.02f, 0.13f, 0.40f, gold, at).Frustum(6, 0.04f, 0.04f, 0.38f, 0.45f, pale, at * 1.03f);
                }
                return crown = b.Build("Crown");
            }
        }
        public static Mesh Emblem
        {
            get
            {
                if (emblem != null) return emblem;
                Color dark = new Color(0.20f, 0.16f, 0.24f, 0), gold = new Color(0.95f, 0.72f, 0.24f, 0);
                var b = new MeshBuilder().Frustum(28, 1.10f, 1.08f, 0, 0.020f, gold).Frustum(28, 1.02f, 1.02f, 0, 0.026f, dark).Frustum(28, 0.90f, 0.90f, 0, 0.032f, new Color(0.42f, 0.36f, 0.46f, 0.8f));
                for (int i = 0; i < 8; i++) { float a = i * Mathf.PI / 4; b.Frustum(3, 0.17f, 0.15f, 0, 0.024f, i % 2 == 0 ? Team : gold, new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * 1.08f, -a / (Mathf.PI * 2) * 3); }
                return emblem = b.Build("Emblem");
            }
        }

        static Material scenery;
        /// <summary>For the ground and rocks: the board is toned down and clouds drift over it.</summary>
        public static Material Scenery
        {
            get { if (scenery == null) { scenery = NewSolid(Color.white); scenery.SetFloat("_Ground", 1); } return scenery; }
        }

        /// <param name="shape">0 road, 1 ring, 2 disc, 3 frost field, 4 target, 5 finger trail, 6 the arrowhead of a road where soldiers stand on it.</param>
        public static Material NewMark(Color colour, int shape)
        {
            if (path == null) path = Resources.Load<Material>("Path").shader;
            var m = new Material(path);
            m.SetColor("_Color", colour); m.SetFloat("_Shape", shape);
            // The end of the opaque queue still receives shadows; fields lie under roads, roads under targets.
            m.renderQueue = shape == 5 ? 2990 : shape == 3 ? 2440 : shape == 0 ? 2445 : 2450;
            if (shape == 6) { m.renderQueue = 2447; m.SetFloat("_Depth", (float)UnityEngine.Rendering.CompareFunction.Greater); m.SetFloat("_Where", (float)UnityEngine.Rendering.CompareFunction.Equal); }
            return m;
        }

        /// <summary>White pill with a dark rim and a soft shine; tinting it gives a faction plate that is 0.5 units tall.</summary>
        public static Sprite Badge
        {
            get
            {
                if (badge != null) return badge;
                const int n = 96; var t = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Trilinear };
                var px = new Color32[n * n];
                for (int y = 0; y < n; y++)
                    for (int x = 0; x < n; x++)
                    {
                        float dx = Mathf.Max(0, Mathf.Abs(x - 47.5f) - 6), dy = Mathf.Max(0, Mathf.Abs(y - 47.5f) - 6), inside = 41 - Mathf.Sqrt(dx * dx + dy * dy);
                        float face = Mathf.Lerp(0.86f, 1f, Mathf.SmoothStep(0, 1, (y - 30) / 40f)), v = Mathf.Lerp(0.26f, face, Mathf.Clamp01(inside - 9));
                        byte b = (byte)(255 * v); px[y * n + x] = new Color32(b, b, b, (byte)(255 * Mathf.Clamp01(inside)));
                    }
                t.SetPixels32(px); t.Apply();
                return badge = Sprite.Create(t, new Rect(0, 0, n, n), Vector2.one * 0.5f, n / 0.5f, 0, SpriteMeshType.FullRect, Vector4.one * 47);
            }
        }

        public static Mesh Quad
        {
            get
            {
                if (quad != null) return quad;
                quad = new Mesh { name = "Ground quad" };
                quad.vertices = new[] { new Vector3(-.5f, 0, -.5f), new Vector3(-.5f, 0, .5f), new Vector3(.5f, 0, .5f), new Vector3(.5f, 0, -.5f) };
                quad.uv = new[] { Vector2.zero, Vector2.up, Vector2.one, Vector2.right };
                quad.triangles = new[] { 0, 1, 2, 0, 2, 3 };
                quad.RecalculateBounds();
                return quad;
            }
        }

        public static Mesh Soldier => soldier != null ? soldier : soldier = new MeshBuilder()
            .Frustum(6, 0.13f, 0.09f, 0, 0.22f, Team)
            .Frustum(6, 0.07f, 0.10f, 0.22f, 0.29f, Skin).Frustum(6, 0.10f, 0.08f, 0.29f, 0.36f, Skin)
            .Frustum(6, 0.12f, 0.0f, 0.34f, 0.47f, TeamDark)
            .Build("Soldier");

        public static float TowerTop(TowerKind kind, int level) => (kind == TowerKind.Fortress ? 1.15f : 1.3f) + level * 0.36f;

        public static Mesh TowerMesh(TowerKind kind, int level)
        {
            int key = (int)kind * 10 + level;
            if (towers.TryGetValue(key, out var m) && m != null) return m;
            var b = new MeshBuilder();
            float h = 0.55f + level * 0.36f, r = 0.42f + level * 0.045f;
            b.Frustum(10, 0.72f, 0.66f, 0, 0.14f, StoneDark);
            switch (kind)
            {
                case TowerKind.Fortress:
                    b.Frustum(4, r + 0.32f, r + 0.22f, 0.14f, h, Stone, default, 0.5f)
                     .Frustum(4, r + 0.30f, r + 0.30f, h, h + 0.14f, Team, default, 0.5f);
                    for (int i = 0; i < 4; i++)
                    {
                        float a = (i + 0.5f) * Mathf.PI / 2;
                        var at = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * (r + 0.18f);
                        b.Frustum(6, 0.17f, 0.15f, 0.1f, h + 0.24f, TeamDark, at).Frustum(6, 0.21f, 0, h + 0.24f, h + 0.52f, Team, at);
                    }
                    b.Frustum(6, 0.26f, 0.22f, h + 0.14f, h + 0.34f, Stone).Frustum(6, 0.32f, 0, h + 0.34f, h + 0.62f, Team);
                    break;
                case TowerKind.Stable:
                    b.Box(new Vector3(0, h * 0.36f + 0.1f, 0), new Vector3(1.1f, h * 0.72f, 0.85f), Stone)
                     .Gable(1.3f, 1.1f, h * 0.72f + 0.1f, 0.42f, Team, Stone)
                     .Box(new Vector3(0, 0.36f, -0.44f), new Vector3(0.5f, 0.46f, 0.06f), Dark)
                     .Box(new Vector3(-0.3f, h * 0.72f + 0.3f, -0.42f), new Vector3(0.14f, 0.3f, 0.06f), StoneDark).Box(new Vector3(0.3f, h * 0.72f + 0.3f, -0.42f), new Vector3(0.14f, 0.3f, 0.06f), StoneDark);
                    break;
                case TowerKind.Mage:
                    b.Frustum(8, r, r * 0.55f, 0.14f, h, Stone).Frustum(8, r * 0.6f, r * 0.95f, h, h + 0.14f, TeamDark)
                     .Frustum(8, r * 0.95f, r * 0.3f, h + 0.14f, h + 0.44f, Team).Frustum(5, 0.05f, 0.17f, h + 0.5f, h + 0.68f, Team).Frustum(5, 0.17f, 0, h + 0.68f, h + 1.0f, Team);
                    break;
                case TowerKind.Barracks:
                    b.Box(new Vector3(0, h * 0.42f + 0.1f, 0), new Vector3(0.95f, h * 0.84f, 0.8f), Stone)
                     .Gable(1.15f, 1.0f, h * 0.84f + 0.1f, 0.5f, Team, Stone)
                     .Box(new Vector3(0, h * 0.84f + 0.61f, 0), new Vector3(1.2f, 0.09f, 0.12f), Stone)
                     .Box(new Vector3(0, 0.3f, -0.41f), new Vector3(0.3f, 0.42f, 0.06f), Dark)
                     .Box(new Vector3(0.36f, h + 0.75f, 0), new Vector3(0.07f, 0.8f, 0.07f), Dark)
                     .Box(new Vector3(0.62f, h + 1.0f, 0), new Vector3(0.48f, 0.32f, 0.06f), Team);
                    for (int i = 1; i < level; i++) b.Box(new Vector3(-0.56f + (i - 1) * 1.12f, 0.24f, 0.05f), new Vector3(0.3f, 0.36f, 0.5f), TeamDark);
                    break;
                case TowerKind.Cannon:
                    b.Frustum(8, r + 0.1f, r - 0.02f, 0.14f, h, Stone).Frustum(8, r + 0.12f, r + 0.12f, h, h + 0.16f, Team)
                     .Battlements(8, r + 0.05f, h + 0.16f, 0.14f, TeamDark)
                     .Frustum(8, 0.24f, 0.2f, h + 0.16f, h + 0.42f, Dark)
                     .Box(new Vector3(0, h + 0.4f, -0.34f), new Vector3(0.2f, 0.2f, 0.6f), Dark)
                     .Box(new Vector3(0, h + 0.4f, -0.64f), new Vector3(0.27f, 0.27f, 0.1f), Team);
                    break;
                default:
                    b.Frustum(10, r + 0.06f, r - 0.04f, 0.14f, h, Stone);
                    for (int i = 0; i < level; i++) { float y = 0.32f + i * 0.36f; b.Frustum(10, r + 0.05f, r + 0.04f, y, y + 0.11f, Team); }
                    b.Frustum(10, r + 0.02f, r + 0.15f, h, h + 0.12f, TeamDark).Battlements(8, r + 0.06f, h + 0.12f, 0.15f, Stone)
                     .Frustum(10, r - 0.04f, 0, h + 0.12f, h + 0.72f, Team)
                     .Box(new Vector3(0, 0.34f, -(r + 0.03f)), new Vector3(0.2f, 0.34f, 0.08f), Dark);
                    break;
            }
            return towers[key] = b.Build(kind + " " + level);
        }

        public static Mesh Board(Theme th, LevelDef def)
        {
            var b = new MeshBuilder(); var rng = new System.Random(def.Number);
            float R(float lo, float hi) => lo + (hi - lo) * (float)rng.NextDouble();
            b.Box(new Vector3(0, -0.6f, 0), new Vector3(60, 0.2f, 70), Solid(th.Ground));
            b.Box(new Vector3(0, -0.28f, 0), new Vector3(9f, 0.5f, 13.8f), Solid(th.Edge));
            for (int x = 0; x < 6; x++)
                for (int z = 0; z < 9; z++)
                    b.Box(new Vector3((x - 2.5f) * 1.5f, -0.05f, (z - 4) * 1.533f), new Vector3(1.5f, 0.1f, 1.533f), Solid((x + z) % 2 == 0 ? th.TileA : th.TileB));
            foreach (var r in def.Rocks)
            {
                if (Models.Env(th, "Rock_A") != null) break;
                var at = new Vector3(r.Pos.X, 0, r.Pos.Y); Color stone = Solid(Color.Lerp(th.Edge, Color.gray, 0.55f));
                b.Frustum(7, r.Radius, r.Radius * 0.6f, 0, r.Radius * 1.0f, stone, at).Frustum(5, r.Radius * 0.6f, r.Radius * 0.2f, r.Radius * 1.0f, r.Radius * 1.5f, stone * 1.12f, at)
                 .Frustum(6, r.Radius * 0.5f, r.Radius * 0.2f, 0, r.Radius * 0.6f, stone * 0.9f, at + new Vector3(r.Radius * 0.6f, 0, -r.Radius * 0.5f));
            }
            for (int i = 0; i < 90; i++)
            {
                var at = new Vector3(R(-13, 13), -0.5f, R(-15, 22));
                if (Mathf.Abs(at.x) < 5.4f && at.z > -8.6f) continue;
                float s = R(0.7f, 1.35f); Color leaf = Solid(th.Leaf * R(0.88f, 1.1f));
                b.Frustum(5, 0.12f * s, 0.1f * s, 0, 0.5f * s, Solid(th.Trunk), at)
                 .Frustum(7, 0.62f * s, 0.3f * s, 0.4f * s, 1.0f * s, leaf, at).Frustum(7, 0.46f * s, 0, 0.95f * s, 1.7f * s, leaf * 1.08f, at);
            }
            return b.Build("Board");
        }
    }
}
