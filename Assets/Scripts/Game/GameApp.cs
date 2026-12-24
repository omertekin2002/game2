using System.Collections;
using TMPro;
using TowerWar.Sim;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;

namespace TowerWar.Game
{
    /// <summary>Entry point: owns the camera, screens and level flow.</summary>
    public class GameApp : MonoBehaviour
    {
        static readonly Vector2 Mid = new Vector2(0.5f, 0.5f), Top = new Vector2(0.5f, 1), Bottom = new Vector2(0.5f, 0), TopLeft = new Vector2(0, 1), TopRight = new Vector2(1, 1);

        public Battle Battle { get; private set; }
        public int Level { get; private set; }
        Camera cam; Ui ui; Sfx sfx;
        RectTransform[] shares; Image rushFill, rushFace; TextMeshProUGUI rushText; Button rushButton; GameObject pausePanel;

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
            if (GraphicsRenderer is UniversalRenderPipelineAsset urp) { urp.shadowDistance = 60; urp.msaaSampleCount = 4; }
            sfx = gameObject.AddComponent<Sfx>(); sfx.Init();
            ui = Ui.Create();
            Home(Save.Data.Unlocked);
        }

        static UnityEngine.Rendering.RenderPipelineAsset GraphicsRenderer => UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline;

        void Load(int level)
        {
            Level = level; Time.timeScale = 1;
            if (Battle != null) { Battle.gameObject.SetActive(false); Destroy(Battle.gameObject); }
            Battle = new GameObject("Battle").AddComponent<Battle>();
            Battle.Begin(Levels.Get(level), Save.Perks, cam, sfx);
            ui.Clear();
            shares = null; rushFill = null;
        }

        // ---- Home ----

        public void Home(int level)
        {
            Load(level); Battle.Paused = true;
            var root = ui.Safe; var d = Save.Data;
            var shade = Ui.Box(root, new Color(0.08f, 0.12f, 0.30f, 0.6f), Mid, Vector2.zero, new Vector2(4000, 5000), null, true); shade.sprite = null;

            CoinPill(root);
            Ui.Button(root, d.Sound ? "SOUND ON" : "SOUND OFF", 32, d.Sound ? Ui.Blue : Ui.Mute, TopLeft, new Vector2(36, -36), new Vector2(230, 88),
                () => { d.Sound = !d.Sound; Save.Write(); sfx.Refresh(); sfx.Click(); Home(level); });

            Ui.Text(root, "KEEPFALL", 190, Color.white, Top, new Vector2(0, -170), new Vector2(1000, 220), true);
            Ui.Text(root, Art.ThemeFor(level).Name.ToUpperInvariant(), 52, Ui.Gold, Top, new Vector2(0, -375), new Vector2(900, 70), true);

            // Level picker
            var card = Ui.Box(root, Ui.Paper, Mid, new Vector2(0, 260), new Vector2(620, 330)).rectTransform;
            bool boss = level % 10 == 0;
            Ui.Text(card, boss ? "BOSS LEVEL" : "LEVEL", 50, boss ? Ui.Red : Ui.Mute, Top, new Vector2(0, -24), new Vector2(500, 60));
            Ui.Text(card, level.ToString(), 170, Ui.Ink, Mid, new Vector2(0, 5), new Vector2(400, 180));
            for (int i = 0; i < 3; i++)
                Ui.Box(card, i < Save.StarsFor(level) ? Ui.Gold : new Color(0.86f, 0.86f, 0.9f), Bottom, new Vector2((i - 1) * 84, 18), Vector2.one * 74, Ui.Star);
            if (level > 1) Ui.Button(root, "<", 90, Ui.Blue, Mid, new Vector2(-410, 260), new Vector2(130, 150), () => { sfx.Click(); Home(level - 1); });
            if (level < d.Unlocked) Ui.Button(root, ">", 90, Ui.Blue, Mid, new Vector2(410, 260), new Vector2(130, 150), () => { sfx.Click(); Home(level + 1); });

            var play = Ui.Button(root, "PLAY", 110, Ui.Green, Mid, new Vector2(0, -50), new Vector2(620, 190), () => { sfx.Click(); Play(level); });
            StartCoroutine(Breathe(play.transform));

            if (Save.GiftReady)
                Ui.Button(root, "DAILY GIFT  +" + Save.GiftAmount, 50, Ui.Gold, Mid, new Vector2(0, -225), new Vector2(620, 110),
                    () => { int g = Save.ClaimGift(); sfx.Capture(); Home(level); Ui.Toast("+" + g + " coins! See you tomorrow."); });
            else if (d.Streak > 1) Ui.Text(root, "WIN STREAK x" + d.Streak, 54, Ui.Gold, Mid, new Vector2(0, -225), new Vector2(700, 80), true);

            string[] names = { "GARRISON", "TRAINING", "RUSH", "TREASURY" };
            string[] perks = { "+2 starting troops", "+3% production", "+10% rush charge", "+10% coins" };
            for (int i = 0; i < 4; i++)
            {
                var u = (Upgrade)i; int lv = Save.Level(u); bool max = lv >= Save.MaxUpgrade;
                var pos = new Vector2(i % 2 == 0 ? -252 : 252, 290 - i / 2 * 238);
                var b = Ui.Button(root, Ui.Paper, Bottom, pos, new Vector2(480, 218), () => { if (Save.Buy(u)) { sfx.Level(); Home(level); } }, out var face);
                b.interactable = !max && d.Coins >= Save.Cost(u);
                Ui.Text(face, names[i], 46, Ui.Ink, Top, new Vector2(0, -12), new Vector2(430, 54));
                Ui.Text(face, perks[i], 32, Ui.Mute, Top, new Vector2(0, -66), new Vector2(430, 40));
                Ui.Text(face, "LV " + lv, 40, Ui.Blue, new Vector2(0, 0), new Vector2(30, 24), new Vector2(150, 56));
                if (!max) Ui.Coin(face, new Vector2(1, 0), new Vector2(-155, 24), 54);
                Ui.Text(face, max ? "MAX" : Save.Cost(u).ToString(), 44, Ui.Ink, new Vector2(1, 0), new Vector2(-20, 24), new Vector2(130, 56));
            }
        }

