using TowerWar.Sim;
using UnityEngine;
using UnityEngine.Rendering;

namespace TowerWar.Game
{
    /// <summary>A mesh of textured quads that is refilled every frame and drawn in one call, without garbage.</summary>
    public class QuadLayer
    {
        struct Vertex { public Vector3 P; public Color32 C; public Vector3 Uv; }

        const MeshUpdateFlags Quiet = MeshUpdateFlags.DontRecalculateBounds | MeshUpdateFlags.DontValidateIndices | MeshUpdateFlags.DontNotifyMeshUsers | MeshUpdateFlags.DontResetBoneBounds;
        readonly Mesh mesh; readonly Vertex[] v; readonly Material mat; readonly int capacity; RenderParams look; int n;
        public int Count => n;

        public QuadLayer(int quads, int queue, float lift)
        {
            capacity = quads; v = new Vertex[quads * 4]; mesh = new Mesh { name = "Fx quads" }; mesh.MarkDynamic();
            mesh.SetVertexBufferParams(v.Length, new VertexAttributeDescriptor(VertexAttribute.Position), new VertexAttributeDescriptor(VertexAttribute.Color, VertexAttributeFormat.UNorm8, 4), new VertexAttributeDescriptor(VertexAttribute.TexCoord0));
            var index = new ushort[quads * 6];
            for (int i = 0, q = 0; q < quads; q++) { int k = q * 4; index[i++] = (ushort)k; index[i++] = (ushort)(k + 1); index[i++] = (ushort)(k + 2); index[i++] = (ushort)k; index[i++] = (ushort)(k + 2); index[i++] = (ushort)(k + 3); }
            mesh.SetIndexBufferParams(index.Length, IndexFormat.UInt16); mesh.SetIndexBufferData(index, 0, 0, index.Length, Quiet);
            mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 80);
            mat = new Material(Resources.Load<Material>("Fx").shader) { renderQueue = queue }; mat.SetTexture("_Atlas", FxAtlas.Texture); mat.SetFloat("_Lift", lift);
            look = new RenderParams(mat) { shadowCastingMode = ShadowCastingMode.Off, receiveShadows = false, worldBounds = mesh.bounds };
        }

        /// <param name="x">Half the width, as a direction in the world.</param>
        /// <param name="y">Half the height.</param>
        /// <param name="glow">0 covers what is behind, 1 only adds light.</param>
        public void Add(Vector3 at, Vector3 x, Vector3 y, Cell cell, Color32 c, float glow)
        {
            if (n >= capacity || c.a == 0) return;
            const float cellSize = 0.25f, pad = 3f / 512; int i = n++ * 4, k = (int)cell;
            float u0 = (k & 3) * cellSize + pad, v0 = (k >> 2) * cellSize + pad, u1 = u0 + cellSize - 2 * pad, v1 = v0 + cellSize - 2 * pad;
            Put(ref v[i], at.x - x.x - y.x, at.y - x.y - y.y, at.z - x.z - y.z, c, u0, v0, glow);
            Put(ref v[i + 1], at.x - x.x + y.x, at.y - x.y + y.y, at.z - x.z + y.z, c, u0, v1, glow);
            Put(ref v[i + 2], at.x + x.x + y.x, at.y + x.y + y.y, at.z + x.z + y.z, c, u1, v1, glow);
            Put(ref v[i + 3], at.x + x.x - y.x, at.y + x.y - y.y, at.z + x.z - y.z, c, u1, v0, glow);
        }

        static void Put(ref Vertex o, float x, float y, float z, Color32 c, float u, float w, float glow)
        { o.P.x = x; o.P.y = y; o.P.z = z; o.C = c; o.Uv.x = u; o.Uv.y = w; o.Uv.z = glow; }

        public void Draw()
        {
            if (n == 0) return;
            mesh.SetVertexBufferData(v, 0, 0, n * 4, 0, Quiet);
            mesh.SetSubMesh(0, new SubMeshDescriptor(0, n * 6), Quiet);
            Graphics.RenderMesh(look, mesh, 0, Matrix4x4.identity); n = 0;
        }

