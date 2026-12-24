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
        var w = Make(new TowerDef(0, -4, 1, 5), new TowerDef(0, 0, 0, 5), new TowerDef(0, 4, 2, 5)); Run(w, 3);
        Assert.Greater(w.Towers[0].Units, 8); Assert.AreEqual(5, w.Towers[1].Units);
    }

    [Test] public void ChargeCapturesNeutralWithoutDrainingSource()
    {
        var w = Make(new TowerDef(0, -4, 1, 5), new TowerDef(0, 0, 0, 5), new TowerDef(0, 5, 2, 5));
        Assert.IsTrue(w.TryLink(1, w.Towers[0], w.Towers[1])); Run(w, 9);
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
        w.TryLink(1, w.Towers[0], w.Towers[1]); w.TryLink(1, w.Towers[0], w.Towers[2]); w.TryLink(2, w.Towers[3], w.Towers[0]); Run(w, 4);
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
        w.TryLink(1, w.Towers[0], w.Towers[2]); w.TryLink(1, w.Towers[1], w.Towers[2]); Run(w, 20);
        Assert.AreEqual(World.Player, w.Winner);
    }

    [Test] public void SameSeedReplaysIdentically()
    {
        Assert.AreEqual(LevelSeeds.Play(Levels.Get(12), 4), LevelSeeds.Play(Levels.Get(12), 4));
    }

    /// <summary>A bot without upgrades must be able to win every shipped level.</summary>
    [Test] public void EveryLevelIsWinnable()
    {
        var bad = new List<string>(); var lines = new string[LevelSeeds.Last + 1];
        Parallel.For(1, LevelSeeds.Last + 1, LevelSeeds.Cores, n =>
        {
            var def = Levels.Get(n); int wins = 0; float time = 0;
            for (int s = 20; s < 28; s++) { float t = LevelSeeds.Play(def, s); if (t > 0) { wins++; time += t; } }
            lines[n] = $"{n}: {wins}/8 wins, {(wins > 0 ? time / wins : 0):0}s, par {def.ParTime:0}, {def.Towers.Count} towers, {def.Enemies} foes";
            if (wins == 0) lock (bad) bad.Add(lines[n]);
        });
        System.Console.WriteLine(string.Join("\n", lines));
        System.IO.File.WriteAllLines("Logs/levels.txt", lines.Skip(1));
        Assert.IsEmpty(bad);
    }
}
