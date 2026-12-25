using System.Collections.Generic;
using TowerWar.Sim;
using UnityEngine;

namespace TowerWar.Game
{
    /// <summary>The curve on which one charge is drawn. The road, its soldiers and the player's swipes all follow it.</summary>
    public class LaneShape
    {
        public const int Points = 25;
        public int From, To;
        /// <summary>Goes up whenever the curve moves, so that the road knows when to rebuild its mesh.</summary>
        public int Version;
        /// <summary>Length of the visible road, from the foot of one tower to the foot of the other.</summary>
        public float Length;
        /// <summary>Up to two stretches beside other towers where the road fades: centre and half length of each.</summary>
        public Vector4 Quiet;
        internal float Start, End, StartGoal, EndGoal, Lead, Tail, SimLength, Sum; internal bool Live, Fresh = true;
        internal readonly Vector3[] P = new Vector3[Points]; internal readonly float[] Along = new float[Points];
        internal Vector3 InDir, OutDir;

        /// <summary>Where a soldier stands along the road, from his progress in the simulation. Below zero he is still leaving the gate.</summary>
        public float Map(float dist) => (dist - LaneMap.SimStart) / Mathf.Max(0.1f, SimLength - LaneMap.SimStart - LaneMap.SimEnd) * (Lead + Length + Tail) - Lead;
        /// <summary>Drawn distance per unit of simulated distance.</summary>
        public float Stretch => (Lead + Length + Tail) / Mathf.Max(0.1f, SimLength - LaneMap.SimStart - LaneMap.SimEnd);
        /// <summary>The gate of the target, in the same measure as <see cref="Map"/>.</summary>
        public float Gate => Length + Tail;

        public Vector3 At(float s, out Vector3 dir)
        {
            if (s <= 0) { dir = OutDir; return P[0] + OutDir * s; }
            if (s >= Length) { dir = InDir; return P[Points - 1] + InDir * (s - Length); }
            int i = Mathf.Min(Points - 2, (int)(s / Length * (Points - 1)));
            while (i > 0 && Along[i] > s) i--;
            while (i < Points - 2 && Along[i + 1] < s) i++;
            Vector3 a = P[i], b = P[i + 1]; float k = (s - Along[i]) / Mathf.Max(0.0001f, Along[i + 1] - Along[i]);
            // Turning gradually between corners keeps the soldiers from snapping round.
            Vector3 d = b - a, before = i > 0 ? a - P[i - 1] : d, after = i < Points - 2 ? P[i + 2] - b : d;
            dir = Vector3.Lerp(before + d, d + after, k).normalized; return a + d * k;
        }
    }

    /// <summary>
    /// Decides where the charges run. The simulation joins the centres of towers with straight lines; on screen the ends
    /// fan out around each base, opposed charges keep to their own side, and a road that only passes a tower swerves clear.
    /// </summary>
    public class LaneMap
    {
        public const float Width = 0.29f, Side = 0.225f, HeadHalf = 0.35f;
        /// <summary>Where the rules let a soldier out and count him as arrived, measured from the tower centres.</summary>
        internal const float SimStart = 0.45f, SimEnd = World.TowerRadius * 0.7f;
        /// <summary>Radius of a tower's plinth at size 1.</summary>
        const float Plinth = 0.72f, MaxSwerve = 0.45f;

        struct Hook { public LaneShape S; public bool End; public float Angle, Half; }

        readonly int n; readonly LaneShape[] shapes; readonly List<LaneShape> live = new List<LaneShape>();
        readonly List<Hook>[] hooks; readonly float[] radius, hidden; readonly Vector3[] at;

        public LaneMap(World w)
        {
            n = w.Towers.Count; shapes = new LaneShape[n * n]; hooks = new List<Hook>[n]; radius = new float[n]; hidden = new float[n]; at = new Vector3[n];
            for (int i = 0; i < n; i++) { hooks[i] = new List<Hook>(); at[i] = new Vector3(w.Towers[i].Pos.X, 0, w.Towers[i].Pos.Y); }
        }

        /// <summary>The curve between two towers, which exists while there is a charge or a soldier on it.</summary>
        public LaneShape Get(int from, int to) => shapes[from * n + to];

