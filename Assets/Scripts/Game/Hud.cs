using TMPro;
using TowerWar.Sim;
using UnityEngine;
using UnityEngine.UI;

namespace TowerWar.Game
{
    /// <summary>The battle's bars and buttons, the pause panel and the cards that introduce new buildings.</summary>
    public class Hud
    {
        const float BarWidth = 874, RushWidth = 540, RushHeight = 136;

        readonly GameApp app; readonly RectTransform root; readonly RectTransform[] shares = new RectTransform[Art.Teams.Length]; readonly float[] force = new float[Art.Teams.Length], width = new float[Art.Teams.Length];
        readonly RectTransform rushMask, shine; readonly Image rushFill, rushGlow, boltArt; readonly TextMeshProUGUI rushText; readonly Juice rush, bolt; readonly Sparks sparks;
        readonly Image[] stars = new Image[3]; readonly RectTransform clock, top; readonly TextMeshProUGUI clockText, pauseNote; Image falling; int left = 3, second = -1; float fall;
        GameObject pause, intro; float fill, introIn = 0.45f; int rushState = -1;

        public Hud(GameApp app)
        {
            this.app = app; root = app.Ui.Safe; app.Ui.ToastY = 224; int level = app.Level; var def = app.Battle.World.Def;

            Ui.IconButton(root, "Pause", Ui.Blue, Ui.TopLeft, new Vector2(22, -18), 120, () => { app.Tap(); Pause(true); }, out _).GetComponent<Juice>().Pop(0.1f);
            // The bar fills the space beside the pause button and moves to the middle where the screen is wide enough.
            top = Ui.Node("Top", root, Ui.Top, Vector2.zero, Vector2.zero);
            var title = Ui.Text(top, def.Boss ? "BOSS  LEVEL " + level : "LEVEL " + level, 54, def.Boss ? new Color(1f, 0.50f, 0.46f) : Color.white, Ui.Top, new Vector2(0, -12), new Vector2(480, 64), true);
            title.gameObject.AddComponent<Juice>().SlideIn(new Vector2(0, 120));
            if (def.Boss) foreach (int side in new[] { -1, 1 }) Ui.Icon(top, "Skull", Ui.Top, new Vector2(side * 262, -8), 70).gameObject.AddComponent<Juice>().Pop(0.3f);

            var bar = Ui.Plate(top, "Badge", Ui.Night, Ui.Top, new Vector2(0, -80), new Vector2(BarWidth + 12, 56)).rectTransform; Ui.Isolate(bar, false);
            // Each faction's strip starts at the left edge and the later ones lie underneath, which rounds every division.
            for (int i = shares.Length - 1; i > 0; i--)
            {
                shares[i] = Ui.Plate(bar, "Badge", Art.Teams[i], Ui.Left, Vector2.zero, new Vector2(44, 44)).rectTransform;
                shares[i].pivot = new Vector2(0, 0.5f); shares[i].anchoredPosition = new Vector2(6, 0); shares[i].gameObject.SetActive(false);
            }

            clock = Ui.Plate(top, "Badge", Ui.Night, Ui.Top, new Vector2(0, -144), new Vector2(400, 66)).rectTransform; Ui.Isolate(clock, false); clock.gameObject.AddComponent<Juice>().Pop(0.2f);
            for (int i = 0; i < 3; i++)
            {
                Ui.Icon(clock, "StarEmpty", Ui.Left, new Vector2(18 + i * 52, 0), 54);
                stars[i] = Ui.Icon(clock, "Star", Ui.Left, new Vector2(18 + i * 52, 0), 54); stars[i].gameObject.AddComponent<Juice>();
            }
            clockText = Ui.Text(clock, "", 38, Color.white, Ui.Right, new Vector2(-22, 1), new Vector2(190, 50), true);

            var button = Ui.Button(root, new Color(0.40f, 0.45f, 0.64f), Ui.Bottom, new Vector2(0, 18), new Vector2(RushWidth, RushHeight), Rush, out var face);
            var box = (RectTransform)button.transform; Ui.Isolate(box, true); rush = button.GetComponent<Juice>(); rush.SlideIn(new Vector2(0, -260), 0.15f);
            rushMask = Ui.Node("Fill", box); rushMask.gameObject.AddComponent<RectMask2D>(); rushMask.anchorMin = Vector2.zero; rushMask.anchorMax = new Vector2(0, 1); rushMask.pivot = new Vector2(0, 0.5f); rushMask.sizeDelta = Vector2.zero; rushMask.anchoredPosition = Vector2.zero;
            rushFill = Ui.Plate(rushMask, "Button", Ui.Gold, Ui.Left, Vector2.zero, new Vector2(RushWidth, RushHeight));
            shine = Ui.Picture(rushMask, Ui.Glow, new Color(1, 1, 1, 0.75f), Ui.Left, Vector2.zero, new Vector2(150, 260)).rectTransform; shine.localEulerAngles = new Vector3(0, 0, -18); shine.gameObject.SetActive(false);
            rushMask.SetSiblingIndex(0); face.SetAsLastSibling();
            boltArt = Ui.Icon(face, "Rush", Ui.Left, new Vector2(22, 4), 138); bolt = boltArt.gameObject.AddComponent<Juice>();
            rushText = Ui.Text(face, "RUSH", 62, Color.white, Ui.Mid, new Vector2(56, 0), new Vector2(370, 90), true);
            rushGlow = Ui.Picture(root, Ui.Glow, Ui.Gold, Ui.Bottom, new Vector2(0, -90), new Vector2(RushWidth + 330, RushHeight + 210)); rushGlow.transform.SetSiblingIndex(0); rushGlow.gameObject.SetActive(false);
            sparks = Sparks.Create(root, Ui.Load("Rush"));

            if (def.Hint != null && NextKind(1) == 0) Hint(def.Hint);
            pause = PausePanel(level, out pauseNote);
        }

