using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using NUnit.Framework;
using TowerWar.EditorTools;
using TowerWar.Sim;

public class WorldTests
{
    static World Make(params TowerDef[] towers)
    {
        var d = new LevelDef { Number = 1, Enemies = 0 }; d.Towers.AddRange(towers); return new World(d);
    }
    static void Run(World w, float seconds) { for (float t = 0; t < seconds; t += 1 / 60f) w.Step(1 / 60f); }

    [Test] public void IdleTowerGrowsAndNeutralDoesNot()
    {
        var w = Make(new TowerDef(0, -4, 1, 5), new TowerDef(0, 0, 0, 5), new TowerDef(0, 4, 2, 5)); Run(w, 6);
        Assert.Greater(w.Towers[0].Units, 8); Assert.AreEqual(5, w.Towers[1].Units);
    }

    [Test] public void ChargeCapturesNeutralWithoutDrainingSource()
    {
        var w = Make(new TowerDef(0, -4, 1, 5), new TowerDef(0, 0, 0, 5), new TowerDef(0, 5, 2, 5));
        Assert.IsTrue(w.TryLink(1, w.Towers[0], w.Towers[1])); Run(w, 14);
        Assert.AreEqual(1, w.Towers[1].Owner); Assert.AreEqual(5, w.Towers[0].Units, 0.01f);
        Assert.IsTrue(w.Events.Any(e => e.Type == EventType.Capture && e.Tower == 1));
    }

    [Test] public void BiggerTowersChargeInMoreDirections()
    {
        foreach (var (units, links) in new[] { (5, 1), (10, 2), (30, 3) })
        {
            var w = Make(new TowerDef(0, 0, 1, units), new TowerDef(3, 0, 0, 50), new TowerDef(-3, 0, 0, 50), new TowerDef(0, 3, 0, 50), new TowerDef(0, -3, 2, 50));
            int made = Enumerable.Range(1, 4).Count(i => w.TryLink(1, w.Towers[0], w.Towers[i]));
            Assert.AreEqual(links, made);
        }
    }

    [Test] public void ShrinkingTowerLosesExtraCharges()
    {
        var w = Make(new TowerDef(0, 0, 1, 10), new TowerDef(3, 0, 0, 50), new TowerDef(-3, 0, 0, 50), new TowerDef(0, 4, 2, 20));
        w.TryLink(1, w.Towers[0], w.Towers[1]); w.TryLink(1, w.Towers[0], w.Towers[2]); w.TryLink(2, w.Towers[3], w.Towers[0]); Run(w, 6);
        Assert.AreEqual(1, w.Towers[0].Links.Count);
    }

    [Test] public void EqualOpposingChargesCancelOut()
    {
        var w = Make(new TowerDef(0, -3, 1, 5), new TowerDef(0, 3, 2, 5));
        w.TryLink(1, w.Towers[0], w.Towers[1]); w.TryLink(2, w.Towers[1], w.Towers[0]); Run(w, 15);
        Assert.AreEqual(5, w.Towers[0].Units, 0.01f); Assert.AreEqual(5, w.Towers[1].Units, 0.01f);
    }

    [Test] public void RocksAndTowersBlockPaths()
    {
        var d = new LevelDef { Enemies = 0 };
        d.Towers.AddRange(new[] { new TowerDef(0, -4, 1, 9), new TowerDef(0, 0, 0, 5), new TowerDef(0, 4, 2, 5), new TowerDef(3, -4, 0, 5) });
        d.Rocks.Add(new Rock { Pos = new V2(1.5f, -4), Radius = 0.4f });
        var w = new World(d);
        Assert.IsFalse(w.TryLink(1, w.Towers[0], w.Towers[2])); Assert.IsFalse(w.TryLink(1, w.Towers[0], w.Towers[3]));
        Assert.IsTrue(w.TryLink(1, w.Towers[0], w.Towers[1]));
    }

