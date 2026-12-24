using System;
using System.Collections.Generic;

namespace TowerWar.Sim
{
    public enum TowerKind { Normal, Barracks, Fortress, Cannon }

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
        public int Level => World.LevelFor(Units);
        /// <summary>Bigger towers can charge in more directions at once.</summary>
        public int MaxLinks => Level;
    }

    public class Link { public Tower From, To; internal float Acc; }

    public class Unit { public int Id, Owner, From, To; public float Dist, Length; public bool Dead; }

    public enum EventType { Arrive, Clash, Capture, LevelUp, LevelDown, CannonShot, LinkMade, LinkCut, RushStart }

    public struct SimEvent
    {
        public EventType Type; public int Tower, Owner, PrevOwner; public V2 Pos;
    }
}
