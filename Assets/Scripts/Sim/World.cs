using System;
using System.Collections.Generic;

namespace TowerWar.Sim
{
    /// <summary>The whole battle, with no Unity dependency so levels can be simulated headlessly.</summary>
    public class World
    {
        public const int Neutral = 0, Player = 1;
        public const float MaxUnits = 60f, Level2At = 10f, Level3At = 30f;
        public const float UnitSpeed = 2.1f, TowerRadius = 0.62f, CannonRange = 2.7f, CannonInterval = 0.9f;
        public const float RushDuration = 6f;

        public readonly LevelDef Def;
        public readonly List<Tower> Towers = new List<Tower>();
        public readonly List<SimEvent> Events = new List<SimEvent>();
        public readonly List<Unit>[] Lanes;
        public float Time { get; private set; }
        public float RushCharge { get; private set; }
        public float RushLeft { get; private set; }
        /// <summary>0 while playing, otherwise the winning faction (2 means the player lost).</summary>
        public int Winner { get; private set; }

        readonly bool[] open;
        readonly PlayerPerks perks;
        readonly List<Commander> commanders = new List<Commander>();
        int nextUnit;

        public World(LevelDef def, PlayerPerks perks = default, int seed = 1)
        {
            Def = def; this.perks = perks;
            int n = def.Towers.Count;
            for (int i = 0; i < n; i++)
            {
                var d = def.Towers[i];
                float units = d.Units + (d.Owner == Player ? perks.BonusUnits : 0f);
                Towers.Add(new Tower { Id = i, Pos = d.Pos, Owner = d.Owner, Kind = d.Kind, Units = Math.Min(MaxUnits, units) });
            }
            Lanes = new List<Unit>[n * n];
            open = new bool[n * n];
            for (int i = 0; i < n; i++)
                for (int j = 0; j < n; j++)
                {
                    Lanes[i * n + j] = new List<Unit>();
                    open[i * n + j] = i != j && PathOpen(def, i, j);
                }
            for (int e = 0; e < def.Enemies; e++)
                commanders.Add(new Commander(this, 2 + e, def.EnemyThink, seed * 31 + e));
        }

        public static int LevelFor(float units) => units >= Level3At ? 3 : units >= Level2At ? 2 : 1;

        public static bool PathOpen(LevelDef def, int a, int b)
        {
            V2 p = def.Towers[a].Pos, q = def.Towers[b].Pos;
            foreach (var r in def.Rocks)
                if (V2.DistToSegment(r.Pos, p, q) < r.Radius + 0.12f) return false;
            for (int k = 0; k < def.Towers.Count; k++)
                if (k != a && k != b && V2.DistToSegment(def.Towers[k].Pos, p, q) < TowerRadius) return false;
            return true;
        }

        public bool CanReach(Tower a, Tower b) => open[a.Id * Towers.Count + b.Id];

        public static Link FindLink(Tower a, Tower b)
        {
            foreach (var l in a.Links) if (l.To == b) return l;
            return null;
        }

        public bool TryLink(int owner, Tower from, Tower to)
        {
            if (Winner != 0 || from.Owner != owner || from == to || !CanReach(from, to)) return false;
            if (FindLink(from, to) != null || from.Links.Count >= from.MaxLinks) return false;
            // Two friendly towers feeding each other would achieve nothing, so the new order wins.
            var back = FindLink(to, from);
            if (back != null && to.Owner == owner) to.Links.Remove(back);
            from.Links.Add(new Link { From = from, To = to, Acc = 0.6f });
            Emit(EventType.LinkMade, from, owner);
            return true;
        }

        public void Cut(Link link)
        {
            if (link.From.Links.Remove(link)) Emit(EventType.LinkCut, link.From, link.From.Owner);
        }

        public bool TryRush()
        {
            if (RushCharge < 1f || Winner != 0) return false;
            RushCharge = 0f; RushLeft = RushDuration;
            Events.Add(new SimEvent { Type = EventType.RushStart, Owner = Player });
            return true;
        }

        public float RateOf(Tower t)
        {
            if (t.Owner == Neutral) return 0f;
            float r = t.Level == 3 ? 2.3f : t.Level == 2 ? 1.75f : 1.35f;
            if (t.Kind == TowerKind.Barracks) r *= 1.5f;
            if (t.Owner == Player) r *= (1f + perks.RateBonus) * (RushLeft > 0f ? 2f : 1f);
            else r *= Def.EnemyRate;
            return r;
        }

        public float SpeedOf(int owner) => owner == Player && RushLeft > 0f ? UnitSpeed * 1.4f : UnitSpeed;

        public float Force(int owner)
        {
            float s = 0f;
            foreach (var t in Towers) if (t.Owner == owner) s += t.Units;
            foreach (var lane in Lanes) foreach (var u in lane) if (u.Owner == owner) s += 1f;
            return s;
        }

        public V2 PosOf(Unit u)
        {
            V2 a = Towers[u.From].Pos, b = Towers[u.To].Pos;
            return a + (b - a) * (u.Dist / u.Length);
        }

        void Emit(EventType type, Tower t, int owner, int prev = 0) =>
            Events.Add(new SimEvent { Type = type, Tower = t.Id, Owner = owner, PrevOwner = prev, Pos = t.Pos });