    [Test] public void FriendlyLinksReverseInsteadOfLooping()
    {
        var w = Make(new TowerDef(0, -3, 1, 5), new TowerDef(0, 0, 1, 5), new TowerDef(0, 4, 2, 5));
        w.TryLink(1, w.Towers[0], w.Towers[1]); Assert.IsTrue(w.TryLink(1, w.Towers[1], w.Towers[0]));
        Assert.AreEqual(0, w.Towers[0].Links.Count);
    }

    [Test] public void PlayerCannotCommandOtherTowers()
    {
        var w = Make(new TowerDef(0, -3, 1, 5), new TowerDef(0, 3, 2, 5));
        Assert.IsFalse(w.TryLink(1, w.Towers[1], w.Towers[0]));
    }

    [Test] public void CapturingEverythingWins()
    {
        var w = Make(new TowerDef(-2, -2, 1, 30), new TowerDef(2, -2, 1, 30), new TowerDef(0, 2, 2, 3));
        w.TryLink(1, w.Towers[0], w.Towers[2]); w.TryLink(1, w.Towers[1], w.Towers[2]); Run(w, 30);
        Assert.AreEqual(World.Player, w.Winner);
    }

    static World Duel(TowerKind mine, TowerKind theirs = TowerKind.Normal) =>
        Make(new TowerDef(0, -4, 1, 9, mine), new TowerDef(0, 4, 2, 9, theirs));
    static List<Unit> Lane(World w, int from, int to) => w.Lanes[from * w.Towers.Count + to];

    [Test] public void EveryTowerTrainsItsOwnSoldiers()
    {
        var expected = new[] { UnitKind.Swordsman, UnitKind.Spearman, UnitKind.Knight, UnitKind.Archer, UnitKind.Cavalry, UnitKind.Mage };
        for (int k = 0; k < expected.Length; k++)
        {
            var w = Duel((TowerKind)k); w.TryLink(1, w.Towers[0], w.Towers[1]); Run(w, 2);
            Assert.AreEqual(expected[k], Lane(w, 0, 1)[0].Kind);
        }
    }

    [Test] public void FortressTrainsAtHalfSpeedAndStablesSlightlyFaster()
    {
        float Rate(TowerKind k) { var w = Duel(k); return w.RateOf(w.Towers[0]); }
        Assert.AreEqual(World.FortressRate, Rate(TowerKind.Fortress) / Rate(TowerKind.Normal), 0.01f);
        Assert.AreEqual(World.StableRate, Rate(TowerKind.Stable) / Rate(TowerKind.Normal), 0.01f);
    }

    [Test] public void KnightAbsorbsTwoClashes()
    {
        var w = Duel(TowerKind.Fortress); w.TryLink(1, w.Towers[0], w.Towers[1]); w.TryLink(2, w.Towers[1], w.Towers[0]); Run(w, 24);
        var clashes = w.Events.Where(e => e.Type == EventType.Clash).ToList();
        Assert.Greater(clashes.Count, 3);
        for (int i = 0; i < clashes.Count; i++)
        {
            Assert.IsTrue(clashes[i].PrevDied, "a swordsman falls in every clash");
            Assert.AreEqual(i % 2 == 1, clashes[i].Died, "a knight falls in every second one");
        }
    }

    [Test] public void KnightCountsAsTwoOnArrival()
    {
        foreach (int owner in new[] { 0, 1 })
        {
            var w = Make(new TowerDef(0, -3, 1, 5, TowerKind.Fortress), new TowerDef(0, 0, owner, 20), new TowerDef(0, 5, 2, 5));
            // The target has to be busy, or it would grow by itself.
            if (owner == 1) w.TryLink(1, w.Towers[1], w.Towers[2]);
            w.TryLink(1, w.Towers[0], w.Towers[1]);
            while (!w.Events.Any(e => e.Type == EventType.Arrive && e.Tower == 1)) w.Step(1 / 60f);
            Assert.AreEqual(owner == 1 ? 22 : 18, w.Towers[1].Units, 0.01f);
        }
    }

