using System;
using System.Collections.Generic;
using TowerWar.Sim;
using UnityEngine;

namespace TowerWar.Game
{
    public class TowerModel
    {
        public Mesh Body, Turret, Spin;
        /// <summary>Height of the roof.</summary>
        public float Top;
        /// <summary>Points on the skyline of the walls and of the moving part, measured from the meshes, for placing the badge.</summary>
        public Vector3[] Outline, Moving;
    }

    public class UnitModel
    {
        public const int Frames = 16, Idle = 16, Fall = 17, Count = 18;
        public readonly Mesh[] Poses = new Mesh[Count];
        /// <summary>False when the simple stand-in is used, which hops instead of running.</summary>
        public bool Baked;
    }

    /// <summary>
    /// Finds the sculpted meshes in Resources/Models by the names in Art/ART_BIBLE.md. Anything missing is replaced by a
    /// mesh built in code. The meshes already have Unity's axes, so their file transforms are ignored.
    /// </summary>
    public static class Models
    {
        static readonly string[] TowerNames = { "Keep", "Barracks", "Fortress", "Cannon", "Stable", "Mage" };
        static readonly float[] RoofHeights = { 1.35f, 1.75f, 2.2f, 2.6f }, KeepHeights = { 1.6f, 2.2f, 2.5f, 2.8f };
        static readonly Dictionary<int, TowerModel> towers = new Dictionary<int, TowerModel>();
        static readonly Dictionary<UnitKind, UnitModel> units = new Dictionary<UnitKind, UnitModel>();
        static readonly Dictionary<string, Mesh[]> files = new Dictionary<string, Mesh[]>();

        // The editor keeps statics between plays, which would hide newly imported models.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void Reset() { towers.Clear(); units.Clear(); files.Clear(); }

        /// <summary>Returns the named mesh of a model file, or null.</summary>
        public static Mesh Find(string file, string name)
        {
            if (!files.TryGetValue(file, out var all)) files[file] = all = Resources.LoadAll<Mesh>("Models/" + file);
            foreach (var m in all) if (m != null && Same(m.name, name)) return m;
            return null;
        }

        /// <summary>Blender adds ".001" when several objects share a name, so that ending is ignored.</summary>
        static bool Same(string mesh, string name) =>
            mesh == name || mesh.Length == name.Length + 4 && mesh[name.Length] == '.' && mesh.StartsWith(name, StringComparison.Ordinal);

        public static TowerModel Tower(TowerKind kind, int tier)
        {
            int key = (int)kind * 10 + tier;
            if (towers.TryGetValue(key, out var t) && t.Body != null) return t;
            string file = $"Towers/{TowerNames[(int)kind]}_T{tier}";
            t = new TowerModel { Body = Find(file, "Body"), Turret = Find(file, "Turret"), Spin = Find(file, "Spin") };
            if (t.Body == null) t = new TowerModel { Body = Art.TowerMesh(kind, tier), Top = Art.TowerTop(kind, tier) };
            else
            {
                float top = t.Body.bounds.max.y;
                if (t.Turret != null) top = Mathf.Max(top, t.Turret.bounds.max.y);
                if (t.Spin != null) top = Mathf.Max(top, t.Spin.bounds.max.y);
                // Flagpoles reach above the roof, so the guide's roof height is the limit.
                t.Top = Mathf.Min(top, (kind == TowerKind.Normal ? KeepHeights : RoofHeights)[tier - 1]);
            }
            t.Outline = Measure(t.Body, false); t.Moving = Measure(t.Turret != null ? t.Turret : t.Spin, true);
            return towers[key] = t;
        }

        const int Columns = 16, Slopes = 6;

        /// <summary>
        /// Finds the points that can form the skyline of a model. Imported meshes keep no copy for scripts, so their
        /// vertices are read back from the graphics card, once per model while a level loads.
        /// </summary>
        /// <param name="turns">For a part that rotates: looks in all directions instead of dividing the front into columns.</param>
        static Vector3[] Measure(Mesh m, bool turns)
        {
            if (m == null) return Array.Empty<Vector3>();
            var best = new Vector3[Columns * Slopes]; var far = new float[best.Length]; int found = 0;
            for (int i = 0; i < far.Length; i++) far[i] = -99;
            void Note(Vector3 p)
            {
                int first = turns ? 0 : Mathf.Clamp((int)((p.x + 0.8f) / 1.6f * Columns), 0, Columns - 1), last = turns ? Columns - 1 : first;
                for (int c = first; c <= last; c++)
                {
                    float depth = p.z; if (turns) { float a = c * Mathf.PI * 2 / Columns; depth = p.x * Mathf.Cos(a) + p.z * Mathf.Sin(a); }
                    for (int k = 0; k < Slopes; k++)
                    {
                        // From nearly overhead to rather flat views.
                        float high = 0.25f + 0.1f * k, d = p.y * high + depth * Mathf.Sqrt(1 - high * high); int i = c * Slopes + k;
                        if (d <= far[i]) continue;
                        if (far[i] < -98) found++; far[i] = d; best[i] = p;
                    }
                }
            }
            try
            {
                if (m.isReadable) foreach (var p in m.vertices) Note(p);
                else
                {
                    int stream = m.GetVertexAttributeStream(UnityEngine.Rendering.VertexAttribute.Position), offset = m.GetVertexAttributeOffset(UnityEngine.Rendering.VertexAttribute.Position) / 4, stride = m.GetVertexBufferStride(stream) / 4;
                    using var buffer = m.GetVertexBuffer(stream); var data = new float[m.vertexCount * stride]; buffer.GetData(data);
                    for (int i = offset; i + 2 < data.Length; i += stride) Note(new Vector3(data[i], data[i + 1], data[i + 2]));
                }
            }
            catch (Exception e) { Debug.LogWarning("Could not measure " + m.name + ": " + e.Message); found = 0; }
            if (found == 0) { Vector3 c = m.bounds.center, x = m.bounds.extents; return new[] { new Vector3(c.x, c.y + x.y, c.z), new Vector3(c.x, c.y, c.z + x.z), new Vector3(c.x, c.y, c.z - x.z) }; }
            var result = new Vector3[found]; for (int i = 0, k = 0; i < far.Length; i++) if (far[i] > -98) result[k++] = best[i];
            return result;
        }

        public static UnitModel Unit(UnitKind kind)
        {
            if (units.TryGetValue(kind, out var u) && u.Poses[0] != null) return u;
            string file = "Units/" + kind; u = new UnitModel { Baked = true };
            for (int i = 0; i < UnitModel.Count; i++)
            {
                u.Poses[i] = Find(file, i < UnitModel.Frames ? $"Run_{i:00}" : i == UnitModel.Idle ? "Idle" : "Fall");
                if (i < UnitModel.Frames && u.Poses[i] == null) { u.Baked = false; break; }
            }
            for (int i = 0; i < UnitModel.Count; i++)
                if (!u.Baked) u.Poses[i] = Art.Soldier; else if (u.Poses[i] == null) u.Poses[i] = u.Poses[0];
            return units[kind] = u;
        }

        public static Mesh Crown => Find("Env/Boss", "Crown") ?? Art.Crown;
        public static Mesh Emblem => Find("Env/Boss", "Emblem") ?? Art.Emblem;

        public static Mesh Env(Theme theme, string name) => Find("Env/" + theme.Name.Replace(" ", ""), name);
    }
}