        IEnumerator Breathe(Transform t) { while (t != null) { t.localScale = Vector3.one * (1 + 0.025f * Mathf.Sin(Time.unscaledTime * 4)); yield return null; } }

        void CoinPill(Transform root)
        {
            var pill = Ui.Box(root, new Color(0.08f, 0.10f, 0.24f, 0.75f), TopRight, new Vector2(-36, -36), new Vector2(270, 88)).transform;
            Ui.Coin(pill, new Vector2(0, 0.5f), new Vector2(12, 0), 66);
            Ui.Text(pill, Save.Data.Coins.ToString(), 50, Color.white, new Vector2(1, 0.5f), new Vector2(-20, 0), new Vector2(165, 70));
        }

        // ---- Battle HUD ----

        public void Play(int level)
        {
            Load(level); Battle.Finished = Result;
            var root = ui.Safe; var def = Battle.World.Def;
            Ui.Button(root, "II", 54, Ui.Blue, TopLeft, new Vector2(30, -30), new Vector2(110, 110), () => { sfx.Click(); Pause(true); });
            Ui.Text(root, def.Boss ? "BOSS  " + level : "LEVEL " + level, 58, Color.white, Top, new Vector2(0, -24), new Vector2(500, 70), true);
            Ui.Button(root, "RETRY", 34, Ui.Mute, TopRight, new Vector2(-30, -30), new Vector2(150, 110), () => { sfx.Click(); Play(level); });

            var bar = Ui.Box(root, Ui.Ink, Top, new Vector2(0, -102), new Vector2(660, 46)).rectTransform;
            shares = new RectTransform[Art.Teams.Length];
            for (int i = 1; i < shares.Length; i++)
            {
                var s = Ui.Box(bar, Art.Teams[i], new Vector2(0, 0.5f), Vector2.zero, new Vector2(0, 34)); s.sprite = null; shares[i] = s.rectTransform;
            }

            rushButton = Ui.Button(root, Ui.Mute, Bottom, new Vector2(0, 36), new Vector2(520, 150), () => Battle.World.TryRush(), out var face);
            rushFace = face.GetComponent<Image>();
            rushFill = Ui.Box(face, Ui.Gold, new Vector2(0, 0.5f), Vector2.zero, new Vector2(520, 136));
            rushFill.type = Image.Type.Sliced;
            rushText = Ui.Text(face, "RUSH", 64, Color.white, Mid, Vector2.zero, new Vector2(480, 100), true);

            if (def.Hint != null)
            {
                var h = Ui.Box(root, new Color(Ui.Ink.r, Ui.Ink.g, Ui.Ink.b, 0.88f), Bottom, new Vector2(0, 205), new Vector2(960, 84));
                Ui.Text(h.transform, def.Hint, 42, Color.white, Mid, Vector2.zero, new Vector2(910, 70));
                StartCoroutine(Ui.PopIn(h.transform, 0.3f));
            }

            var shade = Ui.Box(root, new Color(0.08f, 0.12f, 0.30f, 0.6f), Mid, Vector2.zero, new Vector2(4000, 5000), null, true); shade.sprite = null;
            pausePanel = shade.gameObject;
            var card = Ui.Box(shade.transform, Ui.Paper, Mid, Vector2.zero, new Vector2(720, 660)).transform;
            Ui.Text(card, "PAUSED", 90, Ui.Ink, Top, new Vector2(0, -40), new Vector2(600, 110));
            Ui.Button(card, "RESUME", 64, Ui.Green, Top, new Vector2(0, -190), new Vector2(560, 130), () => { sfx.Click(); Pause(false); });
            Ui.Button(card, "RESTART", 64, Ui.Blue, Top, new Vector2(0, -340), new Vector2(560, 130), () => { sfx.Click(); Play(level); });
            Ui.Button(card, "HOME", 64, Ui.Mute, Top, new Vector2(0, -490), new Vector2(560, 130), () => { sfx.Click(); Home(level); });
            pausePanel.SetActive(false);
        }