    [Test] public void KnightTakesATowerWithItsLastPoint()
    {
        var w = Make(new TowerDef(0, -3, 1, 5, TowerKind.Fortress), new TowerDef(0, 0, 0, 1), new TowerDef(0, 5, 2, 5));
        w.TryLink(1, w.Towers[0], w.Towers[1]);
        while (!w.Events.Any(e => e.Type == EventType.Arrive)) w.Step(1 / 60f);
        Assert.AreEqual(1, w.Towers[1].Owner); Assert.AreEqual(1, w.Towers[1].Units, 0.01f);
    }

    [Test] public void FullFortressRelaysStrengthWithoutMultiplyingIt()
    {
        // 60 seconds of one swordsman lane into a full fortress must not leave as twice the strength.
        // The enemy is as strong as the player, so no final push speeds the charges up.
        var w = Make(new TowerDef(0, -4, 1, 5), new TowerDef(0, 0, 1, 60, TowerKind.Fortress), new TowerDef(0, 5, 0, 60), new TowerDef(3, 5, 2, 60));
        w.TryLink(1, w.Towers[0], w.Towers[1]); w.TryLink(1, w.Towers[1], w.Towers[2]);
        float knights = w.RateOf(w.Towers[1]), swords = w.RateOf(w.Towers[0]); Run(w, 20);
        float strength = 60 - w.Towers[2].Units, most = (knights * 2 + swords) * 20 + 2;
        Assert.That(strength, Is.InRange(knights * 2 * 14, most));
    }

    [Test] public void CavalryRidesFaster()
    {
        float Reach(TowerKind k)
        {
            var w = Duel(k); w.TryLink(1, w.Towers[0], w.Towers[1]);
            while (Lane(w, 0, 1).Count == 0) w.Step(1 / 60f);
            float from = Lane(w, 0, 1)[0].Dist; Run(w, 1); return Lane(w, 0, 1)[0].Dist - from;
        }
        Assert.AreEqual(1.5f, Reach(TowerKind.Stable) / Reach(TowerKind.Normal), 0.03f);
    }

    [Test] public void MageSlowsOnlyEnemiesInRange()
    {
        foreach (int owner in new[] { 0, 1, 2 })
        {
            var w = Make(new TowerDef(0, -5, 1, 9), new TowerDef(0, 5, 2, 9), new TowerDef(1.5f, 0, owner, 9, TowerKind.Mage));
            w.TryLink(1, w.Towers[0], w.Towers[1]);
            while (Lane(w, 0, 1).Count == 0) w.Step(1 / 60f);
            var u = Lane(w, 0, 1)[0]; float near = 0, far = 0;
            while (u.Dist < 6)
            {
                w.Step(1 / 60f); float v = (u.Dist - u.Prev) * 60;
                if (u.Dist > 1 && u.Dist < 2) far = v;
                if (u.Dist > 5) near = v;
            }
            Assert.AreEqual(World.UnitSpeed, far, 0.02f);
            Assert.AreEqual(World.UnitSpeed * (owner == 2 ? World.SlowFactor : 1f), near, 0.02f);
        }
    }

    [Test] public void LanesStayOrderedAndSpacedWhenSpeedsDiffer()
    {
        // Rushing barracks and cavalry pour into a slow field, so faster soldiers keep catching slower ones.
        foreach (var kind in new[] { TowerKind.Barracks, TowerKind.Stable })
        {
            var w = Make(new TowerDef(0, -5, 1, 60, kind), new TowerDef(0, 5, 2, 60), new TowerDef(1.5f, 0, 2, 60, TowerKind.Mage));
            w.TryLink(1, w.Towers[0], w.Towers[1]); int seen = 0;
            for (int i = 0; i < 60 * 80; i++)
            {
                w.TryRush(); w.Step(1 / 60f); var lane = Lane(w, 0, 1); seen = System.Math.Max(seen, lane.Count);
                for (int k = 1; k < lane.Count; k++)
                    Assert.GreaterOrEqual(lane[k - 1].Dist - lane[k].Dist, World.GapOf(lane[k].Kind) - 0.001f);
            }
            Assert.Greater(seen, 4);
        }
    }