        void Hint(string s)
        {
            var h = Ui.Plate(root, "Badge", Ui.Night, Ui.Top, new Vector2(0, -224), new Vector2(940, 78));
            Ui.Text(h.transform, s, 40, Color.white, Ui.Mid, new Vector2(0, 2), new Vector2(880, 60), true); h.gameObject.AddComponent<Juice>().Pop(0.5f);
        }

        // ---- Pause ----

        GameObject PausePanel(int level, out TextMeshProUGUI note)
        {
            var layer = Ui.Node("Pause", root); Ui.Stretch(layer); Ui.Fill(layer, new Color(0.06f, 0.09f, 0.26f, 0.66f), true);
            var card = Ui.Plate(layer, "Panel", Color.white, Ui.Mid, Vector2.zero, new Vector2(760, 970), true).transform; card.gameObject.AddComponent<Juice>();
            Ribbon(card, "PAUSED", Ui.Blue);
            Ui.Button(card, "RESUME", 74, Ui.Green, Ui.Top, new Vector2(0, -110), new Vector2(580, 160), () => { app.Tap(); Pause(false); });
            Wide(card, "RESTART", "Retry", Ui.Blue, -290, () => app.Leave(() => app.Play(level)));
            Wide(card, "HOME", "Home", Ui.Mute, -440, () => app.Leave(() => app.Home(level)));
            note = Ui.Text(card, "", 38, Ui.Ink, Ui.Top, new Vector2(0, -590), new Vector2(660, 140));
            HomeScreen.Toggles(card, app, Ui.Bottom, new Vector2(-(128 + HomeScreen.ToggleGap) / 2, 78), 128);
            layer.gameObject.SetActive(false); return layer.gameObject;
        }

        void Wide(Transform card, string label, string icon, Color c, float y, System.Action click)
        {
            Ui.Button(card, c, Ui.Top, new Vector2(0, y), new Vector2(580, 132), click, out var face);
            Ui.Icon(face, icon, Ui.Left, new Vector2(34, 0), 84); Ui.Text(face, label, 58, Color.white, Ui.Mid, new Vector2(36, 0), new Vector2(400, 90), true);
        }

