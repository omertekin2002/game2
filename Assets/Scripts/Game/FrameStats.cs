using Unity.Profiling;
using UnityEngine;

namespace TowerWar.Game
{
    /// <summary>Added in the editor and development builds only: logs draw work, frame time and garbage every ten seconds of battle.</summary>
    public class FrameStats : MonoBehaviour
    {
        const float Interval = 10f;
        static readonly (ProfilerCategory, string, string)[] Sources =
        {
            (ProfilerCategory.Render, "Draw Calls Count", "draws"),
            (ProfilerCategory.Render, "SetPass Calls Count", "setpass"), (ProfilerCategory.Render, "Triangles Count", "tris"),
            (ProfilerCategory.Memory, "GC Allocated In Frame", "gc bytes")
        };

        /// <summary>The latest report, for tools that read it without the console.</summary>
        public static string Last { get; private set; } = "";

        readonly ProfilerRecorder[] recorders = new ProfilerRecorder[Sources.Length];
        readonly double[] sum = new double[Sources.Length]; readonly long[] max = new long[Sources.Length];
        float time, worst; int frames; Battle seen;

        void OnEnable() { for (int i = 0; i < recorders.Length; i++) recorders[i] = ProfilerRecorder.StartNew(Sources[i].Item1, Sources[i].Item2); }
        void OnDisable() { foreach (var r in recorders) r.Dispose(); }

        void Update()
        {
            var battle = GetComponent<GameApp>().Battle;
            if (battle != seen) { seen = battle; Clear(); return; }
            if (battle == null || battle.Paused || battle.World.Winner != 0) return;
            float dt = Time.unscaledDeltaTime; time += dt; frames++; worst = Mathf.Max(worst, dt);
            for (int i = 0; i < recorders.Length; i++) { long v = recorders[i].LastValue; sum[i] += v; if (v > max[i]) max[i] = v; }
            if (time < Interval) return;
            var s = new System.Text.StringBuilder($"[frame] level {battle.World.Def.Number}, {battle.Soldiers} soldiers, {time * 1000 / frames:0.0} ms average, {worst * 1000:0.0} ms worst");
            for (int i = 0; i < recorders.Length; i++) s.Append($" | {Sources[i].Item3} {sum[i] / frames:0} (max {max[i]})");
            Last = s.ToString(); Debug.Log(Last); Clear();
        }

        void Clear() { time = worst = 0; frames = 0; for (int i = 0; i < max.Length; i++) { sum[i] = 0; max[i] = 0; } }
    }
}