    [Test] public void FasterSoldiersFightEnemiesTheyCatchFromBehind()
    {
        var w = Make(new TowerDef(0, -5, 1, 9, TowerKind.Stable), new TowerDef(0, 5, 0, 60), new TowerDef(3, 5, 2, 9));
        w.TryLink(1, w.Towers[0], w.Towers[1]);
        while (Lane(w, 0, 1).Count < 2) w.Step(1 / 60f);
        // As if the stable had changed hands: the leader now belongs to the enemy and wades through a slow field.
        var lane = Lane(w, 0, 1); lane[0].Owner = 2; lane[0].Kind = UnitKind.Swordsman; var chaser = lane[1]; lane[0].Dist = chaser.Dist + 2; int owner = chaser.Owner;
        while (!w.Events.Any(e => e.Type == EventType.Clash) && w.Time < 10) w.Step(1 / 60f);
        var clash = w.Events.First(e => e.Type == EventType.Clash);
        Assert.AreEqual(owner, clash.Owner); Assert.AreEqual(2, clash.PrevOwner); Assert.IsTrue(clash.Died && clash.PrevDied);
    }

    [Test] public void CannonWoundsAKnightBeforeKillingIt()
    {
        var w = Make(new TowerDef(0, -5, 1, 9, TowerKind.Fortress), new TowerDef(0, 5, 2, 60), new TowerDef(1, 0, 2, 9, TowerKind.Cannon), new TowerDef(-1, 0, 2, 9, TowerKind.Cannon));
        w.TryLink(1, w.Towers[0], w.Towers[1]); Run(w, 20);
        var shots = w.Events.Where(e => e.Type == EventType.CannonShot).ToList();
        Assert.IsFalse(shots[0].PrevDied); Assert.IsTrue(shots.Any(e => e.PrevDied));
    }

    [Test] public void NewTowersArriveGradually()
    {
        for (int n = 1; n <= Trials.LastLevel; n++)
        {
            var kinds = Levels.Get(n).Towers.Select(t => t.Kind).ToList();
            if (n < Levels.StableFrom) Assert.IsFalse(kinds.Contains(TowerKind.Stable), n + " has a stable");
            if (n < Levels.MageFrom) Assert.IsFalse(kinds.Contains(TowerKind.Mage), n + " has a mage tower");
        }
        Assert.IsTrue(Levels.Get(Levels.StableFrom).Towers.Any(t => t.Kind == TowerKind.Stable));
        Assert.IsTrue(Levels.Get(Levels.MageFrom).Towers.Any(t => t.Kind == TowerKind.Mage));
    }

    [Test] public void TiersFollowTroopCounts()
    {
        foreach (var (units, tier) in new[] { (0f, 1), (9.9f, 1), (10f, 2), (29.9f, 2), (30f, 3), (59.9f, 3), (60f, 4) })
            Assert.AreEqual(tier, World.TierFor(units));
    }

    [Test] public void SameSeedReplaysIdentically()
    {
        Assert.AreEqual(Trials.Play(Levels.Get(12), 4), Trials.Play(Levels.Get(12), 4));
    }

    // ---- Tiers ----

    [Test] public void TowersKeepTheirTierUntilTwoTroopsBelowTheThreshold()
    {
        foreach (var (at, tier) in new[] { (10f, 2), (30f, 3), (60f, 4) })
        {
            Assert.AreEqual(tier, World.TierFor(at - 0.1f, tier)); Assert.AreEqual(tier, World.TierFor(at - 2f, tier));
            Assert.AreEqual(tier - 1, World.TierFor(at - 2.1f, tier)); Assert.AreEqual(tier - 1, World.TierFor(at - 0.1f, tier - 1));
        }
        Assert.AreEqual(1, World.TierFor(1, 4));
    }

