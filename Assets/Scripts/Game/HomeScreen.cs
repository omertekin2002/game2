using TMPro;
using TowerWar.Sim;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;

namespace TowerWar.Game
{
    /// <summary>The menu: the next battlefield seen from a scenic angle, the level path, Play and the upgrades.</summary>
    public class HomeScreen
    {
        static readonly string[] Names = { "GARRISON", "TRAINING", "RUSH", "TREASURY" };
        /// <summary>What one more level of each upgrade gives.</summary>
        public static readonly string[] Perks = { "+2 troops\nat start", "+3%\ntraining", "+10%\nRush refill", "+10% coins\nper win" };
        public const float ToggleGap = 44;
        static readonly Color PipOff = new Color(0.80f, 0.78f, 0.76f), Unaffordable = new Color(0.43f, 0.45f, 0.56f);

        class Card { public Juice Body, Icon; public Image Price; public Image[] Pips; public TextMeshProUGUI Cost; public GameObject Coin; }

        readonly GameApp app; readonly RectTransform root; readonly Counter purse; readonly Juice purseCoin; readonly Sparks sparks, coins;
        readonly Card[] cards = new Card[4]; GameObject gift; float started; int shadowFor;
        readonly LevelStrip strip; readonly Image veil, world; readonly TextMeshProUGUI worldName, levelName, goal; readonly GameObject[] skulls = new GameObject[2]; readonly Image[] stars = new Image[3]; readonly Button[] jumps = new Button[2]; float shade; int hold;

        public HomeScreen(GameApp app)
        {
            this.app = app; root = app.Ui.Safe; app.Ui.ToastY = 500; started = Time.unscaledTime;
            Rest();
            // Hides the world, but not the interface, while another battlefield is built.
            veil = Ui.Fill(root, Ui.Brand, false); veil.gameObject.SetActive(false);
            // Shades only where the interface sits; the world in between stays in full colour.
            var low = Ui.Picture(root, Ui.Fade, new Color(0.06f, 0.09f, 0.26f, 0.82f), Ui.Bottom, new Vector2(0, -300), new Vector2(4000, 1420));
            var high = Ui.Picture(root, Ui.Fade, new Color(0.06f, 0.09f, 0.26f, 0.45f), Ui.Top, new Vector2(0, 300), new Vector2(4000, 760)); high.rectTransform.localEulerAngles = new Vector3(0, 0, 180);

            Toggles(root, app, Ui.TopLeft, new Vector2(26, -22), 108);
            purse = Ui.Purse(root, Ui.TopRight, new Vector2(-28, -32), Save.Data.Coins, out purseCoin);
            var logo = Ui.Picture(root, Ui.Load("Logo"), Color.white, Ui.Top, new Vector2(0, -122), new Vector2(740, 366)).gameObject.AddComponent<Juice>();
            logo.Pop(0.1f, 0.5f, () => { if (logo != null) { logo.Pulse = 0.012f; logo.PulseSpeed = 1.6f; } });

            // Before the first win there is nothing to spend or collect, only the battle.
            bool full = Save.Started; float floor = full ? 374 : 120;
            if (full) { for (int i = 0; i < 4; i++) cards[i] = UpgradeCard(i); Gift(); Streak(); }

            var card = Ui.Plate(root, "Panel", Color.white, Ui.Bottom, new Vector2(0, floor), new Vector2(900, 396), true).transform;
            card.gameObject.AddComponent<Juice>().SlideIn(new Vector2(0, -420), 0.05f, 0.45f);
            world = Ui.Plate(card, "Badge", Ui.Blue, Ui.Top, new Vector2(0, 34), new Vector2(560, 76));
            worldName = Ui.Text(world.transform, "", 40, Color.white, Ui.Mid, new Vector2(0, 2), new Vector2(500, 60), true);
            levelName = Ui.Text(card, "", 82, Ui.Ink, Ui.Top, new Vector2(0, -50), new Vector2(500, 92));
            for (int i = 0; i < 2; i++) skulls[i] = Ui.Icon(card, "Skull", Ui.Top, new Vector2(i == 0 ? -306 : 306, -58), 92).gameObject;
            for (int i = 0; i < 3; i++) { stars[i] = Ui.Icon(card, "StarEmpty", Ui.Top, new Vector2(-314 + i * 82, -152), 82); stars[i].gameObject.AddComponent<Juice>().Pop(0.25f + i * 0.06f); }
            goal = Ui.Text(card, "", 44, Ui.Ink, Ui.Top, new Vector2(136, -166), new Vector2(500, 56));
            var play = Ui.Button(card, "PLAY", 100, Ui.Green, Ui.Bottom, new Vector2(0, -22), new Vector2(600, 172), () => { int level = strip.Level; app.Go(() => app.Play(level)); }).GetComponent<Juice>();
            play.Pulse = 0.018f; play.PulseSpeed = 3.6f; play.Pop(0.3f);
            if (full) for (int i = 0; i < 2; i++) jumps[i] = JumpButton(card, i == 0 ? -1 : 1);

            strip = LevelStrip.Create(root, app, floor + 446, app.Level); strip.Changed = Describe; Describe(app.Level);
            coins = Sparks.Create(root, Ui.Load("Coin")); sparks = Sparks.Create(root, Ui.Load("Star"));
        }