        public void Dispose() { Object.Destroy(mesh); Object.Destroy(mat); }
    }

    /// <summary>
    /// All effects. Particles live in one fixed pool and are drawn in two calls: decals lying on the ground, under the
    /// soldiers, and billboards in the air, always behind the troop badges.
    /// </summary>
    public class Fx
    {
        enum Face : byte { Camera, Velocity, Ground, Upright, Flutter }

        struct Bit
        {
            public Vector3 P, V; public float Life, Max, Size, End, Aspect, Rot, Spin, Drag, Fall, Glow, FadeIn; public Color32 C; public Cell Cell; public Face Face;
        }
        struct Shot { public Vector3 From, To; public float Age, Time, Puff; public Color C; }

        const int MaxBits = 1100, MaxShots = 16, Drifters = 40;
        static readonly Color32 White = new Color32(255, 255, 255, 255), Spark = new Color32(255, 226, 140, 255), Gold = new Color32(255, 206, 70, 255), Smoke = new Color32(236, 232, 228, 255), Soot = new Color32(92, 86, 98, 255);

        readonly Bit[] bits = new Bit[MaxBits]; int count; Bit spare;
        readonly Shot[] shots = new Shot[MaxShots]; int flying;
        readonly QuadLayer ground = new QuadLayer(900, 2460, 0.02f), air = new QuadLayer(1300, 3000, 0.4f);
        readonly Vector4[] drift = new Vector4[Drifters]; readonly Theme theme; readonly Vector3 right, up; float clock;
        public float Shake;
        public int Alive => count;

        public Fx(Theme theme, Quaternion camera)
        {
            this.theme = theme; right = camera * Vector3.right; up = camera * Vector3.up;
            var rng = new System.Random(11); float R() => (float)rng.NextDouble();
            for (int i = 0; i < Drifters; i++) drift[i] = new Vector4(R(), R(), R(), R());
        }

        public void Dispose() { ground.Dispose(); air.Dispose(); }

        // ---- Pool ----

        ref Bit New(Cell cell, Vector3 at, float life, float size, Color32 c)
        {
            if (count >= MaxBits) return ref spare;
            ref var b = ref bits[count++]; b = default;
            b.Cell = cell; b.P = at; b.Life = b.Max = life; b.Size = b.End = size; b.C = c; b.Aspect = 1; return ref b;
        }

        static float R(float a, float b) => Random.Range(a, b);
        static Color32 Fade(Color c, float a) { c.a = a; return c; }
        static Color Mix(Color a, Color b, float t) => Color.Lerp(a, b, t);
        static Vector3 Flat(float angle, float y = 0) => new Vector3(Mathf.Cos(angle), y, Mathf.Sin(angle));

        void Puff(Vector3 at, Vector3 v, float life, float from, float to, Color32 c, float delay = 0)
        {
            ref var b = ref New(Cell.Puff, at, life, from, c); b.V = v; b.End = to; b.Drag = 3.2f; b.Rot = R(0, 6.28f); b.Spin = R(-1.2f, 1.2f); b.Life += delay;
        }

        void Streak(Vector3 at, Vector3 v, float life, float width, float length, Color32 c, float gravity = 9)
        {
            ref var b = ref New(Cell.Streak, at, life, width, c); b.V = v; b.End = width * 0.3f; b.Aspect = length / width; b.Fall = gravity; b.Drag = 1.6f; b.Face = Face.Velocity; b.Glow = 0.55f;
        }

        void Flash(Cell cell, Vector3 at, float life, float from, float to, Color32 c, float glow = 1, float delay = 0)
        {
            ref var b = ref New(cell, at, life, from, c); b.End = to; b.Glow = glow; b.Rot = R(-0.5f, 0.5f); b.Life += delay;
        }

        void Floor(Cell cell, Vector3 at, float life, float from, float to, Color32 c, float glow, float delay = 0)
        {
            ref var b = ref New(cell, new Vector3(at.x, 0.06f, at.z), life, from, c); b.End = to; b.Glow = glow; b.Face = Face.Ground; b.Life += delay;
        }

        void Twinkle(Vector3 at, Vector3 v, float life, float size, Color32 c, float delay = 0, float gravity = 0)
        {
            ref var b = ref New(Cell.Star, at, life, size, c); b.V = v; b.End = size * 0.2f; b.Glow = 0.7f; b.Spin = R(-3, 3); b.Fall = gravity; b.Drag = 1.2f; b.FadeIn = 0.15f; b.Life += delay;
        }

        // ---- Shadows and glows laid down again every frame ----

        /// <summary>Contact shade under a soldier, which also separates it from the bright road.</summary>
        public void Blob(Vector3 at, float size) => ground.Add(new Vector3(at.x + 0.02f, 0.05f, at.z - 0.01f), new Vector3(size, 0, 0), new Vector3(0, 0, size * 0.72f), Cell.Disc, theme.Shadow, 0);

        /// <summary>Darkens the board under and around a tower and tints it with the owner's colour.</summary>
        public void Pedestal(Vector3 at, float size, Color team, bool owned)
        {
            if (owned) Lay(at, 1.36f * size, Cell.Glow, Fade(team, 0.55f), 0.1f);
            var c = theme.Shadow; c.a = 150; Lay(at, 1.14f * size, Cell.Disc, c, 0);
        }

        void Lay(Vector3 at, float radius, Cell cell, Color32 c, float glow, float turn = 0)
        {
            float x = Mathf.Cos(turn) * radius, z = Mathf.Sin(turn) * radius;
            ground.Add(new Vector3(at.x, 0.045f, at.z), new Vector3(x, 0, z), new Vector3(-z, 0, x), cell, c, glow);
        }

        /// <summary>Rush: a thin ring round the base of a tower.</summary>
        public void BaseRing(Vector3 at, float size, Color team, float strength) =>
            Lay(at, (0.84f + 0.015f * Mathf.Sin(clock * 7)) * size, Cell.Ring, Fade(Mix(team, Color.white, 0.65f), 0.4f * strength), 0.4f);

        /// <summary>Rush: a short streak at the heels of a running soldier.</summary>
        public void SoldierTrail(Vector3 at, Vector3 dir, Color team, float strength)
        {
            var side = new Vector3(dir.z, 0, -dir.x); var p = new Vector3(at.x, 0.055f, at.z);
            ground.Add(p - dir * 0.34f, side * 0.20f, dir * 0.42f, Cell.Streak, Fade(Mix(team, Color.white, 0.55f), strength), 0.35f);
            ground.Add(p - dir * 0.26f, side * 0.09f, dir * 0.34f, Cell.Streak, Fade(Color.white, strength), 0.5f);
        }

        // ---- Moments ----

        public void Dust(Vector3 at, Vector3 dir, float size)
        {
            Puff(at - dir * 0.12f + new Vector3(R(-0.05f, 0.05f), 0.05f, 0), -dir * R(0.1f, 0.5f) + Vector3.up * R(0.2f, 0.5f), R(0.28f, 0.42f), size * 0.5f, size, theme.Dust);
        }

        public void Frost(Vector3 at)
        {
            ref var b = ref New(Random.value < 0.6f ? Cell.Flake : Cell.Glow, at + new Vector3(R(-0.2f, 0.2f), R(0.1f, 0.6f), R(-0.1f, 0.1f)), R(0.4f, 0.7f), R(0.08f, 0.12f), new Color32(225, 248, 255, 235));
            b.V = Vector3.up * 0.35f; b.Spin = R(-2, 2); b.Glow = 0.35f; b.FadeIn = 0.2f; b.End = 0.03f;
        }

        /// <summary>Motes rise and cold wisps circle inside a mage tower's field.</summary>
        public void Field(Vector3 at, Color team, float radius, float dt)
        {
            if (Random.value < dt * 7)
            {
                var p = at + Flat(R(0, 6.28f)) * radius * Mathf.Sqrt(R(0.12f, 0.95f)); bool flake = Random.value < 0.4f;
                ref var b = ref New(flake ? Cell.Flake : Cell.Glow, p + Vector3.up * 0.1f, R(1f, 1.6f), flake ? 0.10f : 0.09f, flake ? new Color32(235, 250, 255, 220) : Fade(Mix(team, Color.white, 0.55f), 0.95f));
                b.V = new Vector3(R(-0.1f, 0.1f), R(0.4f, 0.8f), 0); b.Spin = R(-1, 1); b.Glow = 0.4f; b.FadeIn = 0.25f; b.End = 0.03f;
            }
            if (Random.value < dt * 2.2f)
            {
                float a = R(0, 6.28f); var p = at + Flat(a) * radius * R(0.45f, 0.85f);
                ref var b = ref New(Cell.Slash, new Vector3(p.x, 0.07f, p.z), 1.6f, 0.45f, new Color32(228, 246, 255, 110));
                b.Face = Face.Ground; b.Rot = a; b.End = 0.7f; b.V = Flat(a + 1.57f) * 0.45f; b.FadeIn = 0.4f; b.Spin = 0.5f;
            }
        }

        public void Clash(Vector3 at, Vector3 dir, Color a, Color b)
        {
            at.y = 0.42f; float yaw = Mathf.Atan2(dir.z, dir.x);
            Flash(Cell.Star, at, 0.16f, 0.26f, 0.52f, White); Flash(Cell.Glow, at, 0.14f, 0.5f, 0.3f, Spark, 0.8f);
            for (int i = 0; i < 2; i++)
            {
                ref var s = ref New(Cell.Slash, at, 0.15f, 0.26f, Fade(Mix(i == 0 ? a : b, Color.white, 0.55f), 0.95f));
                s.End = 0.42f; s.Rot = yaw + (i == 0 ? 0.5f : 3.64f); s.Spin = 9; s.Glow = 0.3f;
            }
            for (int i = 0; i < 5; i++) Streak(at, Flat(R(0, 6.28f), R(0.3f, 1.3f)) * R(1.8f, 3.6f), R(0.18f, 0.32f), 0.035f, 0.17f, Spark);
        }

        /// <summary>Small tinted cloud where a fallen soldier vanishes.</summary>
        public void Poof(Vector3 at, Color team)
        {
            Color32 c = Fade(Mix(team, Color.white, 0.42f), 0.85f);
            for (int i = 0; i < 3; i++) Puff(at + new Vector3(R(-0.1f, 0.1f), 0.12f, R(-0.08f, 0.08f)), Flat(R(0, 6.28f), 0.9f) * R(0.3f, 0.7f), R(0.32f, 0.5f), 0.09f, R(0.17f, 0.24f), c);
        }

        /// <summary>A soldier reaches a gate: friends slip in with a shimmer, attackers hit it with chips and dust.</summary>
        public void Gate(Vector3 at, Vector3 dir, Color team, bool attack)
        {
            at.y = 0.32f;
            if (!attack)
            {
                Flash(Cell.Glow, at, 0.22f, 0.22f, 0.44f, Fade(Mix(team, Color.white, 0.4f), 0.8f), 0.6f);
                for (int i = 0; i < 2; i++) Twinkle(at + new Vector3(R(-0.2f, 0.2f), R(0, 0.3f), 0), Vector3.up * R(0.7f, 1.3f), 0.4f, 0.10f, Fade(Mix(team, Color.white, 0.7f), 1));
                return;
            }
            Flash(Cell.Star, at, 0.13f, 0.16f, 0.34f, White); Floor(Cell.Ring, at, 0.2f, 0.12f, 0.36f, Fade(Mix(team, Color.white, 0.4f), 0.8f), 0.3f);
            for (int i = 0; i < 3; i++) Streak(at, Flat(Mathf.Atan2(-dir.z, -dir.x) + R(-1.1f, 1.1f), R(0.4f, 1.2f)) * R(1.6f, 3f), R(0.2f, 0.32f), 0.035f, 0.15f, Spark);
            Puff(at, -dir * 0.5f + Vector3.up * 0.5f, 0.36f, 0.09f, 0.22f, theme.Dust); Stone(at, -dir * R(0.8f, 1.6f) + Vector3.up * R(1.4f, 2.4f), 0.06f, 0.45f);
        }

        void Stone(Vector3 at, Vector3 v, float size, float life)
        {
            ref var b = ref New(Cell.Stone, at, life, size, theme.Rubble); b.V = v; b.Fall = 11; b.Spin = R(-9, 9); b.Rot = R(0, 6); b.End = size * 0.6f;
        }

        public void Shockwave(Vector3 at, Color c, float size) => Floor(Cell.Ring, at, 0.45f, 0.4f, size * 0.5f, Fade(Mix(c, Color.white, 0.25f), 0.95f), 0.25f);

        /// <summary>Muzzle flash and smoke, then a ball that lands after <paramref name="time"/> seconds.</summary>
        public void Cannon(Vector3 muzzle, Vector3 target, float time, Color team)
        {
            Vector3 d = target - muzzle; d.y = 0; d.Normalize();
            Flash(Cell.Star, muzzle + d * 0.1f, 0.13f, 0.5f, 0.85f, new Color32(255, 236, 170, 255), 0.8f); Flash(Cell.Glow, muzzle, 0.16f, 0.6f, 0.4f, new Color32(255, 170, 60, 255));
            for (int i = 0; i < 6; i++) Puff(muzzle + d * 0.06f * i, d * R(0.6f, 2.6f) + new Vector3(R(-0.4f, 0.4f), R(0.1f, 0.7f), R(-0.3f, 0.3f)), R(0.4f, 0.7f), 0.10f, R(0.20f, 0.32f), Fade(Smoke, 0.85f));
            if (flying < MaxShots) shots[flying++] = new Shot { From = muzzle, To = target + Vector3.up * 0.15f, Time = time, C = team };
        }

        void Blast(Vector3 at, Color team)
        {
            Flash(Cell.Glow, at, 0.2f, 0.8f, 0.5f, new Color32(255, 176, 70, 255)); Flash(Cell.Star, at, 0.18f, 0.45f, 0.8f, new Color32(255, 240, 190, 255), 0.8f);
            Floor(Cell.Ring, at, 0.3f, 0.2f, 0.75f, Fade(Mix(team, Color.white, 0.4f), 0.95f), 0.3f); Floor(Cell.Disc, at, 0.9f, 0.34f, 0.40f, Fade(Soot, 0.5f), 0);
            for (int i = 0; i < 5; i++) Puff(at, Flat(i * 1.257f + R(0, 0.8f), 0.7f) * R(0.7f, 1.5f), R(0.35f, 0.55f), 0.12f, R(0.2f, 0.3f), i < 2 ? Fade(Soot, 0.7f) : theme.Dust);
            for (int i = 0; i < 4; i++) Stone(at, Flat(R(0, 6.28f), R(1.2f, 2.4f)) * R(1.2f, 2f), R(0.05f, 0.08f), R(0.4f, 0.6f));
            for (int i = 0; i < 4; i++) Streak(at, Flat(R(0, 6.28f), R(0.5f, 1.4f)) * R(2, 4), 0.25f, 0.04f, 0.2f, Spark);
            Shake = Mathf.Max(Shake, 0.2f);
        }

        /// <summary>A small dome of light over the base and dust at its foot; the roof stays clear, for it has just changed colour.</summary>
        public void Capture(Vector3 at, float size, float top, Color team, bool mine)
        {
            // 1.3 times as wide as the base, which has a radius of 0.72.
            float dome = 0.72f * 1.3f * size; Color light = Mix(team, Color.white, 0.5f);
            Flash(Cell.Glow, at + Vector3.up * top * 0.35f, 0.45f, dome * 0.8f, dome, Fade(light, 0.35f), 0.7f);
            Floor(Cell.Ring, at, 0.42f, 0.6f * size, 1.25f * size, Fade(Mix(team, Color.white, 0.25f), 0.95f), 0.2f);
            for (int i = 0; i < 9; i++)
            {
                // Dust rolls outwards along the ground and never climbs the walls in front of the tower.
                float a = i * 0.698f + R(0, 0.5f); Puff(at + Flat(a) * 0.80f * size + Vector3.up * 0.06f, Flat(a, 0.06f) * R(1.2f, 2f), R(0.3f, 0.45f), 0.10f, R(0.16f, 0.22f), theme.Dust);
            }
            for (int i = 0; i < 5; i++) { float a = R(0, 6.28f); Stone(at + Flat(a) * 0.7f * size + Vector3.up * 0.3f * top, Flat(a, R(0.6f, 1.4f)) * R(1f, 1.8f), R(0.06f, 0.10f), R(0.5f, 0.7f)); }
            if (mine) Confetti(at + Vector3.up * top, team, 14);
        }

        /// <summary>The boss's castle drops onto its seal.</summary>
        public void Slam(Vector3 at, float size, Color team)
        {
            Floor(Cell.Ring, at, 0.6f, 0.9f * size, 3.2f * size, Fade(Mix(team, Color.white, 0.3f), 1), 0.2f); Floor(Cell.Ring, at, 0.5f, 0.6f * size, 2.2f * size, White, 0.4f, 0.1f);
            for (int i = 0; i < 22; i++) { float a = i * 0.2856f + R(0, 0.2f); Puff(at + Flat(a) * 0.85f * size + Vector3.up * 0.08f, Flat(a, 0.12f) * R(2.2f, 4.2f), R(0.5f, 0.9f), 0.18f, R(0.30f, 0.46f), theme.Dust); }
            for (int i = 0; i < 12; i++) Stone(at + Flat(R(0, 6.28f)) * 0.8f * size, Flat(R(0, 6.28f), R(1f, 2.2f)) * R(1.4f, 2.8f), R(0.08f, 0.15f), R(0.7f, 1.1f));
            for (int i = 0; i < 12; i++) Streak(at + Vector3.up * 0.2f, Flat(i * 0.524f, 0.35f) * R(4, 6), 0.32f, 0.06f, 0.45f, Fade(Mix(team, Color.white, 0.55f), 1), 3);
            Shake = Mathf.Max(Shake, 0.85f);
        }

        /// <summary>The crown settles above his roof.</summary>
        public void Crowned(Vector3 at)
        {
            Flash(Cell.Star, at, 0.3f, 0.5f, 1.1f, Gold, 0.8f);
            for (int i = 0; i < 12; i++) { float a = i * 0.524f; Twinkle(at + Flat(a) * 0.4f, Flat(a, 0.5f) * R(0.8f, 1.6f), R(0.4f, 0.7f), 0.16f, i % 3 == 0 ? White : Gold); }
        }

        void Confetti(Vector3 at, Color team, int n)
        {
            for (int i = 0; i < n; i++)
            {
                Color c = i % 3 == 0 ? Color.white : i % 3 == 1 ? team : Mix(team, (Color)Gold, 0.65f);
                ref var b = ref New(i % 4 == 0 ? Cell.Star : Cell.Ribbon, at, R(0.8f, 1.35f), R(0.08f, 0.13f), c);
                b.V = Flat(R(0, 6.28f), R(1.1f, 2.4f)) * R(1.4f, 2.7f); b.Fall = 4.6f; b.Drag = 1.9f; b.Spin = R(-6, 6); b.Rot = R(0, 6); b.Face = Face.Flutter; b.Aspect = 1.5f;
            }
        }

        /// <summary>Dust round the foot of a tower while it changes shape. The roof stays in sight.</summary>
        public void Build(Vector3 at, bool grow)
        {
            int n = grow ? 11 : 7;
            for (int i = 0; i < n; i++) { float a = i * 6.283f / n + R(0, 0.3f); Puff(at + Flat(a) * 0.80f + Vector3.up * R(0.05f, 0.15f), Flat(a, 0.25f) * R(0.6f, 1.2f), R(0.35f, 0.55f), 0.13f, R(0.20f, 0.28f), theme.Dust, i % 4 * 0.05f); }
            for (int i = 0; i < (grow ? 5 : 8); i++) Stone(at + Vector3.up * 0.6f, Flat(R(0, 6.28f), R(0.9f, 2f)) * R(0.9f, 1.7f), R(0.06f, 0.10f), 0.7f);
        }

        /// <summary>The new stage stands: a flash, a gold ring and rising sparkles.</summary>
        public void Raise(Vector3 at, float top, Color team, bool crown)
        {
            Vector3 mid = at + Vector3.up * top * 0.55f;
            Flash(Cell.Glow, mid, 0.28f, 1.5f, 0.9f, new Color32(255, 244, 205, 255), 0.7f); Floor(Cell.Rays, at, 0.7f, 0.9f, 2.1f, Fade((Color)Gold, 0.9f), 0.5f);
            Floor(Cell.Ring, at, 0.5f, 0.5f, 1.7f, Gold, 0.2f);
            ref var p = ref New(Cell.Beam, at, 0.5f, 0.7f, new Color32(255, 226, 140, 200)); p.Face = Face.Upright; p.Aspect = 3; p.Glow = 0.4f; p.End = 0.3f;
            for (int i = 0; i < (crown ? 24 : 15); i++)
                Twinkle(at + Flat(R(0, 6.28f)) * R(0.5f, 0.85f) + Vector3.up * R(0.1f, top), Vector3.up * R(0.8f, 2.1f), R(0.5f, 0.9f), R(0.12f, 0.22f), i % 4 == 0 ? White : Gold, R(0, 0.35f));
            if (crown) Confetti(mid, team, 18);
        }

        /// <summary>Slow glints on a tower that is full.</summary>
        public void Glint(Vector3 at, float top, float dt)
        {
            if (Random.value < dt * 1.6f) Twinkle(at + new Vector3(R(-0.55f, 0.55f), R(0.4f, top), -0.45f), Vector3.zero, 0.55f, 0.17f, new Color32(255, 240, 170, 255));
        }

        /// <param name="size">Scale of the tower.</param>
        public void RushStart(Vector3 at, float size, Color team)
        {
            Color light = Mix(team, Color.white, 0.5f); Floor(Cell.Ring, at, 0.4f, 0.7f * size, 1.5f * size, Fade(light, 0.9f), 0.4f);
            for (int i = 0; i < 8; i++) Streak(at + Flat(i * 0.785f) * 0.7f * size + Vector3.up * 0.3f, Flat(i * 0.785f, 0.3f) * R(3, 4.5f), 0.28f, 0.05f, 0.4f, Fade(light, 1), 0);
        }

        /// <summary>A victorious tower sends up a beam.</summary>
        public void Triumph(Vector3 at, Color team)
        {
            Color light = Mix(team, Color.white, 0.5f); Shockwave(at, team, 4.4f); Floor(Cell.Glow, at, 0.4f, 1.4f, 2, Fade(light, 0.95f), 0.6f);
            ref var p = ref New(Cell.Beam, at, 0.55f, 0.8f, Fade(light, 0.9f)); p.Face = Face.Upright; p.Aspect = 3.2f; p.Glow = 0.4f; p.End = 0.25f;
        }

        /// <summary>Speed lines that race up the board when a rush begins.</summary>
        public void SpeedLines(Color team)
        {
            for (int i = 0; i < 30; i++)
            {
                // Kept to the sides, so the middle stays readable.
                float x = R(2.2f, 5.2f) * (i % 2 == 0 ? 1 : -1);
                ref var b = ref New(Cell.Streak, new Vector3(x, 0.5f, R(-9, 1)), 0.45f, R(0.07f, 0.13f), Fade(Mix(team, Color.white, 0.7f), 1));
                b.V = new Vector3(0, 0, R(13, 20)); b.Face = Face.Velocity; b.Aspect = 20; b.Glow = 0.5f; b.FadeIn = 0.2f; b.Life += i * 0.02f;
            }
        }

        public void Cut(Vector3 at, Vector3 dir, Color team)
        {
            at.y = 0.3f; float yaw = Mathf.Atan2(dir.z, dir.x);
            ref var s = ref New(Cell.Streak, at, 0.2f, 0.13f, White); s.Rot = yaw - 1.5708f; s.Aspect = 8; s.End = 0.03f; s.Glow = 0.6f;
            Flash(Cell.Star, at, 0.2f, 0.4f, 0.75f, White, 0.8f); Floor(Cell.Ring, at, 0.25f, 0.1f, 0.6f, Fade(Mix(team, Color.white, 0.4f), 0.9f), 0.3f);
            for (int i = 0; i < 10; i++) Streak(at, (dir * (i % 2 == 0 ? 1 : -1) + Flat(R(0, 6.28f), 0.8f) * 0.5f) * R(1.5f, 4), R(0.2f, 0.4f), 0.045f, 0.2f, Fade(Mix(team, Color.white, 0.6f), 1));
        }

        /// <summary>The road crumbles into sparks after a cut.</summary>
        public void Crumble(Vector3[] line, float length, Color team)
        {
            int n = Mathf.Min(14, (int)(length * 3));
            for (int i = 0; i < n; i++) Twinkle(line[(int)((i + 0.5f) / n * line.Length)] + new Vector3(R(-0.1f, 0.1f), 0.08f, R(-0.1f, 0.1f)), Vector3.up * R(0.3f, 0.9f), R(0.25f, 0.45f), 0.09f, Fade(Mix(team, Color.white, 0.4f), 1));
        }

        public void Firework(Vector3 at, Color c)
        {
            Flash(Cell.Glow, at, 0.4f, 2.1f, 0.9f, Fade(Mix(c, Color.white, 0.4f), 1), 0.7f); Flash(Cell.Star, at, 0.25f, 0.6f, 1.2f, White);
            for (int i = 0; i < 26; i++)
            {
                float a = i * 0.2417f + R(0, 0.1f), speed = i % 2 == 0 ? 6.4f : 3.8f; Color32 k = i % 2 == 0 ? Fade(Mix(c, Color.white, 0.15f), 1) : Fade(Mix(c, Color.white, 0.7f), 1);
                Streak(at, (right * Mathf.Cos(a) + up * Mathf.Sin(a)) * speed * R(0.85f, 1.1f), R(0.65f, 0.95f), 0.13f, 0.5f, k, 2.2f);
                if (i % 3 == 0) Twinkle(at + (right * Mathf.Cos(a) + up * Mathf.Sin(a)) * R(0.9f, 2.1f), Vector3.down * 0.5f, 0.55f, 0.28f, k, R(0.3f, 0.6f));
            }
        }

        public void Rocket(Vector3 at, float time)
        {
            for (int i = 0; i < 6; i++) { ref var b = ref New(Cell.Streak, at - up * (3.4f - i * 0.1f), time, 0.06f, Gold); b.V = up * (3.4f / time); b.Face = Face.Velocity; b.Aspect = 5; b.Glow = 0.7f; b.Life += i * 0.015f; b.End = 0.03f; }
        }

        /// <summary>A lost tower smoulders.</summary>
        public void Smoulder(Vector3 at, float top)
        {
            Puff(at + new Vector3(R(-0.35f, 0.35f), top * R(0.5f, 1), 0), new Vector3(0.4f, 1.6f, 0), R(0.9f, 1.4f), 0.16f, 0.42f, Fade(Soot, 0.55f));
            Twinkle(at + new Vector3(R(-0.4f, 0.4f), top * R(0.2f, 0.9f), -0.3f), Vector3.up * 0.8f, 0.7f, 0.09f, new Color32(255, 140, 60, 255));
        }

        // ---- Drawing ----

        public void Tick(float dt, float ambient)
        {
            Shake = Mathf.Max(0, Shake - dt * 1.6f); clock += dt;
            for (int i = flying - 1; i >= 0; i--) Fly(ref shots[i], i, dt);
            Drift(ambient);
            for (int i = count - 1; i >= 0; i--)
            {
                ref var b = ref bits[i]; b.Life -= dt;
                if (b.Life <= 0) { b = bits[--count]; continue; }
                if (b.Life > b.Max) continue;
                float drag = Mathf.Max(0, 1 - b.Drag * dt); b.V.x *= drag; b.V.y = b.V.y * drag - b.Fall * dt; b.V.z *= drag;
                b.P.x += b.V.x * dt; b.P.y += b.V.y * dt; b.P.z += b.V.z * dt; b.Rot += b.Spin * dt;
                if (b.Fall > 0 && b.P.y < 0.05f) { b.P.y = 0.05f; b.V = new Vector3(b.V.x * 0.55f, -b.V.y * 0.35f, b.V.z * 0.55f); b.Spin *= 0.5f; }
            }
            // Light always goes over smoke.
            for (int i = 0; i < count; i++) if (bits[i].Glow < 0.3f) Show(ref bits[i]);
            for (int i = 0; i < count; i++) if (bits[i].Glow >= 0.3f) Show(ref bits[i]);
            ground.Draw(); air.Draw();
        }

        void Show(ref Bit b)
        {
            if (b.Life > b.Max) return;
            float t = 1 - b.Life / b.Max, ease = 1 - (1 - t) * (1 - t), s = b.Size + (b.End - b.Size) * ease, a = Mathf.Min(1, (1 - t) * 2.2f);
            if (b.FadeIn > 0 && t < b.FadeIn) a *= t / b.FadeIn;
            var c = b.C; c.a = (byte)(c.a * a);
            float cos, sin;
            switch (b.Face)
            {
                case Face.Ground: cos = Mathf.Cos(b.Rot) * s; sin = Mathf.Sin(b.Rot) * s; ground.Add(b.P, new Vector3(cos, 0, sin), new Vector3(-sin, 0, cos), b.Cell, c, b.Glow); break;
                case Face.Upright: air.Add(b.P + Vector3.up * (s * b.Aspect), right * s, Vector3.up * (s * b.Aspect), b.Cell, c, b.Glow); break;
                case Face.Velocity:
                {
                    // Stretched along its motion as the camera sees it.
                    float x = Vector3.Dot(b.V, right), y = Vector3.Dot(b.V, up), m = Mathf.Sqrt(x * x + y * y); if (m < 0.001f) { x = 0; y = 1; } else { x /= m; y /= m; }
                    float half = b.Size * b.Aspect * (1 - 0.5f * t); air.Add(b.P, (right * y - up * x) * s, (right * x + up * y) * half, b.Cell, c, b.Glow); break;
                }
                default:
                {
                    cos = Mathf.Cos(b.Rot); sin = Mathf.Sin(b.Rot); float w = b.Face == Face.Flutter ? s * (0.25f + 0.75f * Mathf.Abs(Mathf.Cos(b.Life * 11 + b.Rot))) : s;
                    air.Add(b.P, (right * cos + up * sin) * w, (up * cos - right * sin) * (s * b.Aspect), b.Cell, c, b.Glow); break;
                }
            }
        }

        void Fly(ref Shot s, int i, float dt)
        {
            float before = s.Age; s.Age += dt / s.Time;
            if (s.Age >= 1) { Vector3 to = s.To; Color c = s.C; s = shots[--flying]; Blast(to, c); return; }
            Vector3 At(in Shot k, float t) => Vector3.Lerp(k.From, k.To, t) + Vector3.up * (0.55f * 4 * t * (1 - t));
            Vector3 p = At(s, s.Age);
            for (s.Puff += (s.Age - before) * 14; s.Puff > 0; s.Puff--)
                Puff(At(s, Mathf.Max(0, s.Age - s.Puff / 14)), Vector3.up * 0.2f, 0.34f, 0.12f, 0.05f, Fade(Smoke, 0.75f));
            Blob(p, 0.17f);
            air.Add(p, right * 0.26f, up * 0.26f, Cell.Glow, new Color32(255, 170, 70, 200), 0.8f); air.Add(p, right * 0.135f, up * 0.135f, Cell.Ball, new Color32(120, 118, 140, 255), 0);
        }

        static float Wrap(float x, float size) => x - Mathf.Floor(x / size) * size;

        /// <summary>Ambient life. Every drifter's place follows from the time alone, so nothing has to be simulated.</summary>
        void Drift(float t)
        {
            for (int i = 0; i < Drifters; i++)
            {
                var d = drift[i]; float sway = Mathf.Sin(t * (0.6f + d.w) + d.x * 40), x, y, z, turn = t * (d.z - 0.5f) * 2.4f + d.w * 6, flip = 0.35f + 0.65f * Mathf.Abs(Mathf.Sin(t * (1.1f + d.y) + d.z * 9));
                switch (theme.Life)
                {
                    case Ambient.Meadow:
                        if (i < 4) { Butterfly(d, t, i % 2 == 0 ? new Color32(255, 246, 214, 255) : new Color32(255, 178, 92, 255)); break; }
                        if (i < 11)
                        {
                            float k = Wrap(d.z + t * 0.055f * (0.7f + d.w * 0.6f), 1); x = Wrap(d.x * 14 + t * 0.55f, 14) - 7 + sway * 0.4f; y = 4 * (1 - k); z = d.y * 20 - 9;
                            Drifter(x, y, z, turn, 0.10f, flip, Cell.Leaf, new Color32(196, 224, 92, 255), 0.9f, k, 0);
                        }
                        else if (i < 26) { float k = Wrap(d.z + t * 0.09f, 1); Drifter(d.x * 13 - 6.5f + sway * 0.5f, 0.3f + k * 1.6f, d.y * 19 - 8.5f, 0, 0.07f, 1, Cell.Glow, new Color32(255, 250, 190, 255), 0.75f, k, 0.5f); }
                        break;
                    case Ambient.Sand:
                        if (i < 9) { x = Wrap(d.x * 20 + t * (1.0f + d.w), 20) - 10; Drifter(x, 0.5f, d.y * 19 - 8.5f, 0.12f, 0.34f, 5.5f, Cell.Glow, new Color32(255, 238, 198, 255), 0.30f, (x + 10) / 20, 0); }
                        else if (i < 32) { x = Wrap(d.x * 16 + t * (1.4f + d.w * 1.4f), 16) - 8; Drifter(x, 0.6f + 0.25f * sway, d.y * 19 - 8.5f, 0.1f, 0.028f, 2.2f, Cell.Glow, new Color32(255, 247, 220, 255), 0.95f, (x + 8) / 16, 0.2f); }
                        break;
                    case Ambient.Snow:
                    {
                        float k = Wrap(d.z + t * (0.10f + 0.06f * d.w), 1); x = d.x * 15 - 7.5f + sway * 0.35f + k * 1.2f;
                        bool flake = i % 4 == 0; Drifter(x, 5 * (1 - k), d.y * 20 - 9.5f, turn, flake ? 0.11f : 0.055f + d.w * 0.03f, 1, flake ? Cell.Flake : Cell.Disc, White, 0.92f, k, 0); break;
                    }
                    case Ambient.Ember:
                        if (i < 30)
                        {
                            float k = Wrap(d.z + t * (0.10f + 0.09f * d.w), 1); x = d.x * 15 - 7.5f + sway * 0.45f; float hot = 0.7f + 0.3f * Mathf.Sin(t * 9 + i * 3);
                            Drifter(x, 0.1f + 3.6f * k, d.y * 20 - 9.5f, 0, 0.17f, 1, Cell.Glow, new Color32(255, 118, 34, 255), hot, k, 0.85f); Drifter(x, 0.1f + 3.6f * k, d.y * 20 - 9.5f, 0, 0.042f, 1, Cell.Disc, new Color32(255, 226, 150, 255), hot, k, 0.4f);
                        }
                        else if (i < 36) { x = Wrap(d.x * 18 + t * 0.35f, 18) - 9; Drifter(x, 1.5f, d.y * 19 - 8.5f, 0, 0.7f, 2.4f, Cell.Glow, new Color32(70, 48, 66, 255), 0.28f, (x + 9) / 18, 0); }
                        break;
                    case Ambient.Petals:
                        if (i < 3) { Butterfly(d, t, new Color32(214, 196, 255, 255)); break; }
                        if (i < 32)
                        {
                            float k = Wrap(d.z + t * (0.07f + 0.05f * d.w), 1); x = Wrap(d.x * 16 + t * (0.45f + 0.3f * d.w), 16) - 8 + sway * 0.4f;
                            Drifter(x, 4.6f * (1 - k), d.y * 20 - 9.5f, turn, 0.075f + 0.035f * d.w, flip, Cell.Petal, i % 3 == 0 ? new Color32(255, 226, 236, 255) : new Color32(255, 158, 194, 255), 1, k, 0);
                        }
                        break;
                }
            }
        }

        /// <param name="k">How far along its life it is; it fades at both ends.</param>
        void Drifter(float x, float y, float z, float turn, float size, float stretch, Cell cell, Color32 c, float alpha, float k, float glow)
        {
            c.a = (byte)(255 * alpha * Mathf.Clamp01(Mathf.Min(k, 1 - k) * 7)); float cos = Mathf.Cos(turn) * size, sin = Mathf.Sin(turn) * size;
            air.Add(new Vector3(x, y, z), (right * cos + up * sin) * stretch, up * cos - right * sin, cell, c, glow);
        }

        void Butterfly(Vector4 d, float t, Color32 c)
        {
            // They keep to the edges of the board.
            float s = t * (0.16f + 0.08f * d.w) + d.x * 6.28f; Vector3 At(float a) => new Vector3(4.3f * Mathf.Cos(a) + 0.5f * Mathf.Sin(a * 5.3f), 0.9f + 0.25f * Mathf.Sin(a * 9), 6.2f * Mathf.Sin(a) + 0.6f * Mathf.Cos(a * 4.1f));
            Vector3 p = At(s), v = At(s + 0.02f) - p; float turn = Mathf.Atan2(v.z, v.x) - 1.57f, flap = 0.25f + 0.75f * Mathf.Abs(Mathf.Sin(t * 9 + d.y * 6));
            Blob(p, 0.08f); Drifter(p.x, p.y, p.z, turn, 0.15f, flap, Cell.Butterfly, c, 1, 0.5f, 0);
        }
    }
}
