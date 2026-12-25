using System;
using UnityEditor;
using UnityEditor.Build.Reporting;

namespace TowerWar.EditorTools
{
    /// <summary>Exports the Xcode projects. Run with -executeMethod or from the Keepfall menu.</summary>
    public static class IosBuild
    {
        [MenuItem("Keepfall/Export iPhone Project")]
        public static void Device() => Export(iOSSdkVersion.DeviceSDK, "Builds/iOS");

        [MenuItem("Keepfall/Export iOS Simulator Project")]
        public static void Simulator() => Export(iOSSdkVersion.SimulatorSDK, "Builds/iOS-Simulator");

        static void Export(iOSSdkVersion sdk, string path)
        {
            var before = PlayerSettings.iOS.sdkVersion; var arch = PlayerSettings.iOS.simulatorSdkArchitecture;
            try
            {
                PlayerSettings.iOS.sdkVersion = sdk;
                PlayerSettings.iOS.simulatorSdkArchitecture = AppleMobileArchitectureSimulator.ARM64;
                var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
                {
                    scenes = new[] { "Assets/Scenes/Main.unity" }, target = BuildTarget.iOS, locationPathName = path
                });
                if (report.summary.result != BuildResult.Succeeded) throw new InvalidOperationException("iOS export failed");
            }
            finally
            {
                PlayerSettings.iOS.sdkVersion = before; PlayerSettings.iOS.simulatorSdkArchitecture = arch;
                AssetDatabase.SaveAssets();
            }
        }
    }
}
