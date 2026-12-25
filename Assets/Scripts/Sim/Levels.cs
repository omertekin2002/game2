using System;
using System.Collections.Generic;

namespace TowerWar.Sim
{
    public static partial class Levels
    {
        public const float HalfWidth = 3.4f, HalfHeight = 5.8f;
        /// <summary>Least distance between towers, which leaves room for full-grown ones.</summary>
        public const float Spacing = 2.2f;
        /// <summary>First levels with these towers.</summary>
        public const int StableFrom = 16, MageFrom = 22;

        public static LevelDef Get(int number)
        {
            LevelDef def = number <= 3 ? Tutorial(number) : Generate(number, SaltFor(number));
            def.Number = number;
            if (number >= 4 && number - 4 < Pars.Length) def.ParTime = Pars[number - 4];
            return def;
        }

        static int SaltFor(int number) => number - 4 < Salts.Length ? Salts[number - 4] : 0;

        static LevelDef Tutorial(int n)
        {
            var d = new LevelDef { EnemyRate = 0.45f + 0.05f * n, EnemyThink = 3.2f - 0.3f * n };
            var t = d.Towers;
            if (n == 1)
            {
                d.Hint = "DRAG from your blue tower to attack!";
                t.Add(new TowerDef(0, -4.4f, 1, 12)); t.Add(new TowerDef(0, 0, 0, 5)); t.Add(new TowerDef(0, 4.4f, 2, 6));
                d.EnemyThink = 7f; d.ParTime = 45;
            }
            else if (n == 2)
            {
                d.Hint = "10+ troops = 2 paths. 30+ = 3 paths!";
                t.Add(new TowerDef(0, -4.6f, 1, 14)); t.Add(new TowerDef(-2.4f, -1.2f, 0, 6)); t.Add(new TowerDef(2.4f, -1.2f, 0, 6));
                t.Add(new TowerDef(0, 1.6f, 0, 10)); t.Add(new TowerDef(0, 5f, 2, 10));
                d.ParTime = 40;
            }
            else
            {
                d.Hint = "SWIPE across a path to cut it. Idle towers grow!";
                t.Add(new TowerDef(-2f, -4.6f, 1, 12)); t.Add(new TowerDef(2f, -4f, 0, 6)); t.Add(new TowerDef(-2.4f, 0, 0, 8));
                t.Add(new TowerDef(2.4f, 0.4f, 0, 8)); t.Add(new TowerDef(-2f, 4f, 0, 6)); t.Add(new TowerDef(2f, 4.8f, 2, 14));
                d.ParTime = 50;
            }
            return d;
        }

        public static LevelDef Generate(int number, int salt)
        {
            for (int attempt = 0; ; attempt++)
            {
                var d = TryGenerate(number, new Random(number * 7919 + salt * 104729 + attempt * 31));
                if (d != null) return d;
            }
        }

        static float Range(Random r, float a, float b) => a + (b - a) * (float)r.NextDouble();

        static LevelDef TryGenerate(int n, Random r)
        {
            float k = Math.Min(1f, (n - 4) / 46f);
            bool boss = n % 10 == 0;
            // Every fifth level eases off so the difficulty breathes instead of only climbing.
            bool breather = n % 5 == 1;
            var d = new LevelDef
            {
                Boss = boss,
                Enemies = boss ? 1 : n < 8 ? 1 : n < 20 ? 1 + r.Next(2) : 1 + r.Next(3),
                EnemyRate = 0.62f + 0.42f * k - (breather ? 0.08f : boss ? 0.14f + 0.12f * k : 0f) /* bosses hold a big fortress */,
                EnemyThink = 2.3f - 1.5f * k + (breather ? 0.3f : 0f)
            };
            if (n == StableFrom) d.Hint = "STABLES send cavalry. They ride 1.5x faster!";
            if (n == MageFrom) d.Hint = "MAGE TOWERS slow enemy troops and towers nearby!";
            var t = d.Towers;
            t.Add(new TowerDef(Range(r, -1.8f, 1.8f), -HalfHeight + 0.5f, 1, 12));
            for (int e = 0; e < d.Enemies; e++)
            {
                float x = d.Enemies == 1 ? Range(r, -1.8f, 1.8f) : d.Enemies == 2 ? (e == 0 ? -2.6f : 2.6f) : (e - 1) * 2.9f;
                float y = d.Enemies == 3 && e != 1 ? 2.6f : HalfHeight - 0.5f;
                t.Add(new TowerDef(x, y, 2 + e, boss ? 30 : 10 + (int)(6 * k), boss ? TowerKind.Fortress : TowerKind.Normal));
            }
            int total = Math.Min(12, 5 + d.Enemies + n / 6);
            for (int tries = 0; t.Count < total && tries < 400; tries++)
            {
                var p = new V2(Range(r, -HalfWidth, HalfWidth), Range(r, -HalfHeight, HalfHeight));
                bool ok = true;
                foreach (var o in t) if (V2.Dist(o.Pos, p) < Spacing) { ok = false; break; }
                if (!ok) continue;
                var kind = TowerKind.Normal;
                if (n >= 5 && r.NextDouble() < 0.4)
                    kind = (TowerKind)(1 + r.Next(n >= MageFrom ? 5 : n >= StableFrom ? 4 : n >= 14 ? 3 : n >= 9 ? 2 : 1));
                // The level that introduces a kind always shows one.
                if (t.Count == 1 + d.Enemies) kind = n == StableFrom ? TowerKind.Stable : n == MageFrom ? TowerKind.Mage : kind;
                t.Add(new TowerDef(p.X, p.Y, 0, 4 + r.Next(6 + (int)(12 * k)), kind));
            }
            if (t.Count < Math.Min(total, 9)) return null;

            int rocks = n < 7 ? 0 : r.Next(1 + Math.Min(3, n / 7));
            for (int tries = 0; d.Rocks.Count < rocks && tries < 200; tries++)
            {
                var rock = new Rock { Pos = new V2(Range(r, -2.8f, 2.8f), Range(r, -3.5f, 3.5f)), Radius = Range(r, 0.4f, 0.65f) };
                bool ok = true;
                foreach (var o in t) if (V2.Dist(o.Pos, rock.Pos) < rock.Radius + 0.95f) ok = false;
                foreach (var o in d.Rocks) if (V2.Dist(o.Pos, rock.Pos) < 1.6f) ok = false;
                if (ok) d.Rocks.Add(rock);
            }
            d.ParTime = 30 + total * 4 + (boss ? 20 : 0);
            return Playable(d) ? d : null;
        }

        /// <summary>Every tower must be reachable, and the player needs at least two opening moves.</summary>
        static bool Playable(LevelDef d)
        {
            int n = d.Towers.Count, opening = 0;
            var seen = new bool[n]; var queue = new Queue<int>();
            queue.Enqueue(0); seen[0] = true; int count = 1;
            while (queue.Count > 0)
            {
                int a = queue.Dequeue();
                for (int b = 0; b < n; b++)
                {
                    if (a == b || !World.PathOpen(d, a, b)) continue;
                    if (a == 0 && d.Towers[b].Owner == 0) opening++;
                    if (!seen[b]) { seen[b] = true; count++; queue.Enqueue(b); }
                }
            }
            return count == n && opening >= 2;
        }
    }
}
