using System.Collections.Generic;
using TowerWar.Sim;
using UnityEngine;
using UnityEngine.Rendering;

namespace TowerWar.Game
{
    /// <summary>
    /// Draws every soldier: runners on the roads, guards beside towers and the fallen. Each combination of kind, team and
    /// pose is one instanced call, and runners share four marching beats, so a kind needs at most four run poses at once.
    /// </summary>
    public class Army
    {
        /// <summary>What a body does before it is flung: trades a blow, runs on until a cannonball lands, or slips through a gate.</summary>
        enum Act : byte { Fall, Strike, Doomed, Enter }
        struct Body { public Vector3 P, V, From, Meet, Axis, Dir, Out; public Quaternion Turn; public float Age, Angle, Wait, Whole; public UnitKind Kind; public int Team, Pose; public Act Act; public bool Lead, Gone; public Color Foe; }

        /// <summary>How a soldier appears, which may lag a little behind the simulation so that crowds keep their distance.</summary>
        class Mark
        {
            public int Id, Owner, To, Frame; public UnitKind Kind; public V2 Sim; public float Left, Along, Pace, Swing; public bool Taken; public LaneShape Lane;
            public Vector3 At, Dir, Out;
        }

        const int Kinds = 6, Beats = 4, MaxFallen = 90, MaxInstances = 1000, MaxPairs = 2;
        const float SwingTime = 0.18f, HitAt = 0.08f, EnterTime = 0.13f, FallTime = 0.4f, Scale = 1.0f, StandInScale = 1.4f;
        /// <summary>Half the distance between two duellists, and how far a soldier may trail his place in the simulation.</summary>
        const float Reach = 0.25f, MaxLag = 0.8f;
        /// <summary>Ground covered by one loop of two steps, so that planted feet stay put: the rigs in Art/units print it.</summary>
        static readonly float[] Stride = { 0.889f, 0.889f, 0.793f, 1.05f, 1.152f, 0.829f };

        readonly UnitModel[] models = new UnitModel[Kinds];
        readonly List<Matrix4x4>[] buckets; readonly List<int> used = new List<int>(256);
        readonly List<Body> fallen = new List<Body>(MaxFallen);
        readonly Dictionary<Unit, Mark> marks = new Dictionary<Unit, Mark>(256); readonly List<Unit> gone = new List<Unit>(64); readonly Stack<Mark> pool = new Stack<Mark>(); int frame;
        // Distance covered by an unhindered soldier of each kind, side and slowness: the drum they march to.
        readonly float[] drum = new float[Kinds * 4];
        readonly RenderParams[] looks; readonly Fx fx; readonly LaneMap lanes;
        /// <summary>0 to 1: how strongly the weapons of the player's soldiers glow during a rush.</summary>
        public float Rush;

        public Army(Fx effects, LaneMap map)
        {
            fx = effects; lanes = map;
            for (int i = 0; i < Kinds; i++) models[i] = Models.Unit((UnitKind)i);
            buckets = new List<Matrix4x4>[Kinds * UnitModel.Count * Art.Teams.Length];
            looks = new RenderParams[Art.Teams.Length];
            for (int i = 0; i < looks.Length; i++)
                looks[i] = new RenderParams(Art.Solid(i)) { shadowCastingMode = ShadowCastingMode.On, receiveShadows = true, worldBounds = new Bounds(Vector3.zero, Vector3.one * 60) };
        }

        /// <summary>Closest that a soldier is drawn behind the one in front.</summary>
        static float Room(UnitKind kind) => kind == UnitKind.Cavalry ? 0.66f : kind == UnitKind.Knight ? 0.50f : 0.45f;

        void Add(UnitKind kind, int pose, int team, in Matrix4x4 m)
        {
            int i = ((int)kind * UnitModel.Count + pose) * Art.Teams.Length + team;
            var list = buckets[i] ??= new List<Matrix4x4>(64);
            if (list.Count == 0) used.Add(i);
            if (list.Count < MaxInstances) list.Add(m);
        }

        static int DrumOf(UnitKind kind, bool player, bool slowed) => (int)kind * 4 + (player ? 2 : 0) + (slowed ? 1 : 0);