        /// <summary>Sound and vibration switches, shared with the pause panel.</summary>
        public static void Toggles(Transform parent, GameApp app, Vector2 anchor, Vector2 offset, float size)
        {
            var d = Save.Data; Image sound = null, buzz = null; Button a = null, b = null;
            a = Ui.IconButton(parent, d.Sound ? "SoundOn" : "SoundOff", d.Sound ? Ui.Blue : Ui.Mute, anchor, offset, size, () =>
            {
                d.Sound = !d.Sound; Save.Write(); app.Sfx.Refresh(); app.Tap();
                sound.sprite = Ui.Load(d.Sound ? "SoundOn" : "SoundOff"); a.image.color = d.Sound ? Ui.Blue : Ui.Mute;
            }, out sound);
            b = Ui.IconButton(parent, d.Haptics ? "Haptics" : "HapticsOff", d.Haptics ? Ui.Blue : Ui.Mute, anchor, offset + new Vector2(size + ToggleGap, 0), size, () =>
            {
                d.Haptics = !d.Haptics; Save.Write(); Haptics.Medium(); app.Sfx.Click();
                buzz.sprite = Ui.Load(d.Haptics ? "Haptics" : "HapticsOff"); b.image.color = d.Haptics ? Ui.Blue : Ui.Mute;
            }, out buzz);
        }

        // ---- World ----

        /// <summary>The battlefield is only a view here: nobody moves, and no troop counts float over it.</summary>
        void Rest() { app.Battle.Paused = true; foreach (Transform t in app.Battle.transform) { var badge = t.Find("Badge"); if (badge != null) badge.gameObject.SetActive(false); } }

        /// <summary>A lower, slowly swaying view than in battle, which shows off the scenery behind the board.</summary>
        public void Frame(Camera cam)
        {
            float aspect = (float)Screen.width / Screen.height, t = Time.unscaledTime - started;
            cam.fieldOfView = 32;
            var turn = Quaternion.Euler(43, -9 + 5 * Mathf.Sin(t * 0.13f), 0); float dist = Mathf.Lerp(31, 24, Mathf.InverseLerp(0.46f, 0.75f, aspect));
            // Tall screens leave more room between the logo and the level path, and tablets less, so the look point differs.
            float z = aspect < 0.5625f ? Mathf.Lerp(3.2f, 2.2f, Mathf.InverseLerp(0.46f, 0.5625f, aspect)) : Mathf.Lerp(2.2f, 3.6f, Mathf.InverseLerp(0.5625f, 0.75f, aspect));
            var focus = new Vector3(0, 0, z);
            cam.transform.SetPositionAndRotation(focus - turn * Vector3.forward * dist, turn);
            cam.nearClipPlane = 2; cam.farClipPlane = 90;
            if (shadowFor == Screen.width * 10000 + Screen.height || UniversalRenderPipeline.asset == null) return;
            shadowFor = Screen.width * 10000 + Screen.height; UniversalRenderPipeline.asset.shadowDistance = dist + 16;
        }

        // ---- Level ----

