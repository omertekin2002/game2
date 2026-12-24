using System;
using System.Collections.Generic;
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
        public bool Sound = true;
        public int[] Upgrades = new int[4];
        public List<int> Stars = new List<int>();
    }

    public static class Save
    {
        const string Key = "keepfall.save";
        public const int MaxUpgrade = 10;
        static SaveData data;
        public static SaveData Data => data ??= Load();

        static SaveData Load()
        {
            try { return JsonUtility.FromJson<SaveData>(PlayerPrefs.GetString(Key, "")) ?? new SaveData(); }
            catch (ArgumentException) { return new SaveData(); }
        }

        public static void Write() { PlayerPrefs.SetString(Key, JsonUtility.ToJson(Data)); PlayerPrefs.Save(); }
        public static void UseTemporary(SaveData d) => data = d;

        public static int Level(Upgrade u) => Data.Upgrades[(int)u];
        public static int Cost(Upgrade u) => 50 + Level(u) * 45 + Level(u) * Level(u) * 12;
        public static bool Buy(Upgrade u)
        {
            if (Level(u) >= MaxUpgrade || Data.Coins < Cost(u)) return false;
            Data.Coins -= Cost(u); Data.Upgrades[(int)u]++; Write(); return true;
        }

        public static PlayerPerks Perks => new PlayerPerks { BonusUnits = Level(Upgrade.Garrison) * 2, RateBonus = Level(Upgrade.Training) * 0.03f, RushBonus = Level(Upgrade.Rush) * 0.1f };

        public static int StarsFor(int level) => level - 1 < Data.Stars.Count ? Data.Stars[level - 1] : 0;

        /// <summary>Records a win and returns the coins earned.</summary>
        public static int Win(int level, int stars)
        {
            while (Data.Stars.Count < level) Data.Stars.Add(0);
            bool replay = Data.Stars[level - 1] > 0;
            Data.Stars[level - 1] = Mathf.Max(Data.Stars[level - 1], stars);
            Data.Unlocked = Mathf.Max(Data.Unlocked, level + 1);
            Data.Streak++;
            float coins = (20 + Mathf.Min(level, 60)) * (0.7f + 0.3f * stars) * (1 + 0.1f * Mathf.Min(Data.Streak - 1, 5)) * (1 + 0.1f * Level(Upgrade.Treasury));
            int earned = Mathf.RoundToInt(replay ? coins * 0.4f : coins);
            Data.Coins += earned; Write();
            return earned;
        }

        public static int Lose() { Data.Streak = 0; Data.Coins += 8; Write(); return 8; }

        static string Today => DateTime.Now.ToString("yyyy-MM-dd", System.Globalization.CultureInfo.InvariantCulture);
        public static bool GiftReady => Data.GiftDate != Today;
        public static int GiftAmount => 60 + Data.GiftDay % 7 * 25;
        public static int ClaimGift() { int g = GiftAmount; Data.GiftDate = Today; Data.GiftDay++; Data.Coins += g; Write(); return g; }
    }
}