        public void Update(World w, List<TowerView> views, float dt)
        {
            for (int i = 0; i < n; i++)
            {
                float r = Plinth * views[i].Size + 0.03f, h = Mathf.Max(0, views[i].Behind - r);
                radius[i] = radius[i] == 0 ? r : Mathf.MoveTowards(radius[i], r, dt * 1.5f); hidden[i] = Mathf.MoveTowards(hidden[i], h, dt * 2); hooks[i].Clear();
            }
            foreach (var s in live) s.Live = false;
            foreach (var t in w.Towers) foreach (var l in t.Links) Use(w, t.Id, l.To.Id);
            for (int i = 0; i < w.Lanes.Length; i++) if (w.Lanes[i].Count > 0) Use(w, i / n, i % n);
            for (int i = live.Count - 1; i >= 0; i--) if (!live[i].Live) { live[i].Fresh = true; live.RemoveAt(i); }

            foreach (var s in live)
            {
                Vector3 d = at[s.To] - at[s.From]; float heading = Mathf.Atan2(d.z, d.x);
                Hang(s.From, new Hook { S = s, Angle = heading - Side / radius[s.From], Half = Width * 0.5f + 0.05f });
                Hang(s.To, new Hook { S = s, End = true, Angle = heading + Mathf.PI + Side / radius[s.To], Half = HeadHalf });
            }
            for (int i = 0; i < n; i++) if (hooks[i].Count > 0) Spread(i);
            foreach (var s in live)
            {
                float k = s.Fresh ? 1 : 1 - Mathf.Exp(-9 * dt), a = Turn(s.Start, s.StartGoal, k), b = Turn(s.End, s.EndGoal, k);
                float rough = Mathf.Abs(a - s.Start) + Mathf.Abs(b - s.End) + Mathf.Abs(Checksum(s) - s.Sum);
                if (!s.Fresh && rough < 0.0015f) continue;
                s.Start = a; s.End = b; s.Sum = Checksum(s); s.Fresh = false; Bend(s);
            }
        }

        /// <summary>Changes when any tower that this road has to respect changes size.</summary>
        float Checksum(LaneShape s) { float c = hidden[s.To] + hidden[s.From]; for (int i = 0; i < n; i++) c += radius[i] * (1 + i * 0.13f); return c; }

        void Use(World w, int from, int to)
        {
            ref var s = ref shapes[from * n + to];
            s ??= new LaneShape { From = from, To = to, SimLength = V2.Dist(w.Towers[from].Pos, w.Towers[to].Pos) };
            if (s.Live) return;
            s.Live = true; if (!live.Contains(s)) live.Add(s);
        }

        /// <summary>Keeps the ends at one tower sorted by direction, so that spreading them never makes roads cross.</summary>
        void Hang(int tower, Hook h)
        {
            h.Angle = Mathf.Repeat(h.Angle, Mathf.PI * 2); var list = hooks[tower]; int i = list.Count;
            while (i > 0 && list[i - 1].Angle > h.Angle) i--;
            list.Insert(i, h);
        }

        /// <summary>Pushes the ends apart until each has room for its marker. The badge above the tower takes a place too.</summary>
        void Spread(int tower)
        {
            var list = hooks[tower]; float r = radius[tower];
            Hang(tower, new Hook { Angle = Mathf.PI * 0.5f, Half = 0.27f });
            int c = list.Count; float all = 0; foreach (var h in list) all += h.Half * 2 / r;
            float squash = Mathf.Min(1, 5.6f / all);
            for (int pass = 0; pass < 14; pass++)
                for (int i = 0; i < c; i++)
                {
                    int j = (i + 1) % c; if (i == j) continue;
                    var a = list[i]; var b = list[j];
                    float gap = b.Angle - a.Angle + (j == 0 ? Mathf.PI * 2 : 0), need = (a.Half + b.Half) / r * squash - gap;
                    if (need <= 0.001f) continue;
                    if (a.S == null) b.Angle += need; else if (b.S == null) a.Angle -= need; else { a.Angle -= need * 0.5f; b.Angle += need * 0.5f; }
                    list[i] = a; list[j] = b;
                }
            foreach (var h in list) if (h.S != null) { if (h.End) h.S.EndGoal = h.Angle; else h.S.StartGoal = h.Angle; }
        }

