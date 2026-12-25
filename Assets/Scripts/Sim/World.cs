using System;
using System.Collections.Generic;

namespace TowerWar.Sim
{
    /// <summary>The whole battle, with no Unity dependency so levels can be simulated headlessly.</summary>
    public class World
    {
        public const int Neutral = 0, Player = 1;
        public const float MaxUnits = 60f, Level2At = 10f, Level3At = 30f;
        public const float UnitSpeed = 2.1f, TowerRadius = 0.62f, CannonRange = 2.4f, CannonInterval = 3f;
        public const float RushDuration = 6f;
        public const float SlowRange = 3.2f, SlowFactor = 0.5f, ChillFactor = 0.6f;
        /// <summary>A tower that shrinks keeps its tier until it is this far below the threshold.</summary>
        public const float TierSlack = 2f;
        /// <summary>A side holding this share of all owned troops for a while starts a final push, which ends decided battles.</summary>
        public const float PushShare = 0.75f, PushDelay = 6f, PushRamp = 15f, PushBonus = 1f, PatienceTime = 120f;
        /// <summary>Hostile soldiers in one lane fight when the one behind gets this close.</summary>
        const float Contact = 0.2f;
        const float SpawnDist = TowerRadius * 0.8f;
        // Small steps snowball: check any change with BuildingsAreWorthTakingButNeverDominate.
        public const float BarracksRate = 1.05f, FortressRate = 0.515f, StableRate = 1.03f, CavalrySpeed = 1.5f;

        public readonly LevelDef Def;
        public readonly List<Tower> Towers = new List<Tower>();
        public readonly List<SimEvent> Events = new List<SimEvent>();
        public readonly List<Unit>[] Lanes;
        public float Time { get; private set; }
        public float RushCharge { get; private set; }
        public float RushLeft { get; private set; }
        /// <summary>0 while playing, otherwise the winning faction (2 means the player lost).</summary>
        public int Winner { get; private set; }
        /// <summary>How far the leading side's final push has built up, 0 to 1, and whether it is the player's.</summary>
        public float Push { get; private set; }
        public bool PlayerLeads { get; private set; }

        readonly bool[] open;
        readonly PlayerPerks perks;
        readonly List<Commander> commanders = new List<Commander>();
        readonly List<Tower> mages = new List<Tower>();
        readonly Stack<Unit> pool = new Stack<Unit>();
        int nextUnit;