        /// <summary>The heading plate that sits on the top edge of a panel.</summary>
        public static void Ribbon(Transform card, string s, Color c)
        {
            var r = Ui.Plate(card, "Button", c, Ui.Top, new Vector2(0, 56), new Vector2(520, 124));
            Ui.Text(r.transform, s, 72, Color.white, Ui.Mid, new Vector2(0, 5), new Vector2(460, 96), true);
        }

        void Pause(bool on)
        {
            if (on && (app.Battle.World.Winner != 0 || intro != null)) return;
            app.Battle.Paused = on; pause.SetActive(on);
            if (on) { Note(); pause.transform.SetAsLastSibling(); pause.GetComponent<RectTransform>().GetChild(1).GetComponent<Juice>().Pop(0, 0.28f); }
        }

        /// <summary>What leaving would cost right now.</summary>
        void Note()
        {
            int streak = Save.Data.Streak; bool counts = app.Battle.World.Time >= Save.FreeSeconds; string limit = Rating.Clock(Save.FreeSeconds);
            pauseNote.color = streak > 0 && counts ? new Color(0.80f, 0.14f, 0.18f) : Ui.Ink;
            pauseNote.text = streak == 0 ? "After " + limit + " of battle, restarting or\nleaving ends a win streak." :
                counts ? "Restarting or leaving now ends\nyour win streak of " + streak + "." : "Restart or leave before " + limit + " and\nyour win streak of " + streak + " is safe.";
        }

        /// <summary>The player left the game, so the battle waits for them.</summary>
        public void Suspend() => Pause(true);

        // ---- New buildings ----

        /// <summary>The next kind in this level that the player has not met yet, or 0.</summary>
        int NextKind(int from)
        {
            for (int k = from; k <= (int)TowerKind.Mage; k++)
                foreach (var t in app.Battle.World.Def.Towers) if ((int)t.Kind == k && !Save.HasSeen(t.Kind)) return k;
            return 0;
        }

        static readonly string[] Titles = { "", "BARRACKS", "FORTRESS", "CANNON", "STABLE", "MAGE TOWER" };
        static readonly string[] Facts =
        {
            "", "Trains spearmen 6% faster\nwhile it is attacking.", "Takes half damage once owned. Knights\ntrain half as fast but count as two.", "Shoots an enemy soldier nearby\nevery 1.8 seconds.",
            "Trains cavalry that rides 1.5x as\nfast as other troops.", "Nearby enemy troops move at half speed,\nand enemy towers train 30% slower."
        };

        void Introduce()
        {
            int kind = NextKind(1);
            if (kind == 0) return;
            var layer = Ui.Node("Intro", root); Ui.Stretch(layer); intro = layer.gameObject; app.Battle.Paused = true;
            Ui.Fill(layer, new Color(0.06f, 0.09f, 0.26f, 0.66f), true).gameObject.AddComponent<Juice>().FadeIn();
            var card = Ui.Plate(layer, "Panel", Color.white, Ui.Mid, new Vector2(0, 10), new Vector2(800, 1010), true).transform; card.gameObject.AddComponent<Juice>().Pop(0, 0.38f);
            Ribbon(card, "NEW BUILDING", Ui.Red);
            Ui.Picture(card, Ui.Rays, new Color(1f, 0.70f, 0.16f, 0.55f), Ui.Top, new Vector2(0, -20), Vector2.one * 620).gameObject.AddComponent<Juice>().Spin = 9;
            ModelStage.Create((TowerKind)kind, Ui.Node("Model", card, Ui.Top, new Vector2(0, -66), Vector2.one * 520));
            Ui.Text(card, Titles[kind], 84, Ui.Ink, Ui.Top, new Vector2(0, -574), new Vector2(680, 96));
            Ui.Text(card, Facts[kind], 44, Ui.Brown, Ui.Top, new Vector2(0, -672), new Vector2(680, 120));
            Ui.Button(card, "GOT IT!", 72, Ui.Green, Ui.Bottom, new Vector2(0, 48), new Vector2(480, 146), () =>
            {
                app.Tap(); Save.See((TowerKind)kind); Object.Destroy(intro); intro = null; app.Battle.Paused = false;
            });
            app.Sfx.Star();
        }