        static float Turn(float from, float to, float k) => from + (Mathf.Repeat(to - from + Mathf.PI, Mathf.PI * 2) - Mathf.PI) * k;

        /// <summary>A place at the foot of a tower, or beyond its roof when the tower itself would hide the foot.</summary>
        Vector3 Foot(int tower, float angle, float reach, float clear)
        {
            float x = Mathf.Cos(angle), z = Mathf.Sin(angle), r = radius[tower] + clear;
            // The roof is narrow, so only what lies straight behind it is hidden.
            return at[tower] + new Vector3(x * r, 0, z * r + Mathf.Pow(Mathf.Max(0, z), 3) * hidden[tower] * reach);
        }

        void Bend(LaneShape s)
        {
            Vector3 a = at[s.From], b = at[s.To], axis = b - a; float whole = axis.magnitude; axis /= whole; var right = new Vector3(axis.z, 0, -axis.x);
            // Close neighbours leave no room to reach past the roof.
            float reach = Mathf.Clamp01((whole - radius[s.From] - radius[s.To] - 0.5f) / 1.1f);
            Vector3 p = Foot(s.From, s.Start, reach * 0.6f, 0), q = Foot(s.To, s.End, reach, 0.04f);
            for (int i = 0; i < LaneShape.Points; i++) s.P[i] = Vector3.Lerp(p, q, i / (LaneShape.Points - 1f));

            for (int c = 0; c < n; c++)
            {
                if (c == s.From || c == s.To) continue;
                Vector3 d = at[c] - a; float along = Vector3.Dot(d, axis), off = Vector3.Dot(d, right);
                if (along < 0 || along > whole) continue;
                // Both directions of a pair swerve alike, so the gap between them stays the same.
                float need = Mathf.Min(MaxSwerve, radius[c] + Side + Width * 0.5f + 0.10f - Mathf.Abs(off)); if (need <= 0) continue;
                float span = radius[c] * 1.4f + 0.7f, push = off > 0 ? -need : need;
                for (int i = 1; i < LaneShape.Points - 1; i++)
                {
                    float x = Vector3.Dot(s.P[i] - a, axis), k = Mathf.Abs(x - along) / span, end = i / (LaneShape.Points - 1f); if (k >= 1) continue;
                    float ease = Mathf.SmoothStep(0, 1, Mathf.Min(end, 1 - end) * 5);
                    s.P[i] += right * (push * ease * (0.5f + 0.5f * Mathf.Cos(k * Mathf.PI)));
                }
            }

            s.Along[0] = 0; for (int i = 1; i < LaneShape.Points; i++) s.Along[i] = s.Along[i - 1] + (s.P[i] - s.P[i - 1]).magnitude;
            s.Length = Mathf.Max(0.05f, s.Along[LaneShape.Points - 1]); s.Version++;
            // Gates lie inside the walls, on the way to the middle of the tower.
            Vector3 lead = p - a, tail = b - q; float inA = radius[s.From] * 0.62f, inB = radius[s.To] * 0.62f;
            s.Lead = Mathf.Max(0.05f, lead.magnitude - inA); s.Tail = Mathf.Max(0.05f, tail.magnitude - inB); s.OutDir = lead.normalized; s.InDir = tail.normalized;
            s.Quiet = Passing(s);
        }

        /// <summary>Finds the towers that a road brushes past without stopping.</summary>
        Vector4 Passing(LaneShape s)
        {
            var quiet = new Vector4(-9, 0.01f, -9, 0.01f); int found = 0;
            for (int c = 0; c < n && found < 2; c++)
            {
                if (c == s.From || c == s.To) continue;
                float best = 99, where = 0;
                for (int i = 0; i < LaneShape.Points; i++) { float d = (s.P[i] - at[c]).sqrMagnitude; if (d < best) { best = d; where = s.Along[i]; } }
                float near = radius[c] + Width * 0.5f + 0.34f;
                if (best > near * near || where < 0.35f || where > s.Length - 0.75f) continue;
                float half = Mathf.Min(0.62f, Mathf.Min(where, s.Length - 0.4f - where));
                if (found++ == 0) { quiet.x = where; quiet.y = half; } else { quiet.z = where; quiet.w = half; }
            }
            return quiet;
        }
    }
}