        /// <summary>Shows another battlefield once the level path has come to rest, behind a short fade of the world alone.</summary>
        public void Tick()
        {
            bool change = strip.Resting && strip.Level != app.Level && !app.Moving;
            if (hold > 0) hold--; else shade = Mathf.MoveTowards(shade, change ? 1 : 0, Juice.Delta * (change ? 8 : 4));
            if (change && shade >= 1) { app.Load(strip.Level); Rest(); shadowFor = 0; hold = 2; }
            if (veil.gameObject.activeSelf != shade > 0) veil.gameObject.SetActive(shade > 0);
            if (shade > 0) { var c = Ui.Brand; c.a = Mathf.SmoothStep(0, 1, shade); veil.color = c; }
        }

        /// <summary>Follows the level path while it moves.</summary>
        void Describe(int level)
        {
            bool boss = level % 10 == 0; int got = Save.StarsFor(level);
            world.color = boss ? Ui.Red : Ui.Blue; worldName.text = "WORLD " + ((level - 1) / 10 + 1) + "  " + Art.ThemeFor(level).Name.ToUpperInvariant();
            levelName.text = boss ? "BOSS  LEVEL " + level : "LEVEL " + level; levelName.color = boss ? Ui.Red : Ui.Ink;
            foreach (var skull in skulls) skull.SetActive(boss);
            for (int i = 0; i < 3; i++) stars[i].sprite = Ui.Load(i < got ? "Star" : "StarEmpty");
            goal.text = "3 STARS: WIN IN " + Rating.Clock(Rating.Limit(3, Levels.Get(level).ParTime));
            for (int i = 0; i < 2; i++) if (jumps[i] != null) jumps[i].image.color = Goal(i == 0 ? -1 : 1) == strip.Target ? Ui.Mute : Ui.Blue;
        }

        /// <summary>Back to the start of this world, then of the one before; forward to the next world or the newest level.</summary>
        int Goal(int side)
        {
            int at = strip.Target, first = (at - 1) / 10 * 10 + 1;
            return side < 0 ? Mathf.Max(1, at > first ? first : first - 10) : Mathf.Min(first + 10, Save.Data.Unlocked);
        }

        Button JumpButton(Transform card, int side)
        {
            Juice juice = null;
            var b = Ui.Button(card, Ui.Blue, Ui.Top, new Vector2(side * 364, 50), Vector2.one * 108, () =>
            {
                int to = Goal(side);
                if (to == strip.Target) { juice.Shake(); app.Sfx.Click(); if (side > 0) Ui.Toast("Win level " + Save.Data.Unlocked + " to go on!"); return; }
                app.Tap(); strip.GoTo(to);
            }, out var face);
            juice = b.GetComponent<Juice>();
            var art = Ui.Node("Arrow", face, Ui.Mid, Vector2.zero, Vector2.one * 76); art.localScale = new Vector3(-side, 1, 1);
            Ui.Picture(art, Ui.Arrow(true), Ui.Ink, Ui.Mid, Vector2.zero, Vector2.one * 76); Ui.Picture(art, Ui.Arrow(false), Color.white, Ui.Mid, Vector2.zero, Vector2.one * 76);
            return b;
        }

        // ---- Gift and streak ----

        void Gift()
        {
            if (!Save.GiftReady) return;
            var b = Ui.Button(root, Ui.Gold, Ui.BottomRight, new Vector2(-28, 1028), new Vector2(180, 180), Claim, out var face);
            gift = b.gameObject;
            Ui.Icon(face, "Gift", Ui.Mid, new Vector2(0, 22), 128);
            Ui.Text(face, "+" + Save.GiftAmount, 42, Color.white, Ui.Bottom, new Vector2(0, -2), new Vector2(160, 46), true);
            var dot = Ui.Plate(b.transform, "Badge", Ui.Red, Ui.TopRight, new Vector2(12, 12), Vector2.one * 52); Ui.Text(dot.transform, "!", 38, Color.white, Ui.Mid, new Vector2(0, 1), Vector2.one * 48, true);
            var j = b.GetComponent<Juice>(); j.Pulse = 0.035f; j.PulseSpeed = 5; j.Pop(0.6f);
        }

        void Claim()
        {
            if (!Save.GiftReady) return;
            int got = Save.ClaimGift(); app.Sfx.Capture(); Haptics.Success();
            sparks.Burst(gift.transform, 22, 900, 60, Ui.Gold, Color.white);
            coins.Fly(gift.transform, purseCoin.transform, 12, 74, 0.1f, Landed); purse.Run(Save.Data.Coins, 0.6f, 0.75f);
            gift.SetActive(false); Ui.Toast("+" + got + " coins! Tomorrow: +" + Save.GiftAmount); Refresh();
        }

