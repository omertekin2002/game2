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
        public const string IconPath = "Assets/Art/AppIcon.png";
        const string LogoPath = "Assets/Resources/UI/Logo.png";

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

            Brand();
            MakeMaterial("Toon", "Keepfall/Toon", true); MakeMaterial("Path", "Keepfall/Path", false); MakeMaterial("Water", "Keepfall/Water", false);
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            new GameObject("Game").AddComponent<GameApp>();
            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
            AssetDatabase.SaveAssets();
        }

        /// <summary>App icons in every size, and a launch screen with the logo on the brand colour instead of Unity's.</summary>
        [MenuItem("Keepfall/Set Icons and Launch Screen")]
        public static void Brand()
        {
            var icon = AssetDatabase.LoadAssetAtPath<Texture2D>(IconPath); var logo = AssetDatabase.LoadAssetAtPath<Texture2D>(LogoPath);
            if (icon == null || logo == null) throw new System.InvalidOperationException("Missing " + IconPath + " or " + LogoPath);
            foreach (var kind in PlayerSettings.GetSupportedIconKinds(NamedBuildTarget.iOS))
            {
                var icons = PlayerSettings.GetPlatformIcons(NamedBuildTarget.iOS, kind);
                foreach (var i in icons) i.SetTexture(icon);
                PlayerSettings.SetPlatformIcons(NamedBuildTarget.iOS, kind, icons);
            }
            // Desktop has a plain list of sizes instead of icon kinds.
            var sizes = new Texture2D[PlayerSettings.GetIconSizes(NamedBuildTarget.Standalone, IconKind.Application).Length]; System.Array.Fill(sizes, icon);
            PlayerSettings.SetIcons(NamedBuildTarget.Standalone, sizes, IconKind.Application);
            PlayerSettings.SplashScreen.show = false; PlayerSettings.SplashScreen.showUnityLogo = false; PlayerSettings.SplashScreen.backgroundColor = Ui.Brand;

            PlayerSettings.iOS.SetiPhoneLaunchScreenType(iOSLaunchScreenType.ImageAndBackgroundRelative);
            PlayerSettings.iOS.SetiPadLaunchScreenType(iOSLaunchScreenType.ImageAndBackgroundRelative);
            PlayerSettings.iOS.SetLaunchScreenImage(logo, iOSLaunchScreenImageType.iPhonePortraitImage);
            PlayerSettings.iOS.SetLaunchScreenImage(logo, iOSLaunchScreenImageType.iPhoneLandscapeImage);
            PlayerSettings.iOS.SetLaunchScreenImage(logo, iOSLaunchScreenImageType.iPadImage);
            // Unity has no scripting call for the launch screen's colour and size.
            var settings = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset")[0]);
            foreach (var device in new[] { "iOSLaunchScreen", "iOSLaunchScreeniPad" })
            {
                settings.FindProperty(device + "BackgroundColor").colorValue = Ui.Brand;
                settings.FindProperty(device + "FillPct").floatValue = device.EndsWith("Pad") ? 55 : 80;
            }
            settings.ApplyModifiedPropertiesWithoutUndo(); AssetDatabase.SaveAssets();
        }

        public static void MakeMaterial(string name, string shader, bool instanced)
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
