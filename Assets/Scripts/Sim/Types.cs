using System;
using System.Collections.Generic;

namespace TowerWar.Sim
{
    public enum TowerKind { Normal, Barracks, Fortress, Cannon, Stable, Mage }

    /// <summary>What a tower trains, in the same order as <see cref="TowerKind"/>.</summary>
    public enum UnitKind { Swordsman, Spearman, Knight, Archer, Cavalry, Mage }

    public struct V2
    {
        public float X, Y;
        public V2(float x, float y) { X = x; Y = y; }
        public static V2 operator +(V2 a, V2 b) => new V2(a.X + b.X, a.Y + b.Y);
        public static V2 operator -(V2 a, V2 b) => new V2(a.X - b.X, a.Y - b.Y);
        public static V2 operator *(V2 a, float s) => new V2(a.X * s, a.Y * s);
        public float Length => (float)Math.Sqrt(X * X + Y * Y);
        public static float Dist(V2 a, V2 b) => (a - b).Length;

        public static float DistToSegment(V2 p, V2 a, V2 b)
        {
            V2 ab = b - a, ap = p - a;
            float len2 = ab.X * ab.X + ab.Y * ab.Y;
            float t = len2 < 1e-6f ? 0f : Math.Max(0f, Math.Min(1f, (ap.X * ab.X + ap.Y * ab.Y) / len2));
            return Dist(p, a + ab * t);
        }

        static float Cross(V2 o, V2 a, V2 b) => (a.X - o.X) * (b.Y - o.Y) - (a.Y - o.Y) * (b.X - o.X);

        public static bool SegmentsCross(V2 a, V2 b, V2 c, V2 d) =>
            Cross(a, b, c) * Cross(a, b, d) < 0f && Cross(c, d, a) * Cross(c, d, b) < 0f;
    }

    public class TowerDef
    {
        public V2 Pos; public int Owner; public TowerKind Kind; public float Units;
        public TowerDef(float x, float y, int owner, float units, TowerKind kind = TowerKind.Normal)
        { Pos = new V2(x, y); Owner = owner; Units = units; Kind = kind; }
    }

    public struct Rock { public V2 Pos; public float Radius; }

    public class LevelDef
    {
        public int Number;
        public List<TowerDef> Towers = new List<TowerDef>();
        public List<Rock> Rocks = new List<Rock>();
        public int Enemies = 1;
        /// <summary>Enemy production multiplier; 1 matches an un-upgraded player.</summary>
        public float EnemyRate = 1f;
        /// <summary>Seconds between enemy decisions.</summary>
        public float EnemyThink = 1f;
        public bool Boss;
        public string Hint;
        /// <summary>Finish within this many seconds for three stars.</summary>
        public float ParTime = 60f;
    }

    /// <summary>Permanent upgrades the player brings into a level.</summary>
    public struct PlayerPerks { public float BonusUnits, RateBonus, RushBonus; }

    public class Tower
    {
        public int Id; public V2 Pos; public int Owner; public TowerKind Kind; public float Units;
        public readonly List<Link> Links = new List<Link>();
        internal float CannonTimer;
        /// <summary>1-4, the fourth marking a full tower. It lags a little when the tower shrinks, so rules, AI and view all read it here.</summary>
        public int Tier = 1;
        public int Level => Math.Min(Tier, 3);
        /// <summary>A hostile mage tower nearby slows its training.</summary>
        public bool Chilled { get; internal set; }
        /// <summary>Bigger towers can charge in more directions at once.</summary>
        public int MaxLinks => Level;
    }

    public class Link { public Tower From, To; internal float Acc; }

    public class Unit
    {
        public int Id, Owner, From, To; public UnitKind Kind;
        /// <summary>Clashes it can still absorb, and what it adds to or takes from the tower it reaches.</summary>
        public int Power;
        /// <summary>Distance along the lane now, and before the latest step so the view can interpolate.</summary>
        public float Dist, Prev, Length;
        public bool Dead, Slowed;
        /// <summary>For the view only: which of the four shared marching beats it follows, or -1.</summary>
        public int Beat;
    }

    public enum EventType { Arrive, Clash, Capture, LevelUp, LevelDown, CannonShot, Slowed, LinkMade, LinkCut, RushStart, FinalPush }

    public struct SimEvent
    {
        public EventType Type; public int Tower, Owner, PrevOwner; public V2 Pos;
        /// <summary>Clashes and cannon shots: the victims' kinds, whether each side died, and the first one's heading.</summary>
        public UnitKind Unit, PrevUnit; public bool Died, PrevDied; public V2 Dir;
    }
}
