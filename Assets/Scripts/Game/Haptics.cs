#if UNITY_IOS && !UNITY_EDITOR
using System.Runtime.InteropServices;
#endif

namespace TowerWar.Game
{
    /// <summary>Taps from the iPhone's haptic engine; silent on every other platform.</summary>
    public static class Haptics
    {
#if UNITY_IOS && !UNITY_EDITOR
        [DllImport("__Internal")] static extern void KeepfallHapticsPrepare();
        [DllImport("__Internal")] static extern void KeepfallHaptic(int kind);
#else
        static void KeepfallHapticsPrepare() { }
        static void KeepfallHaptic(int kind) { }
#endif
        /// <summary>Wakes the engine early, so the first tap is not late.</summary>
        public static void Prepare() { if (Save.Data.Haptics) KeepfallHapticsPrepare(); }

        public static void Light() => Play(0);
        public static void Medium() => Play(1);
        public static void Heavy() => Play(2);
        public static void Success() => Play(3);

        static void Play(int kind) { if (Save.Data.Haptics) KeepfallHaptic(kind); }
    }
}