    [Test] public void HoveringAtAThresholdNeitherFlickersNorDropsCharges()
    {
        // One lane feeds the tower and an equal one drains it, so it hovers around ten troops.
        var w = Make(new TowerDef(0, 0, 1, 10), new TowerDef(3, 0, 0, 60), new TowerDef(-3, 0, 0, 60), new TowerDef(0, 4, 2, 5), new TowerDef(0, -4, 1, 5));
        w.TryLink(1, w.Towers[0], w.Towers[1]); w.TryLink(1, w.Towers[0], w.Towers[2]);
        w.TryLink(2, w.Towers[3], w.Towers[0]); Run(w, 0.4f); w.TryLink(1, w.Towers[4], w.Towers[0]);
        float low = 99; for (int i = 0; i < 60 * 30; i++) { w.Step(1 / 60f); low = System.Math.Min(low, w.Towers[0].Units); }
        Assert.Less(low, 10); Assert.AreEqual(2, w.Towers[0].Links.Count); Assert.AreEqual(2, w.Towers[0].Tier);
        Assert.IsFalse(w.Events.Any(e => e.Tower == 0 && (e.Type == EventType.LevelUp || e.Type == EventType.LevelDown || e.Type == EventType.LinkCut)));
    }

    [Test] public void ChargesDroppedByAShrinkingTowerAreAnnounced()
    {
        var w = Make(new TowerDef(0, 0, 1, 10), new TowerDef(3, 0, 0, 50), new TowerDef(-3, 0, 0, 50), new TowerDef(0, 4, 2, 20));
        w.TryLink(1, w.Towers[0], w.Towers[1]); w.TryLink(1, w.Towers[0], w.Towers[2]); w.TryLink(2, w.Towers[3], w.Towers[0]);
        while (w.Towers[0].Units >= 8) { Assert.AreEqual(2, w.Towers[0].Links.Count); w.Step(1 / 60f); }
        Assert.AreEqual(1, w.Events.Count(e => e.Type == EventType.LinkCut && e.Owner == 1)); Assert.AreEqual(1, w.Towers[0].Links.Count);
    }

    // ---- Buildings ----

    [Test] public void BarracksTrainFasterOnlyWhenCharging()
    {
        World a = Duel(TowerKind.Barracks), b = Duel(TowerKind.Normal);
        Assert.AreEqual(b.RateOf(b.Towers[0], false), a.RateOf(a.Towers[0], false), 0.001f);
        Assert.AreEqual(World.BarracksRate, a.RateOf(a.Towers[0]) / b.RateOf(b.Towers[0]), 0.001f);
    }

    [Test] public void FortressTakesHalfDamageOnceOwned()
    {
        float Lost(TowerKind kind, int owner)
        {
            var w = Make(new TowerDef(0, -4, 1, 5), new TowerDef(0, 0, owner, 20, kind), new TowerDef(3, 4, 2, 60));
            // A busy tower does not grow by itself.
            if (owner == 2) w.TryLink(2, w.Towers[1], w.Towers[2]);
            w.TryLink(1, w.Towers[0], w.Towers[1]);
            while (w.Events.Count(e => e.Type == EventType.Arrive && e.Tower == 1) < 6) w.Step(1 / 60f);
            return 20 - w.Towers[1].Units;
        }
        Assert.AreEqual(3, Lost(TowerKind.Fortress, 2), 0.01f); Assert.AreEqual(6, Lost(TowerKind.Normal, 2), 0.01f);
        Assert.AreEqual(6, Lost(TowerKind.Fortress, 0), 0.01f);
    }

    [Test] public void CannonsShootOnlyWithinRange()
    {
        foreach (float gap in new[] { World.CannonRange - 0.2f, World.CannonRange + 0.2f })
        {
            var w = Make(new TowerDef(-3, -5, 1, 9), new TowerDef(-3, 5, 2, 60), new TowerDef(-3 + gap, 0, 2, 9, TowerKind.Cannon));
            w.TryLink(1, w.Towers[0], w.Towers[1]); Run(w, 12);
            var shots = w.Events.Where(e => e.Type == EventType.CannonShot).ToList();
            Assert.AreEqual(gap < World.CannonRange, shots.Count > 0);
            foreach (var s in shots) Assert.LessOrEqual(V2.Dist(s.Pos, w.Towers[2].Pos), World.CannonRange);
        }
    }