        /// <param name="blend">How far the frame lies between the previous rules step and the latest.</param>
        public void March(World w, float dt, float blend)
        {
            if (w.Winner == 0)
                for (int k = 0; k < Kinds; k++)
                    for (int s = 0; s < 4; s++) drum[k * 4 + s] += w.SpeedOf((UnitKind)k, s >= 2 ? World.Player : 2, (s & 1) == 1) * dt;

            int n = w.Towers.Count; float cheer = Time.time; frame++;
            foreach (var lane in w.Lanes)
            {
                if (lane.Count == 0) continue;
                var shape = lanes.Get(lane[0].From, lane[0].To); if (shape == null) continue;
                // Where two charges meet, both leaders stop a body's length apart, raise their weapons and face each other.
                var facing = w.Lanes[lane[0].To * n + lane[0].From]; bool contested = facing.Count > 0 && facing[0].Owner != lane[0].Owner;
                float limit = float.MaxValue, tension = 0, room = 0; Vector3 meet = default;
                if (contested && lanes.Get(lane[0].To, lane[0].From) is LaneShape other)
                {
                    float mine = shape.Map(Mathf.Lerp(lane[0].Prev, lane[0].Dist, blend)), theirs = other.Map(Mathf.Lerp(facing[0].Prev, facing[0].Dist, blend));
                    float between = shape.Length - mine - theirs * (shape.Length / other.Length), middle = mine + between * 0.5f;
                    limit = middle - Reach; tension = Mathf.Clamp01(1 - (between - 2 * Reach) / 0.7f);
                    meet = (shape.At(middle, out _) + other.At(other.Length - middle * (other.Length / shape.Length), out _)) * 0.5f;
                }
                for (int i = 0; i < lane.Count; i++)
                {
                    var u = lane[i]; float dist = Mathf.Lerp(u.Prev, u.Dist, blend), raw = shape.Map(dist), size = Mathf.Clamp01((dist - LaneMap.SimStart) * 5) * Scale;
                    if (!marks.TryGetValue(u, out var m)) marks[u] = m = pool.Count > 0 ? pool.Pop() : new Mark();
                    if (m.Id != u.Id + 1) { m.Id = u.Id + 1; m.Along = raw; m.Pace = 1; m.Swing = 0; }
                    float speed = w.SpeedOf(u.Kind, u.Owner, u.Slowed) * shape.Stretch, before = m.Along, goal = Mathf.Min(raw, i == 0 ? limit : limit - room);
                    // Held back by those in front, a soldier waits; with room again, he hurries to catch up.
                    if (goal > m.Along) m.Along = Mathf.Min(goal, m.Along + speed * 1.7f * dt);
                    m.Along = Mathf.Max(m.Along, raw - MaxLag);
                    if (dt > 0) m.Pace = Mathf.Lerp(m.Pace, Mathf.Clamp01((m.Along - before) / (speed * dt + 0.0001f)), 1 - Mathf.Exp(-14 * dt));
                    limit = m.Along; room = Room(u.Kind);

                    Vector3 at = shape.At(m.Along, out var dir), right = new Vector3(dir.z, 0, -dir.x); at += right * ((u.Id % 3 - 1) * 0.03f);
                    float ready = i == 0 ? tension : 0; var look = dir;
                    if (ready > 0)
                    {
                        Vector3 to = meet - at; to.y = 0; look = Vector3.Slerp(dir, to.sqrMagnitude > 0.01f ? to.normalized : dir, ready * 0.8f);
                        at += (meet - dir * Reach - at) * (ready * 0.45f);
                    }
                    m.Frame = frame; m.Owner = u.Owner; m.To = u.To; m.Kind = u.Kind; m.Sim = w.PosOf(u); m.Left = u.Length - u.Dist; m.At = at; m.Dir = dir; m.Out = right; m.Taken = false; m.Lane = shape;
                    var turn = Quaternion.LookRotation(look); if (size > 0.5f) fx.Blob(at, 0.26f * size);
                    if (w.Winner != 0)
                    {
                        if (u.Owner == w.Winner) { at.y += Hop(cheer, u.Id); turn = Quaternion.Euler(0, 180 + 25 * Mathf.Sin(cheer * 5 + u.Id), 0); }
                        Add(u.Kind, UnitModel.Idle, u.Owner, Matrix4x4.TRS(at, turn, new Vector3(size, size, size)));
                        continue;
                    }
                    if (dt > 0)
                    {
                        if (m.Pace > 0.5f && Random.value < dt * (u.Kind == UnitKind.Cavalry ? 5f : 1.6f)) fx.Dust(at, dir, u.Kind == UnitKind.Cavalry ? 0.19f : 0.13f);
                        if (u.Slowed && Random.value < dt * 2f) fx.Frost(at);
                    }
                    if (Rush > 0 && u.Owner == World.Player && size > 0.5f) fx.SoldierTrail(at, dir, Art.Teams[World.Player], Rush * m.Pace);
                    bool waiting = m.Pace < 0.35f;
                    if (m.Swing > 0) { m.Swing -= dt; turn *= Swing(1 - Mathf.Max(0, m.Swing) / SwingTime, ref at, look); }
                    else if (ready > 0 || waiting) turn *= Swing(Mathf.Max(ready * 0.3f, waiting ? 0.12f : 0), ref at, look);
                    int pose = waiting ? UnitModel.Idle : 0; var model = models[(int)u.Kind]; float tall = size;
                    if (!model.Baked) { size *= StandInScale; tall = size; if (!waiting) at.y += Mathf.Abs(Mathf.Sin(m.Along * 7 + u.Id)) * 0.1f; }
                    else if (waiting) tall *= 1 + 0.025f * Mathf.Sin(cheer * 5 + u.Id); else pose = Pose(u, m.Along);
                    Add(u.Kind, pose, u.Owner, Matrix4x4.TRS(at, turn, new Vector3(size, tall, size)));
                }
            }
            foreach (var kv in marks) if (kv.Value.Frame != frame) gone.Add(kv.Key);
            foreach (var u in gone) { pool.Push(marks[u]); marks[u].Id = 0; marks.Remove(u); }
            gone.Clear();
        }