        public void Step(float dt)
        {
            if (Winner != 0) return;
            Time += dt;
            if (RushLeft > 0f) RushLeft = Math.Max(0f, RushLeft - dt);
            else RushCharge = Math.Min(1f, RushCharge + dt / 50f * (1f + perks.RushBonus));

            foreach (var c in commanders) c.Tick(dt);
            Produce(dt);
            March(dt);
            FireCannons(dt);
            foreach (var lane in Lanes) lane.RemoveAll(u => u.Dead);
            CheckEnd();
        }

        void Produce(float dt)
        {
            foreach (var t in Towers)
            {
                if (t.Owner == Neutral) continue;
                float rate = RateOf(t);
                if (t.Links.Count == 0) { SetUnits(t, Math.Min(MaxUnits, t.Units + rate * dt)); continue; }
                foreach (var l in t.Links)
                {
                    l.Acc = Math.Min(8f, l.Acc + rate * dt);
                    if (l.Acc < 1f) continue;
                    // Keep marching soldiers from overlapping when reinforcements pour through a full tower.
                    var lane = Lanes[t.Id * Towers.Count + l.To.Id];
                    if (lane.Count > 0 && lane[lane.Count - 1].Dist < TowerRadius + 0.2f) continue;
                    l.Acc -= 1f;
                    lane.Add(new Unit
                    {
                        Id = nextUnit++, Owner = t.Owner, From = t.Id, To = l.To.Id,
                        Dist = TowerRadius * 0.8f, Length = V2.Dist(t.Pos, l.To.Pos)
                    });
                }
            }
        }

        void March(float dt)
        {
            int n = Towers.Count;
            foreach (var lane in Lanes)
                foreach (var u in lane) u.Dist += SpeedOf(u.Owner) * dt;

            for (int i = 0; i < n; i++)
                for (int j = i + 1; j < n; j++)
                {
                    var a = Lanes[i * n + j]; var b = Lanes[j * n + i];
                    if (a.Count == 0 || b.Count == 0) continue;
                    foreach (var u in a)
                        foreach (var v in b)
                        {
                            if (u.Dead) break;
                            if (v.Dead || u.Owner == v.Owner || u.Dist + v.Dist < u.Length) continue;
                            u.Dead = v.Dead = true;
                            Events.Add(new SimEvent { Type = EventType.Clash, Owner = u.Owner, PrevOwner = v.Owner, Pos = PosOf(u) });
                        }
                }

            foreach (var lane in Lanes)
                foreach (var u in lane)
                    if (!u.Dead && u.Dist >= u.Length - TowerRadius * 0.7f) { u.Dead = true; Arrive(u, Towers[u.To]); }
        }

        void Arrive(Unit u, Tower t)
        {
            if (t.Owner == u.Owner)
            {
                if (t.Units < MaxUnits) SetUnits(t, Math.Min(MaxUnits, t.Units + 1f));
                else if (t.Links.Count > 0)
                {
                    // A full tower relays reinforcements to whichever charge is hungriest.
                    var best = t.Links[0];
                    foreach (var l in t.Links) if (l.Acc < best.Acc) best = l;
                    best.Acc += 1f;
                }
                Emit(EventType.Arrive, t, u.Owner, t.Owner);
                return;
            }
            Emit(EventType.Arrive, t, u.Owner, t.Owner);
            float left = t.Units - (t.Kind == TowerKind.Fortress ? 0.5f : 1f);
            if (left >= 0f) { SetUnits(t, left); return; }
            int prev = t.Owner;
            t.Links.Clear();
            t.Owner = u.Owner; t.Units = 1f; t.CannonTimer = CannonInterval;
            if (u.Owner == Player && RushLeft <= 0f) RushCharge = Math.Min(1f, RushCharge + 0.2f * (1f + perks.RushBonus));
            Emit(EventType.Capture, t, u.Owner, prev);
        }

        void SetUnits(Tower t, float units)
        {
            int before = t.Level;
            t.Units = units;
            int after = t.Level;
            if (after > before) Emit(EventType.LevelUp, t, t.Owner);
            else if (after < before)
            {
                while (t.Links.Count > t.MaxLinks) t.Links.RemoveAt(t.Links.Count - 1);
                Emit(EventType.LevelDown, t, t.Owner);
            }
        }

        void FireCannons(float dt)
        {
            foreach (var t in Towers)
            {
                if (t.Kind != TowerKind.Cannon || t.Owner == Neutral) continue;
                t.CannonTimer -= dt;
                if (t.CannonTimer > 0f) continue;
                Unit best = null; float bestD = CannonRange;
                foreach (var lane in Lanes)
                    foreach (var u in lane)
                    {
                        if (u.Dead || u.Owner == t.Owner) continue;
                        float d = V2.Dist(PosOf(u), t.Pos);
                        if (d < bestD) { bestD = d; best = u; }
                    }
                if (best == null) continue;
                best.Dead = true; t.CannonTimer = CannonInterval;
                Events.Add(new SimEvent { Type = EventType.CannonShot, Tower = t.Id, Owner = t.Owner, PrevOwner = best.Owner, Pos = PosOf(best) });
            }
        }

        void CheckEnd()
        {
            bool player = false, enemy = false;
            foreach (var t in Towers) { if (t.Owner == Player) player = true; else if (t.Owner > Player) enemy = true; }
            if (player && enemy) return;
            // Soldiers still on the road can retake a tower, so wait for them.
            foreach (var lane in Lanes)
                foreach (var u in lane) { if (u.Owner == Player) player = true; else enemy = true; }
            if (!player) Winner = 2; else if (!enemy) Winner = Player;
        }
    }
}
