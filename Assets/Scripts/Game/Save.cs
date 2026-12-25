using System;
using System.Collections.Generic;
using System.IO;
using TowerWar.Sim;
using UnityEngine;

namespace TowerWar.Game
{
    public enum Upgrade { Garrison, Training, Rush, Treasury }

    [Serializable]
    public class SaveData
    {
        public int Unlocked = 1, Coins, Streak, GiftDay;
        public string GiftDate = "";
        public bool Sound = true, Haptics = true;
        public int[] Upgrades = new int[4];
        /// <summary>One bit per TowerKind that has been introduced.</summary>
        public int Seen;
        public List<int> Stars = new List<int>();
        /// <summary>Counts the writes, so that the newer of two copies is known.</summary>
        public int Saves;
    }

    /// <summary>The star rule. Everything compares and shows whole seconds, rounded up, so a clock never contradicts the stars.</summary>
    public static class Rating
    {
        public static int Seconds(float time) => Mathf.CeilToInt(time - 0.001f);
        /// <summary>The last second in which this many stars are still won; one star has no limit.</summary>
        public static int Limit(int stars, float par) => stars >= 3 ? Seconds(par) : stars == 2 ? Seconds(par * 1.6f) : int.MaxValue;
        public static int Stars(float time, float par) { int s = Seconds(time); return s <= Limit(3, par) ? 3 : s <= Limit(2, par) ? 2 : 1; }
        public static string Clock(int seconds) => seconds / 60 + ":" + (seconds % 60).ToString("00");
    }

    /// <summary>What one battle brought. It is saved the moment the battle is decided, before the result shows.</summary>
    public struct Reward
    {
        public bool Won, Replay; public int Stars, Seconds;
        /// <summary>All coins earned, and how many of them pay for stars that were missing before.</summary>
        public int Coins, StarCoins;
        /// <summary>The streak bonus paid in percent, the streak now, and the one that a defeat ended.</summary>
        public int Bonus, Streak, Lost;
    }

    public static class Save
    {
        const string Key = "keepfall.save";
        public const int MaxUpgrade = 10;
        static SaveData data; static bool temporary;
        public static SaveData Data => data ??= Load();

        // The editor keeps statics between plays, so a test's temporary data must not outlive its session.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void Reset() { data = null; temporary = false; }

        // ---- Two copies, one in the preferences and one in a file, so that damage to either loses nothing ----

        static string Backup => Path.Combine(Application.persistentDataPath, Key);

        static SaveData Load()
        {
            string main = PlayerPrefs.GetString(Key, ""), copy = "";
            try { if (File.Exists(Backup)) copy = File.ReadAllText(Backup); } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { Debug.LogWarning(e.Message); }
            var d = Read(main, copy);
            if (d != null) return d;
            // Both are unreadable: keep the remains for support instead of overwriting them.
            if (main != "") PlayerPrefs.SetString(Key + ".broken", main);
            return new SaveData();
        }

        /// <summary>The newer readable copy with impossible values repaired, or null when neither can be read.</summary>
        public static SaveData Read(string main, string copy)
        {
            SaveData a = Parse(main), b = Parse(copy);
            return a == null || b != null && b.Saves > a.Saves ? b : a;
        }

        static SaveData Parse(string json)
        {
            if (string.IsNullOrWhiteSpace(json)) return null;
            SaveData d; try { d = JsonUtility.FromJson<SaveData>(json); } catch (ArgumentException) { return null; }
            if (d == null) return null;
            d.Upgrades ??= new int[4]; if (d.Upgrades.Length != 4) Array.Resize(ref d.Upgrades, 4);
            for (int i = 0; i < d.Upgrades.Length; i++) d.Upgrades[i] = Mathf.Clamp(d.Upgrades[i], 0, MaxUpgrade);
            d.Stars ??= new List<int>(); d.GiftDate ??= ""; d.Unlocked = Mathf.Max(1, d.Unlocked);
            for (int i = 0; i < d.Stars.Count; i++)
            {
                d.Stars[i] = Mathf.Clamp(d.Stars[i], 0, 3);
                if (d.Stars[i] > 0) d.Unlocked = Mathf.Max(d.Unlocked, i + 2);
            }
            d.Coins = Mathf.Max(0, d.Coins); d.Streak = Mathf.Max(0, d.Streak); d.GiftDay = Mathf.Max(0, d.GiftDay); return d;
        }

