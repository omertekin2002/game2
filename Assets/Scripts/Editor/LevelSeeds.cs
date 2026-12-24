using System.IO;
using System.Threading.Tasks;
using TowerWar.Sim;
using UnityEditor;
using UnityEngine;

namespace TowerWar.EditorTools
{
    /// <summary>Picks a layout for each level by playing candidates with a bot at the player's controls.</summary>
    public static class LevelSeeds
    {
        public const int Last = 100;
        public static readonly ParallelOptions Cores = new ParallelOptions { MaxDegreeOfParallelism = System.Math.Max(1, System.Environment.ProcessorCount - 2) };

        /// <summary>Returns the finishing time, or -1 when the bot lost or ran out of time.</summary>
        public static float Play(LevelDef def, int seed, float limit = 200f)
        {
            var w = new World(def, default, seed); var bot = new Commander(w, World.Player, 0.8f, seed * 17 + 3);
            while (w.Winner == 0 && w.Time < limit) { bot.Tick(1 / 30f); w.TryRush(); w.Step(1 / 30f); w.Events.Clear(); }
            return w.Winner == World.Player ? w.Time : -1f;
        }

        static string Fill(string text, string marker, int[] values)
        {
            int a = text.IndexOf(marker) + marker.Length, b = text.IndexOf("};", a);
            return text.Substring(0, a) + " " + string.Join(", ", values) + " " + text.Substring(b);
        }

        [MenuItem("Keepfall/Rebuild Level Seeds")]
        public static void Rebuild()
        {
            var salts = new int[Last - 3]; var pars = new int[salts.Length]; var notes = new string[salts.Length];
            Parallel.For(0, salts.Length, Cores, i =>
            {
                int level = i + 4, best = 0, bestWins = -1; float bestTime = 0;
                for (int salt = 0; salt < 24; salt++)
                {
                    var def = Levels.Generate(level, salt); int wins = 0; float time = 0;
                    for (int s = 0; s < 6; s++) { float t = Play(def, s + 1); if (t > 0) { wins++; time += t; } }
                    if (wins > 0) time /= wins;
                    if (time < 18) continue;
                    if (wins > bestWins) { bestWins = wins; best = salt; bestTime = time; }
                    if (wins >= 5) break;
                }
                salts[i] = best; pars[i] = (int)System.Math.Ceiling(bestTime * 1.3f); notes[i] = $"{level}: salt {best}, bot wins {bestWins}/6, {bestTime:0}s";
            });
            string file = "Assets/Scripts/Sim/LevelSalts.cs", text = File.ReadAllText(file);
            File.WriteAllText(file, Fill(Fill(text, "Salts = {", salts), "Pars = {", pars));
            Debug.Log("[seeds]\n" + string.Join("\n", notes));
            AssetDatabase.Refresh();
        }
    }
}
