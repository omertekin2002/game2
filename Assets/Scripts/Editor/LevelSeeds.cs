using System.IO;
using UnityEditor;
using UnityEngine;

namespace TowerWar.EditorTools
{
    /// <summary>Picks a layout for each level by playing candidates with bots at the player's controls.</summary>
    public static class LevelSeeds
    {
        [MenuItem("Keepfall/Rebuild Level Seeds")]
        public static void Rebuild()
        {
            const string file = "Assets/Scripts/Sim/LevelSalts.cs";
            File.WriteAllText(file, Trials.RebuildSeeds(File.ReadAllText(file), out string notes));
            Debug.Log("[seeds]\n" + notes);
            AssetDatabase.Refresh();
        }
    }
}