    [Test] public void MagesSlowTrainingOfHostileTowersNearby()
    {
        float Grown(int mage, float x)
        {
            var w = Make(new TowerDef(0, 0, 1, 10), new TowerDef(x, 0, mage, 5, TowerKind.Mage), new TowerDef(-3, 5, 2, 5)); Run(w, 5);
            return w.Towers[0].Units - 10;
        }
        float free = Grown(1, 2.5f);
        Assert.AreEqual(free * World.ChillFactor, Grown(2, 2.5f), 0.1f); Assert.AreEqual(free, Grown(2, World.SlowRange + 0.1f), 0.01f); Assert.AreEqual(free, Grown(0, 2.5f), 0.01f);
    }

    /// <summary>Mirrored maps between equal bots, one of which has the special building. Run it after any change to the rules.</summary>
    [Test] public void BuildingsAreWorthTakingButNeverDominate()
    {
        var bad = new List<string>(); var lines = new List<string>();
        for (var k = TowerKind.Normal; k <= TowerKind.Mage; k++)
        {
            float home = Trials.WinShare(k, 400, true), field = Trials.WinShare(k, 400, false), both = (home + field) / 2;
            lines.Add($"{k}: {both:P1} (as the home {home:P1}, as the first tower taken {field:P1})");
            if (k == TowerKind.Normal ? System.Math.Abs(both - 0.5f) > 0.001f : both < 0.55f || both > 0.65f) bad.Add(lines.Last());
        }
        System.IO.File.WriteAllLines("Logs/balance.txt", lines);
        Assert.IsEmpty(bad);
    }

    // ---- Endings ----

    [Test] public void LosingEveryTowerLosesTheBattle()
    {
        var w = Make(new TowerDef(0, -3, 1, 3), new TowerDef(-2, 2, 2, 30), new TowerDef(2, 2, 2, 30));
        w.TryLink(2, w.Towers[1], w.Towers[0]); w.TryLink(2, w.Towers[2], w.Towers[0]); Run(w, 40);
        Assert.AreEqual(2, w.Winner); Assert.IsFalse(w.TryLink(1, w.Towers[0], w.Towers[1]));
    }

    [Test] public void SoldiersOnTheRoadKeepTheBattleOpen()
    {
        var w = Make(new TowerDef(-3, -5, 1, 1), new TowerDef(3, 5, 0, 0), new TowerDef(-3, -2, 2, 30));
        w.TryLink(1, w.Towers[0], w.Towers[1]); w.TryLink(2, w.Towers[2], w.Towers[0]);
        while (w.Towers[0].Owner == 1) w.Step(1 / 60f);
        Assert.IsFalse(w.Towers.Any(t => t.Owner == 1)); Assert.AreEqual(0, w.Winner);
        while (w.Winner == 0 && w.Towers[1].Owner == 0) w.Step(1 / 60f);
        Assert.AreEqual(1, w.Towers[1].Owner, "the last soldiers took a new home"); Assert.AreEqual(0, w.Winner);
    }

    [Test] public void EnemiesCombineToTakeAFullIdleTower()
    {
        var d = new LevelDef { Enemies = 1, EnemyThink = 1f };
        d.Towers.AddRange(new[] { new TowerDef(0, -4, 1, 60), new TowerDef(-3, 1, 2, 60), new TowerDef(3, 1, 2, 60), new TowerDef(0, 3, 2, 60) });
        var w = new World(d); int most = 0;
        while (w.Winner == 0 && w.Time < 150) { w.Step(1 / 30f); most = System.Math.Max(most, w.Towers.Count(t => World.FindLink(t, w.Towers[0]) != null)); }
        Assert.AreEqual(2, w.Winner); Assert.GreaterOrEqual(most, 3);
    }