        void Landed() { app.Sfx.Coin(); purseCoin.Punch(0.16f); }

        void Streak()
        {
            if (Save.Data.Streak < 1) return;
            var j = Ui.Icon(root, "Flame", Ui.BottomLeft, new Vector2(82, 1072), 150).gameObject.AddComponent<Juice>(); j.Pulse = 0.03f; j.PulseSpeed = 6; j.Pop(0.7f);
            Ui.Text(j.transform, Save.Data.Streak.ToString(), 62, Color.white, Ui.Mid, new Vector2(0, -26), new Vector2(110, 80), true);
            var tag = Ui.Plate(j.transform, "Badge", Ui.Night, Ui.Bottom, new Vector2(0, -40), new Vector2(256, 56));
            Ui.Text(tag.transform, "NEXT WIN +" + Save.StreakBonus + "%", 32, Color.white, Ui.Mid, new Vector2(0, 1), new Vector2(226, 44), true);
        }

        // ---- Upgrades ----

        Card UpgradeCard(int i)
        {
            var c = new Card(); const float w = 250, h = 330;
            var b = Ui.Button(root, Ui.Paper, Ui.Bottom, new Vector2((i - 1.5f) * (w + 10), 18), new Vector2(w, h), () => Buy(i), out var face);
            c.Body = b.GetComponent<Juice>(); c.Body.SlideIn(new Vector2(0, -h - 60), 0.12f + i * 0.05f, 0.42f);
            c.Icon = Ui.Icon(face, i == 2 ? "Rush" : i == 0 ? "Garrison" : i == 1 ? "Training" : "Treasury", Ui.Top, new Vector2(0, -4), 104).gameObject.AddComponent<Juice>();
            Ui.Text(face, Names[i], 32, Ui.Brown, Ui.Top, new Vector2(0, -106), new Vector2(222, 36));
            Ui.Text(face, Perks[i], 36, Ui.Ink, Ui.Top, new Vector2(0, -140), new Vector2(230, 78));
            c.Pips = new Image[Save.MaxUpgrade];
            for (int k = 0; k < c.Pips.Length; k++) { c.Pips[k] = Ui.Plate(face, "Badge", PipOff, Ui.Top, new Vector2((k - (c.Pips.Length - 1) * 0.5f) * 21, -222), Vector2.one * 20); }
            c.Price = Ui.Plate(face, "Badge", Ui.Green, Ui.Bottom, new Vector2(0, 6), new Vector2(206, 62));
            c.Coin = Ui.Icon(c.Price.transform, "Coin", Ui.Left, new Vector2(12, 0), 50).gameObject;
            c.Cost = Ui.Text(c.Price.transform, "", 38, Color.white, Ui.Mid, new Vector2(22, 1), new Vector2(130, 50), true);
            Paint(c, (Upgrade)i); return c;
        }

        static void Paint(Card c, Upgrade u)
        {
            int level = Save.Level(u); bool max = level >= Save.MaxUpgrade, able = !max && Save.Data.Coins >= Save.Cost(u);
            for (int k = 0; k < c.Pips.Length; k++) c.Pips[k].color = k >= level ? PipOff : max ? Ui.Gold : Ui.Blue;
            c.Price.color = max ? Ui.Gold : able ? Ui.Green : Unaffordable;
            c.Coin.SetActive(!max); c.Cost.text = max ? "MAX" : Save.Cost(u).ToString();
            c.Cost.rectTransform.anchoredPosition = new Vector2(max ? 0 : 22, 1);
            // An upgrade the player can buy keeps nudging gently.
            c.Icon.Pulse = able ? 0.035f : 0; c.Icon.PulseSpeed = 5; c.Icon.enabled = true;
        }

        void Refresh() { for (int i = 0; i < cards.Length; i++) Paint(cards[i], (Upgrade)i); }

