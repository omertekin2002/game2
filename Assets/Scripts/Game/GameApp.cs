using System;
using System.Collections;
using TowerWar.Sim;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace TowerWar.Game
{
    /// <summary>Entry point: owns the camera and sound, and moves between the home, battle and result screens.</summary>
    public class GameApp : MonoBehaviour
    {
        public Battle Battle { get; private set; }
        public int Level { get; private set; }
        public Ui Ui { get; private set; }
        public Sfx Sfx { get; private set; }

        Camera cam; HomeScreen home; Hud hud; Reward? reward;
        /// <summary>Whether the curtain is closing for another screen.</summary>
        public bool Moving { get; private set; }

        void Awake()
        {
            Application.targetFrameRate = 60; QualitySettings.vSyncCount = 0;
            Screen.sleepTimeout = SleepTimeout.NeverSleep;
            cam = new GameObject("Camera", typeof(Camera), typeof(AudioListener)).GetComponent<Camera>();
            cam.tag = "MainCamera"; cam.clearFlags = CameraClearFlags.SolidColor; cam.nearClipPlane = 1; cam.farClipPlane = 120;
            cam.GetUniversalAdditionalCameraData().renderPostProcessing = false;
            cam.allowHDR = false;
            var sun = new GameObject("Sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.intensity = 1;
            sun.transform.rotation = Quaternion.Euler(52, -38, 0); sun.shadows = LightShadows.Soft; sun.shadowStrength = 1;
            Sfx = gameObject.AddComponent<Sfx>(); Sfx.Init();
            Ui = Ui.Create(); Haptics.Prepare();
            if (Debug.isDebugBuild) gameObject.AddComponent<FrameStats>();
            // The first launch goes straight into the first battle.
            if (Save.Started) Home(Save.Data.Unlocked); else Play(1);
            StartCoroutine(Open());
        }

        /// <summary>Replaces the battlefield; the interface stays as it is.</summary>
        public void Load(int level)
        {
            Level = level; Time.timeScale = 1;
            if (Battle != null) { Battle.gameObject.SetActive(false); Destroy(Battle.gameObject); }
            Battle = new GameObject("Battle").AddComponent<Battle>();
            Battle.Begin(Levels.Get(level), Save.Perks, cam, Sfx);
        }

        void Reset(int level) { Load(level); Ui.Clear(); home = null; hud = null; }

        public void Home(int level) { Reset(level); Sfx.Music(Track.Menu); home = new HomeScreen(this); }

        public void Play(int level)
        {
            Reset(level); reward = null; Battle.Finished = Result;
            Sfx.Music(Sfx.TrackFor(level, Battle.World.Def.Boss)); hud = new Hud(this);
        }

        void Result(bool won) { Settle(); hud = null; Ui.Clear(); new ResultScreen(this, reward.Value); }

        /// <summary>Saves a decided battle at once, so closing the game during the celebration loses nothing.</summary>
        void Settle()
        {
            var w = Battle.World;
            if (hud != null && reward == null && w.Winner != 0) reward = Save.Finish(Level, w.Winner == World.Player, w.Time, w.Def.ParTime);
        }

        /// <summary>Leaves a running battle for another screen. Once it has really begun this ends the win streak.</summary>
        public void Leave(Action change) => Go(() =>
        {
            int lost = Save.Leave(Battle.World.Time); change();
            if (lost > 1) Ui.Toast("Win streak lost");
        });

        // ---- Moving between screens ----

        /// <summary>A button's click: closes the curtain, changes the screen behind it and opens again.</summary>
        public void Go(Action change) { if (Moving) return; Tap(); StartCoroutine(Travel(change)); }

        public void Tap() { Sfx.Click(); Haptics.Light(); }

        IEnumerator Travel(Action change)
        {
            Moving = true;
            for (float t = 0; t < 1; t += Juice.Delta / 0.16f) { Ui.Curtain(t); yield return null; }
            Ui.Curtain(1); yield return null;
            // Whatever goes wrong, the curtain must open again.
            try { change(); } catch (Exception e) { Debug.LogException(e); }
            Moving = false;
            yield return Open();
        }

        IEnumerator Open()
        {
            // The first frame of a new screen is slow, so it stays behind the curtain.
            Ui.Curtain(1); yield return null; yield return null;
            for (float t = 1; t > 0 && !Moving; t -= Juice.Delta / 0.24f) { Ui.Curtain(t); yield return null; }
            if (!Moving) Ui.Curtain(0);
        }

        void Update() { Settle(); hud?.Tick(); home?.Tick(); }

        // The battle places the camera in its own update, so the home screen's view goes on top of that.
        void LateUpdate() => home?.Frame(cam);

        void OnApplicationPause(bool paused) { if (paused) Suspend(); }
        // Calls and system panels may take the focus only. The editor loses it all the time.
        void OnApplicationFocus(bool focused) { if (!focused && !Application.isEditor) Suspend(); }
        void Suspend() { if (hud == null) return; Settle(); hud.Suspend(); }
    }
}