    [Test] public void DoingNothingLosesEveryLevel()
    {
        var bad = new List<string>();
        Parallel.For(1, Trials.LastLevel + 1, Trials.Cores, n =>
        {
            for (int s = 1; s <= 5; s++)
            {
                var w = new World(Levels.Get(n), default, s); while (w.Winner == 0 && w.Time < 300) { w.Step(1 / 30f); w.Events.Clear(); }
                // New players get time to find their feet.
                if (w.Winner != 2 || n <= 10 && w.Time < 60) lock (bad) bad.Add($"level {n} seed {s}: winner {w.Winner} after {w.Time:0}s");
            }
        });
        Assert.IsEmpty(bad);
    }

    [Test] public void AFinalPushSpeedsUpOnlyTheLeadersCharges()
    {
        var w = Make(new TowerDef(0, -4, 1, 60), new TowerDef(0, 4, 2, 5)); float mine = w.RateOf(w.Towers[0]), growth = w.RateOf(w.Towers[0], false), theirs = w.RateOf(w.Towers[1]);
        // Busy towers do not grow, so the lead stays as it is.
        w.TryLink(2, w.Towers[1], w.Towers[0]);
        Run(w, 5); Assert.AreEqual(0, w.Push); Run(w, 5);
        Assert.Greater(w.Push, 0); Assert.IsTrue(w.PlayerLeads); Assert.AreEqual(1, w.Events.Count(e => e.Type == EventType.FinalPush && e.Owner == 1));
        Assert.Greater(w.RateOf(w.Towers[0]), mine); Assert.AreEqual(growth, w.RateOf(w.Towers[0], false)); Assert.AreEqual(theirs, w.RateOf(w.Towers[1]), 0.001f);
    }

    // ---- Levels ----

    [Test] public void TowersKeepTheirDistance()
    {
        for (int n = 1; n <= Trials.LastLevel; n++)
        {
            var t = Levels.Get(n).Towers;
            for (int i = 0; i < t.Count; i++) for (int j = 0; j < i; j++) Assert.GreaterOrEqual(V2.Dist(t[i].Pos, t[j].Pos), Levels.Spacing - 0.001f, "level " + n);
        }
    }

    /// <summary>A bot without upgrades must win most battles on every shipped level.</summary>
    [Test] public void EveryLevelIsWinnable()
    {
        var bad = new List<string>();
        Parallel.For(1, Trials.LastLevel + 1, Trials.Cores, n =>
        {
            var def = Levels.Get(n); int wins = Enumerable.Range(20, 8).Count(s => Trials.Play(def, s) > 0);
            if (wins < 5) lock (bad) bad.Add($"{n}: {wins}/8");
        });
        Assert.IsEmpty(bad);
    }

    [Test] public void DifficultyRisesSteadilyWithBreathersAndBosses()
    {
        var r = new Trials.Report[Trials.LastLevel + 1]; Parallel.For(1, r.Length, Trials.Cores, n => r[n] = Trials.Measure(Levels.Get(n), 20));
        System.IO.File.WriteAllLines("Logs/levels.txt", r.Select((x, n) => $"{n}: wins {x.QuickWins:P0}/{x.CasualWins:P0}/{x.SlowWins:P0}, {x.QuickTime:0}s and {x.CasualTime:0}s, ease {x.Ease:0.00}").Skip(1));
        float Ease(System.Func<int, bool> which) => Enumerable.Range(1, Trials.LastLevel).Where(which).Average(n => r[n].Ease);
        for (int ten = 1; ten < 10; ten++) Assert.Less(Ease(n => (n - 1) / 10 == ten), Ease(n => (n - 1) / 10 == ten - 1) + 0.02f, "levels from " + (ten * 10 + 1));
        Assert.Less(Ease(n => n % 10 == 0), Ease(n => n % 10 == 9) - 0.03f, "bosses are harder"); Assert.Greater(Ease(n => n > 10 && n % 5 == 1), Ease(n => n > 10 && n % 5 == 4) + 0.03f, "breathers are easier");
        for (int n = 4; n <= Trials.LastLevel; n++) Assert.That(r[n].CasualTime, Is.InRange(20f, 105f), "seconds a casual player needs for level " + n);
    }
}
