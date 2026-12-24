using System.IO;
using TowerWar.Game;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace TowerWar.EditorTools
{
    public static class ProjectSetup
    {
        const string ScenePath = "Assets/Scenes/Main.unity";

        [MenuItem("Keepfall/Import Text Essentials")]
        public static void ImportText()
        {
            if (!Directory.Exists("Assets/TextMesh Pro"))
                AssetDatabase.ImportPackage("Packages/com.unity.ugui/Package Resources/TMP Essential Resources.unitypackage", false);
        }

        [MenuItem("Keepfall/Set Up Project")]
        public static void Run()
        {
            PlayerSettings.companyName = "Keepfall"; PlayerSettings.productName = "Keepfall"; PlayerSettings.bundleVersion = "0.1.0";
            foreach (var target in new[] { NamedBuildTarget.iOS, NamedBuildTarget.Android, NamedBuildTarget.Standalone })
                PlayerSettings.SetApplicationIdentifier(target, "com.keepfall.game");
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.Portrait;
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed; PlayerSettings.defaultScreenWidth = 540; PlayerSettings.defaultScreenHeight = 960;
            PlayerSettings.resizableWindow = true; PlayerSettings.runInBackground = true;

            MakeMaterial("Toon", "Keepfall/Toon", true); MakeMaterial("Path", "Keepfall/Path", false);
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            new GameObject("Game").AddComponent<GameApp>();
            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
            AssetDatabase.SaveAssets();
        }

        static void MakeMaterial(string name, string shader, bool instanced)
        {
            string path = "Assets/Resources/" + name + ".mat"; var s = Shader.Find(shader);
            if (s == null) throw new System.InvalidOperationException("Missing shader " + shader);
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            // Referencing the shaders from Resources keeps them, with their instanced variants, in player builds.
            if (m == null) { m = new Material(s); AssetDatabase.CreateAsset(m, path); }
            m.shader = s; m.enableInstancing = instanced; EditorUtility.SetDirty(m);
        }
    }
}