        public World(LevelDef def, PlayerPerks perks = default, int seed = 1)
        {
            Def = def; this.perks = perks;
            int n = def.Towers.Count;
            for (int i = 0; i < n; i++)
            {
                var d = def.Towers[i];
                float units = d.Units + (d.Owner == Player ? perks.BonusUnits : 0f);
                Towers.Add(new Tower { Id = i, Pos = d.Pos, Owner = d.Owner, Kind = d.Kind, Units = Math.Min(MaxUnits, units), Tier = TierFor(Math.Min(MaxUnits, units)) });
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

        /// <summary>Tier 1-4 for a troop count; the fourth marks a full tower.</summary>
        /// <param name="held">The tier it already has, which it loses only a little below the threshold.</param>
        public static int TierFor(float units, int held = 1)
        {
            int Raw(float u) => u >= MaxUnits ? 4 : u >= Level3At ? 3 : u >= Level2At ? 2 : 1;
            return Math.Max(Raw(units), Math.Min(held, Raw(units + TierSlack)));
        }

        public static UnitKind UnitOf(TowerKind kind) => (UnitKind)(int)kind;
        public static int PowerOf(UnitKind kind) => kind == UnitKind.Knight ? 2 : 1;
        /// <summary>Closest that friendly soldiers in one lane may march.</summary>
        public static float GapOf(UnitKind kind) => kind == UnitKind.Cavalry ? 0.5f : 0.32f;
        public static float BaseSpeed(UnitKind kind) => kind == UnitKind.Cavalry ? UnitSpeed * CavalrySpeed : UnitSpeed;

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

        /// <summary>Soldiers trained per second for each charge. An idle tower grows by this times the soldiers' power.</summary>
        public float RateOf(Tower t, bool charging = true)
        {
            if (t.Owner == Neutral) return 0f;
            float r = t.Level == 3 ? 1.15f : t.Level == 2 ? 0.875f : 0.675f;
            if (t.Kind == TowerKind.Barracks && charging) r *= BarracksRate;
            else if (t.Kind == TowerKind.Stable && charging) r *= StableRate;
            else if (t.Kind == TowerKind.Fortress) r *= FortressRate;
            if (t.Chilled) r *= ChillFactor;
            if (charging && Push > 0f && (t.Owner == Player) == PlayerLeads) r *= 1f + PushBonus * Push;
            if (t.Owner == Player) r *= (1f + perks.RateBonus) * (RushLeft > 0f ? 2f : 1f);
            else r *= Def.EnemyRate;
            return r;
        }

        public float SpeedOf(UnitKind kind, int owner, bool slowed) =>
            BaseSpeed(kind) * (owner == Player && RushLeft > 0f ? 1.4f : 1f) * (slowed ? SlowFactor : 1f);

        public float Force(int owner)
        {
            float s = 0f;
            foreach (var t in Towers) if (t.Owner == owner) s += t.Units;
            foreach (var lane in Lanes) foreach (var u in lane) if (u.Owner == owner) s += u.Power;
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

            Tide(dt);
            foreach (var c in commanders) c.Tick(dt);
            Produce(dt);
            March(dt);
            FireCannons(dt);
            foreach (var lane in Lanes) Bury(lane);
            CheckEnd();
        }

        /// <summary>Measures who is ahead. All enemies count together, so rivals who hold each other in check still close in.</summary>
        void Tide(float dt)
        {
            float mine = 0f, theirs = 0f;
            foreach (var t in Towers) if (t.Owner == Player) mine += t.Units + 5f; else if (t.Owner != Neutral) theirs += t.Units + 5f;
            float all = mine + theirs; bool player = mine >= theirs;
            if (startShare < 0f) startShare = all > 0f ? mine / all : 0f;
            // Against several enemies the player starts with a small share, which alone must not count as losing.
            float need = player ? PushShare : Math.Max(PushShare, 1f - 0.6f * startShare);
            // Long battles end on a smaller lead.
            if (Time > PatienceTime) need = Math.Max(0.55f, need - (Time - PatienceTime) / 300f);
            if (all <= 0f || Math.Max(mine, theirs) < need * all) { ahead = 0f; Push = Math.Max(0f, Push - dt / 3f); return; }
            if (player != PlayerLeads) { ahead = 0f; Push = 0f; PlayerLeads = player; }
            ahead += dt;
            if (ahead < PushDelay) return;
            if (Push <= 0f) Events.Add(new SimEvent { Type = EventType.FinalPush, Owner = player ? Player : 2 });
            Push = Math.Min(1f, Push + dt / PushRamp);
        }
        float ahead, startShare = -1f;

        void Bury(List<Unit> lane)
        {
            int kept = 0;
            for (int i = 0; i < lane.Count; i++)
                if (lane[i].Dead) pool.Push(lane[i]); else lane[kept++] = lane[i];
            if (kept < lane.Count) lane.RemoveRange(kept, lane.Count - kept);
        }

        void Produce(float dt)
        {
            mages.Clear();
            foreach (var t in Towers) if (t.Kind == TowerKind.Mage && t.Owner != Neutral) mages.Add(t);
            foreach (var t in Towers)
            {
                t.Chilled = false;
                foreach (var m in mages) if (m.Owner != t.Owner && t.Owner != Neutral && V2.Dist(m.Pos, t.Pos) < SlowRange) t.Chilled = true;
            }
            foreach (var t in Towers)
            {
                if (t.Owner == Neutral) continue;
                float rate = RateOf(t, t.Links.Count > 0); var kind = UnitOf(t.Kind);
                if (t.Links.Count == 0) { SetUnits(t, Math.Min(MaxUnits, t.Units + rate * PowerOf(kind) * dt)); continue; }
                foreach (var l in t.Links)
                {
                    l.Acc = Math.Min(8f, l.Acc + rate * dt);
                    if (l.Acc < 1f) continue;
                    // Keep marching soldiers from overlapping when reinforcements pour through a full tower.
                    var lane = Lanes[t.Id * Towers.Count + l.To.Id];
                    if (lane.Count > 0 && lane[lane.Count - 1].Dist < SpawnDist + GapOf(kind)) continue;
                    l.Acc -= 1f;
                    var u = pool.Count > 0 ? pool.Pop() : new Unit();
                    u.Id = nextUnit++; u.Owner = t.Owner; u.From = t.Id; u.To = l.To.Id; u.Kind = kind; u.Power = PowerOf(kind);
                    u.Dist = u.Prev = SpawnDist; u.Length = V2.Dist(t.Pos, l.To.Pos); u.Dead = u.Slowed = false; u.Beat = -1;
                    lane.Add(u);
                }
            }
        }

        void March(float dt)
        {
            int n = Towers.Count;
            foreach (var lane in Lanes) if (lane.Count > 0) Advance(lane, dt);

            for (int i = 0; i < n; i++)
                for (int j = i + 1; j < n; j++)
                {
                    var a = Lanes[i * n + j]; var b = Lanes[j * n + i];
                    if (a.Count == 0 || b.Count == 0) continue;
                    foreach (var u in a)
                        foreach (var v in b)
                        {
                            // Lanes are sorted from front to back, so nobody further back has met u either.
                            if (u.Dead || u.Dist + v.Dist < u.Length) break;
                            if (!v.Dead && u.Owner != v.Owner) Fight(u, v);
                        }
                }

            foreach (var lane in Lanes)
                foreach (var u in lane)
                    if (!u.Dead && u.Dist >= u.Length - TowerRadius * 0.7f) { u.Dead = true; Arrive(u, Towers[u.To]); }
        }

        /// <summary>Moves a lane front to back. Nobody overtakes: friends queue, and enemies caught from behind fight.</summary>
        void Advance(List<Unit> lane, float dt)
        {
            Unit ahead = null;
            foreach (var u in lane)
            {
                bool slowed = InSlowField(u);
                if (slowed && !u.Slowed) Events.Add(new SimEvent { Type = EventType.Slowed, Owner = u.Owner, Unit = u.Kind, Pos = PosOf(u) });
                u.Slowed = slowed; u.Prev = u.Dist;
                float to = u.Dist + SpeedOf(u.Kind, u.Owner, u.Slowed) * dt;
                if (ahead != null)
                {
                    bool friend = ahead.Owner == u.Owner;
                    float limit = ahead.Dist - (friend ? GapOf(u.Kind) : Contact);
                    if (to > limit)
                    {
                        to = Math.Max(u.Dist, limit);
                        if (!friend) Fight(u, ahead);
                    }
                }
                u.Dist = to;
                if (!u.Dead) ahead = u;
            }
        }

        bool InSlowField(Unit u)
        {
            foreach (var m in mages)
                if (m.Owner != u.Owner && V2.Dist(PosOf(u), m.Pos) < SlowRange) return true;
            return false;
        }

        V2 DirOf(Unit u) => (Towers[u.To].Pos - Towers[u.From].Pos) * (1f / u.Length);

        void Fight(Unit u, Unit v)
        {
            int hits = Math.Min(u.Power, v.Power);
            u.Power -= hits; v.Power -= hits; u.Dead = u.Power <= 0; v.Dead = v.Power <= 0;
            Events.Add(new SimEvent
            {
                Type = EventType.Clash, Owner = u.Owner, PrevOwner = v.Owner, Pos = PosOf(u), Dir = DirOf(u),
                Unit = u.Kind, PrevUnit = v.Kind, Died = u.Dead, PrevDied = v.Dead
            });
        }

        void Arrive(Unit u, Tower t)
        {
            Emit(EventType.Arrive, t, u.Owner, t.Owner);
            // Each point of power lands separately, so a knight can break the last defender and still take the tower.
            for (int hit = 0; hit < u.Power; hit++) Land(u.Owner, t);
        }

        void Land(int owner, Tower t)
        {
            if (t.Owner == owner)
            {
                if (t.Units < MaxUnits) SetUnits(t, Math.Min(MaxUnits, t.Units + 1f));
                else if (t.Links.Count > 0)
                {
                    // A full tower relays reinforcements to whichever charge is hungriest.
                    var best = t.Links[0];
                    foreach (var l in t.Links) if (l.Acc < best.Acc) best = l;
                    best.Acc += 1f / PowerOf(UnitOf(t.Kind));
                }
                return;
            }
            // Nobody mans the walls of a grey fortress, or taking one would never pay.
            float left = t.Units - (t.Kind == TowerKind.Fortress && t.Owner != Neutral ? 0.5f : 1f);
            if (left >= 0f) { SetUnits(t, left); return; }
            int prev = t.Owner;
            t.Links.Clear();
            t.Owner = owner; t.Units = 1f; t.Tier = 1; t.CannonTimer = CannonInterval;
            if (owner == Player && RushLeft <= 0f) RushCharge = Math.Min(1f, RushCharge + 0.2f * (1f + perks.RushBonus));
            Emit(EventType.Capture, t, owner, prev);
        }

        void SetUnits(Tower t, float units)
        {
            int before = t.Level;
            t.Units = units; t.Tier = TierFor(units, t.Tier);
            int after = t.Level;
            if (after > before) Emit(EventType.LevelUp, t, t.Owner);
            else if (after < before)
            {
                while (t.Links.Count > t.MaxLinks) Cut(t.Links[t.Links.Count - 1]);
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
                best.Dead = --best.Power <= 0; t.CannonTimer = CannonInterval;
                Events.Add(new SimEvent
                {
                    Type = EventType.CannonShot, Tower = t.Id, Owner = t.Owner, PrevOwner = best.Owner, Pos = PosOf(best),
                    Dir = DirOf(best), PrevUnit = best.Kind, PrevDied = best.Dead
                });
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