        public static void Write()
        {
            if (temporary) return;
            Data.Saves++; string json = JsonUtility.ToJson(Data);
            PlayerPrefs.SetString(Key, json); PlayerPrefs.Save();
            try { File.WriteAllText(Backup + ".new", json); File.Delete(Backup); File.Move(Backup + ".new", Backup); }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { Debug.LogWarning(e.Message); }
        }

        /// <summary>For tests: plays with this data and never touches the real save.</summary>
        public static void UseTemporary(SaveData d) { data = d; temporary = true; }

        public static int Level(Upgrade u) => Data.Upgrades[(int)u];
        public static int Cost(Upgrade u) => 50 + Level(u) * 45 + Level(u) * Level(u) * 12;
        public static bool Buy(Upgrade u)
        {
            if (Level(u) >= MaxUpgrade || Data.Coins < Cost(u)) return false;
            Data.Coins -= Cost(u); Data.Upgrades[(int)u]++; Write(); return true;
        }

        public static PlayerPerks Perks => new PlayerPerks { BonusUnits = Level(Upgrade.Garrison) * 2, RateBonus = Level(Upgrade.Training) * 0.03f, RushBonus = Level(Upgrade.Rush) * 0.1f };

        public static int StarsFor(int level) => level - 1 < Data.Stars.Count ? Data.Stars[level - 1] : 0;

        /// <summary>Whether the player has won a battle yet. Until then the menu offers nothing but the battle.</summary>
        public static bool Started => Data.Unlocked > 1;

        /// <summary>Extra coins in percent that the next win pays for the wins in a row before it.</summary>
        public static int StreakBonus => 10 * Mathf.Clamp(Data.Streak, 0, 5);
        /// <summary>A battle that has run this many seconds counts: leaving it ends the streak as a defeat would.</summary>
        public const int FreeSeconds = 10;

        /// <summary>The upgrade to aim for next, or null when everything is at its maximum.</summary>
        public static Upgrade? Cheapest
        {
            get
            {
                Upgrade? best = null;
                for (var u = Upgrade.Garrison; u <= Upgrade.Treasury; u++)
                    if (Level(u) < MaxUpgrade && (best == null || Cost(u) < Cost(best.Value))) best = u;
                return best;
            }
        }

        public static bool HasSeen(TowerWar.Sim.TowerKind kind) => (Data.Seen & 1 << (int)kind) != 0;
        public static void See(TowerWar.Sim.TowerKind kind) { Data.Seen |= 1 << (int)kind; Write(); }

        /// <summary>Records a decided battle at once. A replay pays 40%, and stars that were missing before pay in full on top.</summary>
        public static Reward Finish(int level, bool won, float time, float par)
        {
            var r = new Reward { Won = won, Seconds = Rating.Seconds(time) };
            if (!won) { r.Lost = Data.Streak; r.Coins = 8; Data.Streak = 0; Data.Coins += r.Coins; Write(); return r; }
            int had = StarsFor(level); r.Stars = Rating.Stars(time, par); r.Replay = had > 0; r.Bonus = StreakBonus;
            float Pay(int stars) => (20 + Mathf.Min(level, 60)) * (0.7f + 0.3f * stars) * (1 + 0.01f * r.Bonus) * (1 + 0.1f * Level(Upgrade.Treasury));
            if (r.Replay && r.Stars > had) r.StarCoins = Mathf.RoundToInt(Pay(r.Stars) - Pay(had));
            r.Coins = Mathf.RoundToInt(Pay(r.Stars) * (r.Replay ? 0.4f : 1)) + r.StarCoins;
            while (Data.Stars.Count < level) Data.Stars.Add(0);
            Data.Stars[level - 1] = Mathf.Max(had, r.Stars); Data.Unlocked = Mathf.Max(Data.Unlocked, level + 1);
            r.Streak = ++Data.Streak; Data.Coins += r.Coins; Write(); return r;
        }

        /// <summary>Leaves or restarts a running battle and returns the streak this ended.</summary>
        public static int Leave(float time)
        {
            int lost = Data.Streak;
            if (time < FreeSeconds || lost == 0) return 0;
            Data.Streak = 0; Write(); return lost;
        }

        static string Today => DateTime.Now.ToString("yyyy-MM-dd", System.Globalization.CultureInfo.InvariantCulture);
        public static bool GiftReady => Data.GiftDate != Today;
        public static int GiftAmount => 60 + Data.GiftDay % 7 * 25;
        public static int ClaimGift() { int g = GiftAmount; Data.GiftDate = Today; Data.GiftDay++; Data.Coins += g; Write(); return g; }
    }
}