        /// <summary>The soldier that an event speaks of: the nearest of his side and kind to where it happened.</summary>
        Mark Find(int team, UnitKind kind, V2 at)
        {
            Mark best = null; float bd = 0.6f;
            foreach (var kv in marks)
            {
                var m = kv.Value; if (m.Taken || m.Owner != team || m.Kind != kind) continue;
                float d = V2.Dist(m.Sim, at); if (d < bd) { bd = d; best = m; }
            }
            return best;
        }

        public static float Hop(float time, int id) { float h = Mathf.Abs(Mathf.Sin(time * (6.2f + id % 3 * 0.5f) + id * 1.7f)); return 0.26f * h; }

        /// <summary>A whole-body cut: the first third winds up over the right shoulder, the rest whips across with a lunge.</summary>
        static Quaternion Swing(float t, ref Vector3 at, Vector3 dir)
        {
            float yaw, lean, step;
            if (t < 0.3f) { float k = t / 0.3f; yaw = 48 * k; lean = -14 * k; step = 0; }
            else { float k = Mathf.Min(1, (t - 0.3f) / 0.4f); k = 1 - (1 - k) * (1 - k); yaw = Mathf.Lerp(48, -62, k); lean = Mathf.Lerp(-14, 24, k); step = 0.13f * k; at.y += 0.10f * Mathf.Sin(k * Mathf.PI); }
            at += dir * step; return Quaternion.Euler(lean, yaw, 0);
        }

        int Pose(Unit u, float dist)
        {
            float stride = Stride[(int)u.Kind] * Scale, own = dist / stride, beat = drum[DrumOf(u.Kind, u.Owner == World.Player, u.Slowed)] / stride;
            if (u.Beat >= 0) { float off = own - beat - u.Beat / (float)Beats; off -= Mathf.Round(off); if (Mathf.Abs(off) > 0.2f) u.Beat = -1; }
            if (u.Beat < 0) u.Beat = Mathf.RoundToInt((own - beat) * Beats) & (Beats - 1);
            float phase = beat + u.Beat / (float)Beats;
            return (int)((phase - Mathf.Floor(phase)) * UnitModel.Frames) & (UnitModel.Frames - 1);
        }

        /// <param name="grow">0 to 1 as the guard steps out.</param>
        /// <param name="cheer">Jumping for joy after a victory.</param>
        public void Guard(UnitKind kind, int team, Vector3 at, float yaw, float grow, float breath, bool cheer, int id)
        {
            fx.Blob(at, 0.26f * grow); float lean = 0, chest = 0;
            if (cheer) { at.y += Hop(Time.time, id); yaw += 28 * Mathf.Sin(Time.time * 5.5f + id); }
            else
            {
                // Chests rise and fall, weight shifts from foot to foot, and now and then somebody looks about.
                chest = Mathf.Sin(breath); lean = 1.6f * Mathf.Sin(breath * 0.43f + id); yaw += 9 * Mathf.Sin(breath * 0.21f + id * 2.1f) + 2 * chest;
            }
            float s = grow * (models[(int)kind].Baked ? Scale : StandInScale) * 0.94f;
            Add(kind, UnitModel.Idle, team, Matrix4x4.TRS(at, Quaternion.Euler(-0.8f * chest, yaw, lean), new Vector3(s * (1 + 0.010f * chest), s * (1 + 0.030f * chest), s * (1 + 0.016f * chest))));
        }