        void Buy(int i)
        {
            var u = (Upgrade)i;
            if (!Save.Buy(u))
            {
                bool max = Save.Level(u) >= Save.MaxUpgrade; cards[i].Body.Shake(); app.Sfx.Click(); Haptics.Light();
                Ui.Toast(max ? "Fully upgraded!" : (Save.Cost(u) - Save.Data.Coins) + " more coins needed"); return;
            }
            app.Sfx.Level(); Haptics.Medium(); purse.Run(Save.Data.Coins, 0.35f); purseCoin.Punch(0.12f);
            Refresh(); cards[i].Icon.Punch(0.35f); cards[i].Body.Punch(0.08f);
            sparks.Burst(cards[i].Icon.transform, 14, 620, 44, Ui.Gold, Color.white, 0.7f);
        }
    }

    /// <summary>
    /// The path of levels: follows a finger, glides on after a flick and snaps to the nearest level. A handful of nodes is
    /// reused for however many levels there are.
    /// </summary>
    public class LevelStrip : MonoBehaviour, IInitializePotentialDragHandler, IBeginDragHandler, IDragHandler, IEndDragHandler
    {
        const float Gap = 186, Big = 148, Small = 0.8f; const int Count = 13;
        static readonly Color Locked = new Color(0.45f, 0.49f, 0.66f), DotOff = new Color(0.80f, 0.81f, 0.86f);

        class Node
        {
            public RectTransform Root, Dots; public Juice Body; public Image Plate, Skull, Lock; public TextMeshProUGUI Number;
            public readonly Image[] Stars = new Image[3], Dot = new Image[3]; public int N = int.MinValue;
        }

        /// <summary>Called with the level in the middle whenever that changes.</summary>
        public System.Action<int> Changed;
        GameApp app; readonly Node[] nodes = new Node[Count]; float pos, raw, speed, calm, scale = 1; int shown, grabbed; bool dragging, dirty = true;

        public int Level => Mathf.Clamp(Mathf.RoundToInt(pos), 1, Save.Data.Unlocked);
        /// <summary>The level it is heading for.</summary>
        public int Target { get; private set; }
        public bool Resting => !dragging && calm > 0.12f;

        public static LevelStrip Create(Transform parent, GameApp app, float y, int level)
        {
            var box = Ui.Node("Levels", parent, Ui.Bottom, new Vector2(0, y - 24), new Vector2(0, Big + 40)); box.anchorMin = Vector2.zero; box.anchorMax = Vector2.right; Ui.Isolate(box, true);
            // Catches drags that start between two levels.
            box.gameObject.AddComponent<Image>().color = Color.clear;
            var s = box.gameObject.AddComponent<LevelStrip>(); s.app = app; s.pos = s.raw = level; s.Target = s.shown = level; s.scale = parent.GetComponentInParent<Canvas>().rootCanvas.scaleFactor;
            for (int i = 0; i < Count; i++)
            {
                var n = s.nodes[i] = new Node(); n.Dots = Ui.Node("Dots", box, Ui.Mid, Vector2.zero, Vector2.one);
                for (int k = 0; k < 3; k++) n.Dot[k] = Ui.Plate(n.Dots, "Badge", DotOff, Ui.Mid, new Vector2((k - 1) * 24, 0), Vector2.one * 20);
            }
            foreach (var n in s.nodes) s.Build(n, box);
            s.Layout();
            for (int i = 0; i < Count; i++) s.nodes[i].Body.Pop(0.25f + 0.04f * Mathf.Clamp(s.nodes[i].N - level + 3, 0, 8));
            return s;
        }

        void Build(Node n, Transform box)
        {
            n.Root = Ui.Node("Level", box, Ui.Mid, Vector2.zero, Vector2.one * Big);
            var b = Ui.Button(n.Root, Color.white, Ui.Mid, Vector2.zero, Vector2.one * Big, () => Tapped(n), out var face);
            n.Plate = b.image; n.Body = b.GetComponent<Juice>();
            n.Skull = Ui.Icon(face, "Skull", Ui.Mid, new Vector2(0, 2), Big * 0.66f);
            n.Number = Ui.Text(face, "", Big * 0.46f, Color.white, Ui.Mid, new Vector2(0, 1), Vector2.one * Big * 0.8f, true);
            n.Lock = Ui.Icon(b.transform, "Lock", Ui.BottomRight, new Vector2(14, -14), 70);
            for (int i = 0; i < 3; i++) n.Stars[i] = Ui.Icon(b.transform, "Star", Ui.Bottom, new Vector2(0, -20), 50);
        }