        void Pause(bool on) { if (pausePanel == null) return; Battle.Paused = on; pausePanel.SetActive(on); }

        // The home screen also pauses the battle behind it, so only the HUD reacts to losing focus.
        void OnApplicationPause(bool paused) { if (paused && shares != null && Battle.World.Winner == 0) Pause(true); }

        void Update()
        {
            if (shares == null || Battle == null) return;
            var w = Battle.World; float total = 0; var force = new float[shares.Length];
            for (int i = 1; i < force.Length; i++) total += force[i] = w.Force(i);
            float x = 6;
            for (int i = 1; i < force.Length; i++)
            {
                float width = Mathf.Lerp(shares[i].sizeDelta.x, 648 * force[i] / Mathf.Max(1, total), Time.deltaTime * 10);
                shares[i].anchoredPosition = new Vector2(x, 0); shares[i].sizeDelta = new Vector2(width, 34); x += width;
            }
            bool active = w.RushLeft > 0, ready = !active && w.RushCharge >= 1;
            float fill = active ? w.RushLeft / World.RushDuration : w.RushCharge;
            rushFill.rectTransform.sizeDelta = new Vector2(Mathf.Lerp(88, 520, fill), 136); rushFill.enabled = fill > 0.02f;
            rushFill.color = active ? Ui.Red : Ui.Gold;
            rushButton.interactable = ready;
            rushText.text = active ? "RUSH!" : ready ? "TAP TO RUSH!" : "RUSH";
            rushButton.transform.localScale = Vector3.one * (ready ? 1 + 0.04f * Mathf.Sin(Time.time * 9) : 1);
        }

        // ---- Result ----

        void Result(bool won)
        {
            shares = null; ui.Clear();
            var w = Battle.World;
            int stars = !won ? 0 : w.Time <= w.Def.ParTime ? 3 : w.Time <= w.Def.ParTime * 1.6f ? 2 : 1;
            int earned = won ? Save.Win(Level, stars) : Save.Lose();
            var root = ui.Safe;
            var shade = Ui.Box(root, new Color(0.08f, 0.12f, 0.30f, 0.45f), Mid, Vector2.zero, new Vector2(4000, 5000), null, true); shade.sprite = null;
            var card = Ui.Box(root, Ui.Paper, Mid, new Vector2(0, 40), new Vector2(860, 1010)).transform;
            StartCoroutine(Ui.PopIn(card));
            Ui.Text(card, won ? "VICTORY!" : "DEFEATED", 140, won ? Ui.Blue : Ui.Red, Top, new Vector2(0, -40), new Vector2(780, 160));
            if (won)
                for (int i = 0; i < 3; i++)
                {
                    float size = i == 1 ? 230 : 190;
                    Ui.Box(card, new Color(0.88f, 0.88f, 0.92f), Top, new Vector2((i - 1) * 225, i == 1 ? -205 : -240), Vector2.one * size, Ui.Star);
                    if (i >= stars) continue;
                    var s = Ui.Box(card, Ui.Gold, Top, new Vector2((i - 1) * 225, i == 1 ? -205 : -240), Vector2.one * size, Ui.Star);
                    StartCoroutine(StarIn(s.transform, 0.35f + i * 0.25f));
                }
            else Ui.Text(card, "Tip: leave a tower idle for a moment\nand it grows. Bigger towers charge more!", 46, Ui.Mute, Top, new Vector2(0, -250), new Vector2(760, 150));
            Ui.Text(card, won && stars < 3 ? $"{w.Time:0}s   (3 stars: {w.Def.ParTime:0}s)" : $"{w.Time:0}s", 44, Ui.Mute, Top, new Vector2(0, -455), new Vector2(700, 60));
            Ui.Coin(card, Top, new Vector2(-110, -540), 90);
            Ui.Text(card, "+" + earned, 86, Ui.Ink, Top, new Vector2(50, -535), new Vector2(240, 100));
            if (won && Save.Data.Streak > 1) Ui.Text(card, "WIN STREAK x" + Save.Data.Streak, 42, Ui.Gold, Top, new Vector2(0, -640), new Vector2(700, 54));
            int next = won ? Level + 1 : Level;
            Ui.Button(card, won ? "NEXT" : "TRY AGAIN", 90, Ui.Green, Bottom, new Vector2(0, 160), new Vector2(640, 160), () => { sfx.Click(); Play(next); });
            Ui.Button(card, "HOME", 50, Ui.Mute, Bottom, new Vector2(0, 40), new Vector2(400, 104), () => { sfx.Click(); Home(next); });
        }

        IEnumerator StarIn(Transform t, float delay) { t.localScale = Vector3.zero; yield return new WaitForSeconds(delay); sfx.Level(); yield return Ui.PopIn(t); }
    }
}