        /// <summary>Both sides lunge, blades meet in a flash, and whoever died is flung off the road.</summary>
        public void Clash(in SimEvent e, Vector3 at, Vector3 dir)
        {
            var a = Find(e.Owner, e.Unit, e.Pos); if (a != null) a.Taken = true;
            var b = Find(e.PrevOwner, e.PrevUnit, e.Pos); if (a != null) a.Taken = e.Died; if (b != null) b.Taken = e.PrevDied;
            var right = new Vector3(dir.z, 0, -dir.x); Vector3 p = a != null ? a.At : at - dir * Reach + right * 0.2f, q = b != null ? b.At : at + dir * Reach - right * 0.2f, meet = (p + q) * 0.5f;
            Vector3 face = q - p; face.y = 0; face = face.sqrMagnitude > 0.01f && Vector3.Dot(face, dir) > 0 ? face.normalized : dir;
            int pairs = 0; foreach (var f in fallen) if (f.Act == Act.Strike && f.Lead && (f.Meet - meet).sqrMagnitude < 0.8f) pairs++;
            // A third pair on the same spot would only be a tangle of limbs, so it is over in a puff.
            if (pairs >= MaxPairs)
            {
                if (e.Died) fx.Poof(p, Art.Teams[e.Owner]); if (e.PrevDied) fx.Poof(q, Art.Teams[e.PrevOwner]);
                return;
            }
            bool lead = true;
            if (e.Died) { Strike(e.Unit, e.Owner, p, face, a != null ? a.Out : right, meet, lead, e.PrevOwner); lead = false; } else if (a != null) a.Swing = SwingTime;
            if (e.PrevDied) Strike(e.PrevUnit, e.PrevOwner, q, -face, b != null ? b.Out : -right, meet, lead, e.Owner); else if (b != null) b.Swing = SwingTime;
        }

        void Strike(UnitKind kind, int team, Vector3 from, Vector3 dir, Vector3 away, Vector3 meet, bool lead, int foe)
        {
            if (fallen.Count >= MaxFallen) return;
            fallen.Add(new Body { P = meet - dir * Reach, From = from, Meet = meet, Dir = dir, Out = away, Turn = Quaternion.LookRotation(dir), Wait = SwingTime, Whole = SwingTime, Kind = kind, Team = team, Pose = 4, Act = Act.Strike, Lead = lead, Foe = Art.Teams[foe] });
        }

        /// <summary>Hit from afar: keeps running until the ball lands.</summary>
        /// <param name="pace">How fast he runs.</param>
        /// <returns>Where the ball will meet him.</returns>
        public Vector3 Shot(in SimEvent e, Vector3 at, Vector3 dir, float pace, float flight)
        {
            var m = Find(e.PrevOwner, e.PrevUnit, e.Pos); if (m != null) { at = m.At; dir = m.Dir; pace *= m.Pace; m.Taken = e.PrevDied; }
            if (e.PrevDied && fallen.Count < MaxFallen)
                fallen.Add(new Body { P = at, V = dir * pace, Dir = dir, Out = new Vector3(dir.z, 0, -dir.x), Turn = Quaternion.LookRotation(dir), Wait = flight, Whole = flight, Kind = e.PrevUnit, Team = e.PrevOwner, Act = Act.Doomed });
            return at + dir * (pace * flight);
        }

        /// <summary>The last strides into a gate, where the simulation has already counted the soldier.</summary>
        /// <returns>Where the foot of the tower was reached.</returns>
        public Vector3 Enter(int tower, int team, Vector3 centre, out Vector3 dir)
        {
            Mark m = null; dir = Vector3.forward;
            foreach (var kv in marks) { var k = kv.Value; if (!k.Taken && k.To == tower && k.Owner == team && k.Left < World.TowerRadius && (m == null || k.Left < m.Left)) m = k; }
            if (m == null) return centre;
            m.Taken = true; Vector3 gate = m.Lane.At(m.Lane.Gate, out dir), way = gate - m.At; float time = Mathf.Clamp(way.magnitude / 4.5f, EnterTime, 0.3f);
            if (fallen.Count < MaxFallen)
                fallen.Add(new Body { P = m.At, V = way / time, Dir = dir, Turn = Quaternion.LookRotation(way.sqrMagnitude > 0.01f ? way : dir), Wait = time, Whole = time, Kind = m.Kind, Team = team, Pose = 2, Act = Act.Enter });
            return m.Lane.At(m.Lane.Length, out _);
        }

