using System;
using System.Linq;
using System.Threading.Tasks;
using TowerWar.Sim;

namespace TowerWar.EditorTools
{
    /// <summary>Battles between bots, used to measure levels and buildings. Has no Unity dependency.</summary>
    public static class Trials
    {
        public static readonly ParallelOptions Cores = new ParallelOptions { MaxDegreeOfParallelism = Math.Max(1, Environment.ProcessorCount - 2) };
        const float Dt = 1 / 30f;
        /// <summary>Seconds between the orders of three kinds of player. The slow one never rushes either.</summary>
        public const float Quick = 0.8f, Casual = 2f, Slow = 4f;
        public const int LastLevel = 100;

        /// <summary>Plays a level and returns the finishing time, or -1 when the bot lost or ran out of time.</summary>
        public static float Play(LevelDef def, int seed, float think = Quick, float limit = 300f)
        {
            var w = new World(def, default, seed); var bot = new Commander(w, World.Player, think, seed * 17 + 3);
            while (w.Winner == 0 && w.Time < limit) { bot.Tick(Dt); if (think < Slow) w.TryRush(); w.Step(Dt); w.Events.Clear(); }
            return w.Winner == World.Player ? w.Time : -1f;
        }

        /// <summary>A symmetric map on which one side owns or is about to take the building, and the other a normal tower.</summary>
        static LevelDef Mirrored(TowerKind kind, bool home, int side, int map)
        {
            var r = new Random(map * 7919 + 5); var d = new LevelDef { Enemies = 1, EnemyThink = 0.8f };
            float R(float a, float b) => a + (b - a) * (float)r.NextDouble();
            void Pair(V2 p, float units, bool homes, bool special)
            {
                for (int s = 1; s <= 2; s++)
                    d.Towers.Add(new TowerDef(s == 1 ? p.X : -p.X, s == 1 ? p.Y : -p.Y, homes ? s : World.Neutral, units, special && s == side ? kind : TowerKind.Normal));
            }
            var start = new V2(R(-1.8f, 1.8f), -5.3f); Pair(start, 12, true, home);
            // The second pair lies right in front of the homes, so each side takes its own.
            V2 near; do near = new V2(R(-3, 3), R(-3.4f, -2.2f)); while (V2.Dist(near, start) < Levels.Spacing || V2.Dist(near, start) > 3.4f);
            Pair(near, 5, false, !home);
            for (int tries = 0; d.Towers.Count < 8 && tries < 300; tries++)
            {
                var p = new V2(R(-3.4f, 3.4f), R(-5.8f, 0));
                if (V2.Dist(p, new V2(-p.X, -p.Y)) >= Levels.Spacing && d.Towers.All(t => V2.Dist(t.Pos, p) >= Levels.Spacing)) Pair(p, 5 + r.Next(8), false, false);
            }
            return d;
        }

        /// <summary>
        /// How often a building beats a normal tower in otherwise equal hands: 0.5 means it makes no difference. Half of the
        /// matches start with the building as the home, half with it as the first tower to take. Every map is played from
        /// both sides, and unfinished matches count as half a win.
        /// </summary>
        public static float WinShare(TowerKind kind, int maps, bool? home = null)
        {
            var points = new float[maps];
            Parallel.For(0, maps, Cores, m =>
            {
                for (int side = 1; side <= 2; side++)
                {
                    var w = new World(Mirrored(kind, home ?? m % 2 == 0, side, m), default, m + 1); var bot = new Commander(w, World.Player, 0.8f, m * 17 + 3);
                    while (w.Winner == 0 && w.Time < 480) { bot.Tick(Dt); w.Step(Dt); w.Events.Clear(); }
                    points[m] += w.Winner == 0 ? 0.25f : w.Winner == side ? 0.5f : 0f;
                }
            });
            return points.Sum() / maps;
        }

        /// <summary>What a level's battles look like for each kind of player.</summary>
        public struct Report
        {
            public float QuickWins, CasualWins, SlowWins, QuickTime, CasualTime;
            public float Ease => (QuickWins + CasualWins + SlowWins) / 3f;
        }

        public static Report Measure(LevelDef def, int games, int firstSeed = 1000)
        {
            (float wins, float time) Of(float think)
            {
                int wins = 0; float time = 0;
                for (int s = 0; s < games; s++) { float t = Play(def, firstSeed + s, think); if (t > 0) { wins++; time += t; } }
                return ((float)wins / games, time / Math.Max(1, wins));
            }
            var q = Of(Quick); var c = Of(Casual); var l = Of(Slow);
            return new Report { QuickWins = q.wins, CasualWins = c.wins, SlowWins = l.wins, QuickTime = q.time, CasualTime = c.time };
        }

        /// <summary>The ease a level should have: a steady slope with a breather after every boss and halfway to the next.</summary>
        public static float WantedEase(int level)
        {
            float slope = 0.98f - 0.38f * Math.Min(1f, (level - 4) / 90f);
            return Math.Min(1f, slope + (level % 10 == 0 ? -0.08f : level % 5 == 1 ? 0.07f : 0f));
        }

        static float Misfit(int level, Report r)
        {
            float time = Math.Max(0f, 30f - r.CasualTime) + Math.Max(0f, r.CasualTime - 90f);
            return Math.Abs(r.Ease - WantedEase(level)) + Math.Max(0f, 0.85f - r.QuickWins) * 3f + Math.Max(0f, 0.5f - r.CasualWins) + time * 0.03f;
        }

        /// <summary>Picks the layout that comes closest to the wanted difficulty and pace, and its three-star time.</summary>
        public static (int salt, int par, Report report) Choose(int level)
        {
            const int Layouts = 60;
            var finalists = Enumerable.Range(0, Layouts).Select(salt => (salt, fit: Misfit(level, Measure(Levels.Generate(level, salt), 10)))).OrderBy(x => x.fit).Take(5)
                .Select(x => (x.salt, report: Measure(Levels.Generate(level, x.salt), 120, 5000))).OrderBy(x => Misfit(level, x.report)).ToList();
            var best = finalists[0];
            return (best.salt, (int)Math.Ceiling(best.report.QuickTime * 1.3f), best.report);
        }

        static string Fill(string text, string marker, int[] values)
        {
            int a = text.IndexOf(marker) + marker.Length, b = text.IndexOf("};", a);
            return text.Substring(0, a) + " " + string.Join(", ", values) + " " + text.Substring(b);
        }

        /// <summary>Chooses every generated level again and writes the result into the source of LevelSalts.cs.</summary>
        public static string RebuildSeeds(string source, out string notes)
        {
            var salts = new int[LastLevel - 3]; var pars = new int[salts.Length]; var lines = new string[salts.Length];
            Parallel.For(0, salts.Length, Cores, i =>
            {
                var c = Choose(i + 4); salts[i] = c.salt; pars[i] = c.par; var r = c.report;
                lines[i] = $"{i + 4}: salt {c.salt}, wins {r.QuickWins:P0}/{r.CasualWins:P0}/{r.SlowWins:P0}, ease {r.Ease:0.00} of {WantedEase(i + 4):0.00}, {r.QuickTime:0}s and {r.CasualTime:0}s";
            });
            notes = string.Join("\n", lines);
            return Fill(Fill(source, "Salts = {", salts), "Pars = {", pars);
        }
    }
}