        void Tapped(Node n)
        {
            if (n.N <= Save.Data.Unlocked) { app.Tap(); GoTo(n.N); return; }
            n.Body.Shake(); app.Sfx.Cut(); Ui.Toast("Win level " + Save.Data.Unlocked + " first!");
        }

        public void GoTo(int level) { Target = Mathf.Clamp(level, 1, Save.Data.Unlocked); calm = 0; Changed?.Invoke(Level); }

        // ---- Motion ----

        /// <summary>A finger on the moving path stops it.</summary>
        public void OnInitializePotentialDrag(PointerEventData e) { if (calm > 0) return; speed = 0; Target = Level; }
        public void OnBeginDrag(PointerEventData e) { dragging = true; raw = pos; speed = 0; calm = 0; grabbed = Level; }
        public void OnDrag(PointerEventData e) { if (dragging) raw -= e.delta.x / (scale * Gap); }

        public void OnEndDrag(PointerEventData e)
        {
            if (!dragging) return;
            dragging = false; int to = Mathf.RoundToInt(pos + speed * 0.35f);
            // Even a short flick moves on by one.
            if (to == grabbed && Mathf.Abs(speed) > 1.5f) to += speed > 0 ? 1 : -1;
            GoTo(to);
        }

        void OnDisable() => dragging = false;

        void Update()
        {
            float dt = Juice.Delta, was = pos; if (dt <= 0) return;
            if (dragging)
            {
                // Beyond either end the path follows reluctantly.
                float inside = Mathf.Clamp(raw, 1, Save.Data.Unlocked); pos = inside + (raw - inside) * 0.3f;
                speed = Mathf.Lerp(speed, (pos - was) / dt, 1 - Mathf.Exp(-dt * 25));
            }
            else if (pos != Target)
            {
                pos = Mathf.SmoothDamp(pos, Target, ref speed, 0.16f, Mathf.Infinity, dt);
                if (Mathf.Abs(pos - Target) < 0.004f) { pos = Target; speed = 0; }
            }
            else calm += dt;
            if (pos != was || dirty) Layout();
            if (Level == shown) return;
            shown = Level; Haptics.Light(); Changed?.Invoke(shown);
        }

        void Layout()
        {
            dirty = false; int middle = Mathf.RoundToInt(pos), here = Level; float reach = app.Ui.Width / 2 + Gap;
            for (int n = middle - Count / 2; n <= middle + Count / 2; n++)
            {
                var node = nodes[(n % Count + Count) % Count]; float x = (n - pos) * Gap; bool on = n >= 1 && Mathf.Abs(x) < reach;
                if (node.Root.gameObject.activeSelf != on) { node.Root.gameObject.SetActive(on); node.Dots.gameObject.SetActive(on); }
                if (node.N != n) { node.N = n; if (n >= 1) Fill(node); }
                if (!on) continue;
                float k = Mathf.Lerp(1, Small, Mathf.Abs(n - pos));
                node.Root.anchoredPosition = new Vector2(x, 0); node.Root.localScale = new Vector3(k, k, 1); node.Dots.anchoredPosition = new Vector2(x + Gap / 2, 0);
                int open = Save.Data.Unlocked; node.Plate.color = n > open ? Locked : n == here ? Ui.Gold : n % 10 == 0 ? Ui.Red : n < open ? Ui.Blue : Ui.Green;
            }
        }

        /// <summary>Everything about a node that depends only on its level.</summary>
        static void Fill(Node node)
        {
            int n = node.N, got = Save.StarsFor(n); bool open = n <= Save.Data.Unlocked, boss = n % 10 == 0;
            node.Skull.gameObject.SetActive(boss); node.Number.gameObject.SetActive(!boss); node.Lock.gameObject.SetActive(!open);
            if (!boss) { node.Number.SetText("{0}", n); node.Number.alpha = open ? 1 : 0.55f; }
            for (int i = 0; i < 3; i++) { node.Stars[i].gameObject.SetActive(i < got); node.Stars[i].rectTransform.anchoredPosition = new Vector2((i - (got - 1) * 0.5f) * 42, 5); }
            foreach (var d in node.Dot) d.color = n < Save.Data.Unlocked ? Ui.Gold : DotOff;
        }
    }
}