        // ---- Every frame ----

        void Rush()
        {
            if (!app.Battle.Paused && app.Battle.World.TryRush()) { Haptics.Heavy(); rush.Punch(0.2f); bolt.Punch(0.4f); sparks.Burst(bolt.transform, 16, 1000, 70, Color.white, Ui.Gold); }
            else if (app.Battle.World.RushLeft <= 0) { rush.Shake(); app.Sfx.Click(); Ui.Toast("Rush refills over time. Capture towers to speed it up!"); }
        }

        /// <summary>Shows the time against the limit for the stars still to be won, and lets a star fall when it runs out.</summary>
        void Clock(World w, float dt)
        {
            if (falling != null)
            {
                fall += dt; var r = falling.rectTransform; r.anchoredPosition += new Vector2(70, 260 - 1500 * fall) * dt; r.Rotate(0, 0, -300 * dt);
                falling.color = new Color(1, 1, 1, Mathf.Clamp01(2.4f - fall * 3)); if (fall > 0.8f) { Object.Destroy(falling.gameObject); falling = null; }
            }
            int now = Rating.Seconds(w.Time);
            if (now == second) return;
            second = now; int have = Rating.Stars(w.Time, w.Def.ParTime), limit = Rating.Limit(have, w.Def.ParTime);
            if (have < left)
            {
                for (int i = left - 1; i >= have; i--) { if (falling != null) Object.Destroy(falling.gameObject); falling = stars[i]; stars[i].GetComponent<Juice>().enabled = false; }
                left = have; fall = 0; clock.GetComponent<Juice>().Shake(); app.Sfx.StarLost(); Haptics.Medium();
            }
            // The star at risk throbs through its last five seconds.
            bool late = have > 1 && limit - now < 5; var next = stars[have - 1].GetComponent<Juice>();
            if (late && next.Pulse == 0) { next.Pulse = 0.14f; next.PulseSpeed = 9; next.enabled = true; }
            clockText.color = late ? new Color(1f, 0.55f, 0.48f) : Color.white;
            clockText.text = have > 1 ? Rating.Clock(now) + " / " + Rating.Clock(limit) : Rating.Clock(now);
        }

