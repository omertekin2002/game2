using System;
using System.Collections.Generic;

namespace TowerWar.Sim
{
    /// <summary>Computer opponent. It also stands in for the player when levels are tested.</summary>
    public class Commander
    {
        readonly World w; readonly int me; readonly float interval; readonly Random rng;
        readonly List<Tower> mine = new List<Tower>();
        float timer;
        /// <summary>The hostile tower that every order favours until it falls.</summary>
        Tower siege;

        public Commander(World world, int owner, float think, int seed)
        {
            w = world; me = owner; interval = think; rng = new Random(seed);
            timer = think * (1f + (float)rng.NextDouble());
        }

        public void Tick(float dt)
        {
            timer -= dt;
            if (timer > 0f) return;
            timer = interval * (0.7f + 0.6f * (float)rng.NextDouble());
            mine.Clear();
            foreach (var t in w.Towers) if (t.Owner == me) mine.Add(t);
            siege = PickSiege();
            // Slow commanders give one order at a time; quick ones coordinate more towers.
            int orders = interval < 1f ? 3 : interval < 1.6f ? 2 : 1;
            while (orders > 0 && mine.Count > 0)
            {
                int k = rng.Next(mine.Count);
                var t = mine[k]; mine.RemoveAt(k);
                if (Order(t)) orders--;
            }
        }

        /// <summary>
        /// The hostile tower that all towers in reach could take soonest together, or null when none would fall. This is what
        /// brings down big idle towers, which no single charge can. Slow commanders take longer to think of it.
        /// </summary>
        Tower PickSiege()
        {
            if (w.Time < Math.Min(100f, interval * 35f)) return null;
            Tower best = null; float soonest = 60f;
            foreach (var o in w.Towers)
            {
                if (o.Owner == me || o.Owner == World.Neutral) continue;
                float gain = 0f, road = 0f;
                foreach (var t in mine)
                {
                    if (!w.CanReach(t, o) || t.Units < 8f && World.FindLink(t, o) == null) continue;
                    gain += Strength(t, true) * (o.Kind == TowerKind.Fortress ? 0.5f : 1f);
                    if (World.FindLink(o, t) != null) gain -= Strength(o, true);
                    road = Math.Max(road, V2.Dist(t.Pos, o.Pos) / World.BaseSpeed(World.UnitOf(t.Kind)));
                }
                // Full towers pass reinforcements on, so those behind them count as well.
                foreach (var t in mine)
                {
                    if (w.CanReach(t, o)) continue;
                    foreach (var f in mine) if (f.Tier == 4 && w.CanReach(t, f) && w.CanReach(f, o)) { gain += Strength(t, true) * (o.Kind == TowerKind.Fortress ? 0.5f : 1f); break; }
                }
                if (o.Links.Count == 0) gain -= Strength(o, false);
                foreach (var f in w.Towers) if (f.Owner == o.Owner && World.FindLink(f, o) != null) gain -= Strength(f, true);
                if (gain < 0.1f) continue;
                float time = road + o.Units / gain;
                // Once the player is nearly beaten, rivals stop quarrelling and finish the job.
                if (me != World.Player && o.Owner == World.Player && w.Push > 0f && !w.PlayerLeads) time *= 0.4f;
                time *= 1f + Quarrel(o);
                if (o == siege) time *= 0.7f;
                if (time < soonest) { soonest = time; best = o; }
            }
            return best;
        }

        /// <summary>Enemies tire of fighting each other, or they would trade the same tower for ever.</summary>
        float Quarrel(Tower o) => me != World.Player && o.Owner > World.Player ? Math.Min(3f, w.Time / 60f) : 0f;

        float Strength(Tower t, bool charging) => w.RateOf(t, charging) * World.PowerOf(World.UnitOf(t.Kind));

        int Threat(Tower t)
        {
            int n = 0;
            foreach (var o in w.Towers)
                if (World.FindLink(o, t) != null) n += o.Owner == t.Owner ? -1 : 1;
            return n;
        }

        bool Order(Tower t)
        {
            int threat = Threat(t);
            for (int i = t.Links.Count - 1; i >= 0; i--)
            {
                var l = t.Links[i];
                bool idle = l.To.Owner == me && l.To.Units >= World.MaxUnits && l.To.Links.Count == 0;
                bool endangered = threat > 0 && t.Units < 5f && World.FindLink(l.To, t) == null;
                if (idle || endangered) { w.Cut(l); return true; }
            }
            if (t.Units < (threat > 0 ? 9f : 5f)) return false;

            Tower best = null; float bestScore = 0.9f;
            foreach (var o in w.Towers)
            {
                if (!w.CanReach(t, o) || World.FindLink(t, o) != null) continue;
                float s = Score(t, o) * (0.8f + 0.4f * (float)rng.NextDouble());
                if (s > bestScore) { bestScore = s; best = o; }
            }
            if (best == null) return false;
            if (t.Links.Count < t.MaxLinks) return w.TryLink(me, t, best);

            Link worst = null; float worstScore = float.MaxValue;
            foreach (var l in t.Links) { float s = Score(t, l.To); if (s < worstScore) { worstScore = s; worst = l; } }
            if (worst == null || bestScore < worstScore * 1.6f) return false;
            w.Cut(worst);
            return w.TryLink(me, t, best);
        }

        float Score(Tower from, Tower to)
        {
            float dist = V2.Dist(from.Pos, to.Pos);
            if (to.Owner == me)
            {
                if (World.FindLink(to, from) != null) return 0f;
                int threat = Threat(to);
                if (threat > 0) return 4f / (1f + to.Units * 0.15f) + 0.3f;
                // Feed towers that are already fighting on the front line.
                return to.Links.Count > 0 && from.Units > 25f ? 1.1f : 0f;
            }
            float cost = to.Units * (to.Kind == TowerKind.Fortress && to.Owner != World.Neutral ? 2f : 1f) / 1.5f + dist / World.BaseSpeed(World.UnitOf(from.Kind));
            float s = 30f / (6f + cost);
            foreach (var o in w.Towers) if (o != from && o.Owner == me && World.FindLink(o, to) != null) s += 0.7f;
            if (to.Kind != TowerKind.Normal) s += 0.4f;
            if (to.Owner != World.Neutral)
            {
                if (World.FindLink(to, from) != null) s += 1.2f;
                if (to.Links.Count > 0) s += 0.5f;
                else if (from.Level <= to.Level) s -= 0.6f;
                if (to == siege) s += 2f;
                s -= Quarrel(to);
            }
            return s;
        }
    }
}