        void Fling(ref Body f)
        {
            // Everybody falls to the outside of his own road, so the way between the towers stays clear.
            bool blast = f.Act == Act.Doomed; f.Act = Act.Fall; f.Wait = 0; f.Axis = Vector3.Cross(Vector3.up, f.Out);
            f.V = f.Out * Random.Range(2.2f, 3.0f) - f.Dir * Random.Range(0.1f, 0.7f) + Vector3.up * (blast ? Random.Range(2.8f, 3.4f) : Random.Range(2.0f, 2.6f));
        }

        void Tumble(float dt)
        {
            for (int i = fallen.Count - 1; i >= 0; i--)
            {
                var f = fallen[i]; float scale = models[(int)f.Kind].Baked ? Scale : StandInScale;
                if (f.Act != Act.Fall)
                {
                    float before = f.Wait; f.Wait -= dt; float k = 1 - Mathf.Max(0, f.Wait) / f.Whole; var at = f.P; var turn2 = f.Turn; float s2 = scale; int pose = f.Pose;
                    if (f.Act == Act.Strike)
                    {
                        float hit = SwingTime - HitAt; if (f.Lead && before > hit && f.Wait <= hit) fx.Clash(f.Meet, f.Dir, Art.Teams[f.Team], f.Foe);
                        at = Vector3.Lerp(f.From, f.P, k * 2.5f); turn2 *= Swing(0.3f + 0.7f * k, ref at, f.Dir); if (f.Wait <= 0) f.P = at;
                    }
                    else
                    {
                        f.P += f.V * dt; at = f.P;
                        if (f.Act == Act.Doomed) pose = (int)(Mathf.Max(0, f.Wait) * 38) & (UnitModel.Frames - 1);
                        else { s2 *= 1 - 0.75f * k * k * k; at.y += 0.12f * Mathf.Sin(k * Mathf.PI); }
                    }
                    if (f.Wait <= 0)
                    {
                        if (f.Act == Act.Enter) { Remove(i); continue; }
                        Fling(ref f);
                    }
                    fallen[i] = f; fx.Blob(at, 0.26f * s2);
                    Add(f.Kind, pose, f.Team, Matrix4x4.TRS(at, turn2, new Vector3(s2, s2, s2)));
                    continue;
                }
                f.Age += dt / FallTime;
                if (f.Age >= 1) { Remove(i); continue; }
                if (!f.Gone && f.Age > 0.7f) { f.Gone = true; fx.Poof(f.P, Art.Teams[f.Team]); }
                f.V.y -= 12f * dt; f.P += f.V * dt; f.Angle -= 520f * dt * (1 - f.Age * 0.5f);
                if (f.P.y < 0) { f.P.y = 0; f.V = new Vector3(f.V.x * 0.5f, -f.V.y * 0.3f, f.V.z * 0.5f); }
                fallen[i] = f;
                float s = scale * (1 - Mathf.SmoothStep(0, 1, (f.Age - 0.5f) / 0.45f)); if (s < 0.02f) continue;
                fx.Blob(f.P, 0.24f * s);
                // Turn about the waist rather than the feet.
                var turn = Quaternion.AngleAxis(-f.Angle, f.Axis) * f.Turn; Vector3 waist = Vector3.up * (0.32f * s);
                Add(f.Kind, UnitModel.Fall, f.Team, Matrix4x4.TRS(f.P + waist - turn * waist, turn, new Vector3(s, s, s)));
            }
        }

        void Remove(int i) { fallen[i] = fallen[fallen.Count - 1]; fallen.RemoveAt(fallen.Count - 1); }

        public void Draw(float dt)
        {
            Tumble(dt);
            foreach (int i in used)
            {
                int pose = i / Art.Teams.Length;
                Graphics.RenderMeshInstanced(looks[i % Art.Teams.Length], models[pose / UnitModel.Count].Poses[pose % UnitModel.Count], 0, buckets[i]);
                buckets[i].Clear();
            }
            used.Clear();
        }
    }
}