        public void Tick()
        {
            var w = app.Battle.World; float dt = Juice.Delta, mid = Mathf.Clamp(613 - app.Ui.Width / 2, 0, 73); Clock(w, dt);
            if (top.anchoredPosition.x != mid) top.anchoredPosition = new Vector2(mid, 0);
            // A bot that plays for tests and captures must not be stopped by a card.
            if (introIn > 0 && !app.Battle.Paused && (introIn -= dt) <= 0 && app.Battle.AutoPlayer == null) Introduce();

            float total = 0, sum = 0;
            for (int i = 1; i < force.Length; i++) total += force[i] = w.Force(i);
            for (int i = 1; i < force.Length; i++)
            {
                sum += force[i]; bool on = force[i] > 0;
                if (shares[i].gameObject.activeSelf != on) shares[i].gameObject.SetActive(on);
                float goal = Mathf.Max(44, BarWidth * sum / Mathf.Max(1, total)), now = width[i] <= 0 ? goal : Mathf.Lerp(width[i], goal, dt * 8);
                // Writing a rect rebuilds the canvas, so changes nobody could see are skipped.
                if (Mathf.Abs(now - width[i]) > 0.25f) { width[i] = now; shares[i].sizeDelta = new Vector2(now, 44); }
            }

            bool active = w.RushLeft > 0; int state = active ? 2 : w.RushCharge >= 1 ? 1 : 0;
            float want = active ? w.RushLeft / World.RushDuration : w.RushCharge, was = fill; fill = active ? want : Mathf.MoveTowards(fill, want, dt * 2.5f);
            if (fill != was) rushMask.sizeDelta = new Vector2(RushWidth * fill, 0);
            if (state != rushState)
            {
                if (state == 1 && rushState >= 0) { Haptics.Light(); app.Sfx.Star(); rush.Punch(0.12f); bolt.Punch(0.3f); }
                rushState = state;
                rushText.text = state == 2 ? "RUSH!" : state == 1 ? "TAP TO RUSH" : "RUSH"; rushText.alpha = state == 0 ? 0.75f : 1;
                rushFill.color = state == 2 ? new Color(1f, 0.42f, 0.16f) : state == 1 ? Ui.Gold : new Color(0.88f, 0.62f, 0.20f); boltArt.color = state == 0 ? new Color(0.72f, 0.72f, 0.80f) : Color.white;
                rush.Pulse = state == 1 ? 0.022f : 0; rush.PulseSpeed = 7; rush.enabled = true;
                rushGlow.gameObject.SetActive(state != 0); shine.gameObject.SetActive(state == 1);
            }
            if (state == 0) return;
            var c = state == 2 ? Ui.Red : Ui.Gold; c.a = 0.55f + 0.25f * Mathf.Sin(Time.unscaledTime * (state == 2 ? 14 : 5)); rushGlow.color = c;
            if (state == 1) shine.anchoredPosition = new Vector2(Mathf.Repeat(Time.unscaledTime * 0.6f, 1) * 1300 - 200, 0);
        }
    }

    /// <summary>A turning tower model shown inside the interface through its own small camera.</summary>
    public class ModelStage : MonoBehaviour
    {
        RenderTexture target; Material mat; GameObject set; Transform tower, part; bool turret;

        public static ModelStage Create(TowerKind kind, RectTransform frame)
        {
            var s = frame.gameObject.AddComponent<ModelStage>(); var model = Models.Tower(kind, 3);
            s.target = new RenderTexture(640, 640, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4 };
            var image = Ui.Node("Picture", frame).gameObject.AddComponent<RawImage>(); image.texture = s.target; image.raycastTarget = false; Ui.Stretch(image.rectTransform);
            s.set = new GameObject("Model stage"); s.set.transform.position = new Vector3(300, 0, 0); s.mat = Art.NewSolid(Art.Teams[1]);
            s.tower = s.Part("Tower", s.set.transform, model.Body); s.turret = model.Turret != null; var extra = s.turret ? model.Turret : model.Spin;
            if (extra != null) s.part = s.Part("Part", s.tower, extra);
            var cam = new GameObject("Stage camera").AddComponent<Camera>(); cam.transform.SetParent(s.set.transform, false); cam.transform.localRotation = Quaternion.Euler(28, 0, 0);
            cam.transform.localPosition = new Vector3(0, 1.12f, 0) - cam.transform.localRotation * Vector3.forward * 9; cam.fieldOfView = 18.5f; cam.nearClipPlane = 4; cam.farClipPlane = 15;
            cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.clear; cam.allowHDR = false; cam.targetTexture = s.target; return s;
        }

        Transform Part(string name, Transform parent, Mesh m)
        {
            var go = new GameObject(name, typeof(MeshFilter), typeof(MeshRenderer)); go.transform.SetParent(parent, false);
            go.GetComponent<MeshFilter>().sharedMesh = m; go.GetComponent<MeshRenderer>().sharedMaterial = mat; return go.transform;
        }

        void Update()
        {
            float t = Time.unscaledTime; tower.localRotation = Quaternion.Euler(0, 28 * Mathf.Sin(t * 0.9f), 0);
            if (part != null) part.localRotation = Quaternion.Euler(0, turret ? 25 * Mathf.Sin(t * 1.4f) : t * 40, 0);
        }

        void OnDestroy() { if (set != null) Destroy(set); if (mat != null) Destroy(mat); if (target != null) { target.Release(); Destroy(target); } }
    }
}
