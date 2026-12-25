using TowerWar.Sim;
using UnityEngine;
using UnityEngine.UI;

namespace TowerWar.Game
{
    /// <summary>Victory or defeat: stars, coins flying into the purse, and a nudge towards the next goal.</summary>
    public class ResultScreen
    {
        static int tip;
        static readonly string[] Tips =
        {
            "Leave a tower idle for a moment and it grows. Bigger towers train faster!", "Take the grey towers close to you first, then push forward together.",
            "At 10 troops a tower can attack two targets at once, at 30 three.", "Two or three towers attacking one target beat it much faster.", "Swipe across a path to cut it before the tower behind it is overrun."
        };

        readonly GameApp app; readonly RectTransform root; readonly Counter purse; readonly Juice purseCoin; readonly Sparks sparks, coins; Transform nudge, card;

        public ResultScreen(GameApp app, Reward r)
        {
            this.app = app; root = app.Ui.Safe; app.Ui.ToastY = 156;
            var w = app.Battle.World; int level = app.Level, stars = r.Stars, earned = r.Coins, before = Save.Data.Coins - r.Coins; bool won = r.Won, retry = won && stars < 3;
            // Extra lines under the reward; the card grows with them.
            bool streak = r.Bonus > 0, lost = r.Lost > 1; int lines = (streak || lost ? 1 : 0) + (r.Replay ? 1 : 0);
            float height = 950 + lines * 82 - (Save.Started ? 0 : 170), top = height / 2 - 70;

            Ui.Fill(root, new Color(0.06f, 0.09f, 0.26f, won ? 0.55f : 0.68f), true).gameObject.AddComponent<Juice>().FadeIn(0, 0.35f);
            if (won)
            {
                var rays = Ui.Picture(root, Ui.Rays, new Color(1f, 0.82f, 0.30f, 0.50f), Ui.Mid, new Vector2(0, top - 60), Vector2.one * 1900).gameObject.AddComponent<Juice>(); rays.Spin = 7; rays.FadeIn(0.15f, 0.5f);
            }
            card = Ui.Plate(root, "Panel", Color.white, Ui.Mid, new Vector2(0, -70), new Vector2(880, height), true).transform; card.gameObject.AddComponent<Juice>().Pop(0, 0.4f);
            var title = Ui.Text(root, won ? "VICTORY!" : "DEFEATED", 168, Color.white, Ui.Mid, new Vector2(0, top + (won ? 270 : 170)), new Vector2(1000, 190), true);
            title.enableVertexGradient = true;
            title.colorGradient = won ? new TMPro.VertexGradient(new Color(1f, 0.93f, 0.42f), new Color(1f, 0.93f, 0.42f), new Color(1f, 0.60f, 0.08f), new Color(1f, 0.60f, 0.08f))
                : new TMPro.VertexGradient(new Color(1f, 0.70f, 0.64f), new Color(1f, 0.70f, 0.64f), new Color(0.93f, 0.26f, 0.30f), new Color(0.93f, 0.26f, 0.30f));
            title.gameObject.AddComponent<Juice>().Pop(0.12f, 0.45f);
            sparks = Sparks.Create(root, Ui.Load("Star")); coins = Sparks.Create(root, Ui.Load("Coin"));

            if (won) Stars(r, w); else Advice(w);

            float at = won ? 0.55f + stars * 0.28f : 0.5f;
            var reward = Ui.Plate(card, "Badge", Ui.Night, Ui.Top, new Vector2(0, won ? -300 : -372), new Vector2(380, 96)).transform;
            var source = Ui.Icon(reward, "Coin", Ui.Left, new Vector2(-12, 0), 124).gameObject.AddComponent<Juice>(); source.Pop(at - 0.15f);
            var gain = Ui.Text(reward, "", 72, Color.white, Ui.Mid, new Vector2(40, 2), new Vector2(250, 86), true).gameObject.AddComponent<Counter>(); gain.Format = "+{0}"; gain.Set(0); gain.Run(earned, 0.5f, at - 0.1f);
            float y = won ? -412 : -484; var flame = new Color(0.88f, 0.31f, 0.06f);
            RectTransform Line() { var row = Ui.Node("Line", card, Ui.Top, new Vector2(0, y), new Vector2(760, 74)); row.gameObject.AddComponent<Juice>().Pop(at + 0.15f); y -= 82; return row; }
            if (r.Replay) Ui.Text(Line(), r.StarCoins > 0 ? "REPLAY 40%: +" + (earned - r.StarCoins) + "     NEW STARS: +" + r.StarCoins : "REPLAY PAYS 40%", 42, Ui.Ink, Ui.Mid, Vector2.zero, new Vector2(740, 56));
            if (streak || lost)
            {
                var row = Line(); var icon = Ui.Icon(row, "Flame", Ui.Left, new Vector2(70, 2), 84); if (lost) icon.color = new Color(0.55f, 0.56f, 0.64f);
                Ui.Text(row, lost ? "WIN STREAK LOST" : "WIN STREAK " + r.Streak + "   +" + r.Bonus + "%", 46, lost ? Ui.Ink : flame, Ui.Mid, new Vector2(46, 0), new Vector2(480, 60));
            }

            purse = Ui.Purse(root, Ui.TopRight, new Vector2(-28, -32), before, out purseCoin);
            coins.Fly(source.transform, purseCoin.transform, Mathf.Clamp(earned / 4, 4, 14), 78, at + 0.35f, () => { app.Sfx.Coin(); purseCoin.Punch(0.16f); });
            purse.Run(before + earned, 0.6f, at + 0.95f);
            Nudge(at + 0.3f);

            int next = won ? level + 1 : level;
            var go = Ui.Button(card, won ? "NEXT" : "TRY AGAIN", won ? 96 : 76, Ui.Green, Ui.Bottom, new Vector2(retry ? 0 : 82, 52), new Vector2(retry ? 460 : 600, 168), () => app.Go(() => app.Play(next)));
            var j = go.GetComponent<Juice>(); j.Pulse = 0.018f; j.PulseSpeed = 3.6f; j.Pop(at + 0.1f);
            Ui.IconButton(card, "Home", Ui.Blue, Ui.Bottom, new Vector2(-320, 60), 144, () => app.Go(() => app.Home(next)), out _).GetComponent<Juice>().Pop(at + 0.18f);
            // Replaying for more stars makes sense only when some are missing.
            if (retry) Ui.IconButton(card, "Retry", Ui.Mute, Ui.Bottom, new Vector2(320, 60), 144, () => app.Go(() => app.Play(level)), out _).GetComponent<Juice>().Pop(at + 0.18f);
        }

        void Stars(Reward r, World w)
        {
            int stars = r.Stars;
            for (int i = 0; i < 3; i++)
            {
                float size = i == 1 ? 290 : 230; var at = new Vector2((i - 1) * 250, i == 1 ? 128 : 66); int n = i;
                var slot = Ui.Icon(card, "StarEmpty", Ui.Top, at, size); slot.transform.localEulerAngles = new Vector3(0, 0, (1 - i) * 10);
                if (i >= stars) continue;
                var s = Ui.Icon(card, "Star", Ui.Top, at, size).gameObject.AddComponent<Juice>(); s.transform.localEulerAngles = slot.transform.localEulerAngles;
                s.Pop(0.45f + i * 0.28f, 0.3f);
                var cue = Ui.Node("Cue", card).gameObject.AddComponent<Juice>();
                cue.Pop(0.45f + i * 0.28f, 0.1f, () => { app.Sfx.Star(n); Haptics.Medium(); sparks.Burst(s.transform, 14, 1050, 62, Ui.Gold, Color.white); });
            }
            string time = "TIME " + Rating.Clock(r.Seconds), goal = stars < 3 ? "   3 STARS IN " + Rating.Clock(Rating.Limit(3, w.Def.ParTime)) : "   PERFECT!";
            Ui.Text(card, time + goal, 42, Ui.Brown, Ui.Top, new Vector2(0, -218), new Vector2(740, 56));
        }

        void Advice(World w)
        {
            Hud.Ribbon(card, "BATTLE TIP", Ui.Blue);
            string s = null;
            // The most useful advice is about what just happened.
            if (w.RushCharge >= 1) s = "Your Rush was ready! For 6 seconds it doubles training and speeds up your troops.";
            else if (w.Def.Boss) s = "The boss sends knights that count as two. Attack it from three sides at once!";
            else foreach (var t in w.Towers)
                if (t.Owner > World.Player && t.Kind == TowerKind.Cannon) { s = "Enemy cannons shoot your troops. Take them early or attack around them!"; break; }
                else if (t.Owner > World.Player && t.Kind == TowerKind.Mage) { s = "Mage towers slow your troops and training nearby. Capture them and they slow your enemies!"; break; }
            // Repeating one tip helps nobody, so every second defeat brings a general one.
            if (s == null || tip % 2 == 1) s = Tips[tip / 2 % Tips.Length];
            tip++;
            Ui.Text(card, s, 52, Ui.Ink, Ui.Top, new Vector2(0, -110), new Vector2(720, 230));
        }

        /// <summary>The nearest upgrade: a button when it is affordable, otherwise the coins still missing.</summary>
        void Nudge(float delay)
        {
            if (nudge != null) Object.Destroy(nudge.gameObject);
            if (!Save.Started || Save.Cheapest is not Upgrade u) return;
            int cost = Save.Cost(u), have = Save.Data.Coins; bool able = have >= cost; string name = u.ToString().ToUpperInvariant(), art = u.ToString();
            var size = new Vector2(740, 168); var at = new Vector2(0, 268); Transform face;
            if (able)
            {
                var b = Ui.Button(card, Ui.Paper, Ui.Bottom, at, size, () => Buy(u), out var f); face = f; nudge = b.transform;
                var price = Ui.Plate(face, "Badge", Ui.Green, Ui.Right, new Vector2(-28, 0), new Vector2(200, 72)).transform;
                Ui.Icon(price, "Coin", Ui.Left, new Vector2(14, 0), 56); Ui.Text(price, cost.ToString(), 42, Color.white, Ui.Mid, new Vector2(26, 1), new Vector2(120, 56), true);
            }
            else
            {
                nudge = Ui.Node("Goal", card, Ui.Bottom, at, size); face = nudge;
                const float full = 520; var bar = Ui.Plate(face, "Badge", Ui.Night, Ui.Left, new Vector2(170, -26), new Vector2(full + 10, 52)).transform;
                Ui.Plate(bar, "Badge", Ui.Gold, Ui.Left, new Vector2(5, 0), new Vector2(Mathf.Max(42, full * have / cost), 42));
                Ui.Text(bar, have + " / " + cost + " COINS", 34, Color.white, Ui.Mid, new Vector2(0, 1), new Vector2(400, 44), true);
            }
            Ui.Icon(face, art, Ui.Left, new Vector2(24, 0), 124);
            string next = name + " LV " + (Save.Level(u) + 1), gives = HomeScreen.Perks[(int)u].Replace('\n', ' '); var left = TMPro.TextAlignmentOptions.Left;
            if (able) Ui.Text(face, "UPGRADE READY!", 28, new Color(0.06f, 0.48f, 0.17f), Ui.Left, new Vector2(170, 46), new Vector2(320, 34), false, left);
            Ui.Text(face, next, able ? 44 : 38, Ui.Ink, Ui.Left, new Vector2(170, able ? 6 : 34), new Vector2(able ? 330 : 280, 50), false, left);
            Ui.Text(face, gives, able ? 36 : 32, Ui.Ink, able ? Ui.Left : Ui.Right, able ? new Vector2(170, -38) : new Vector2(-40, 34), new Vector2(able ? 330 : 250, 44), false, able ? left : TMPro.TextAlignmentOptions.Right);
            if (!nudge.TryGetComponent<Juice>(out var j)) j = nudge.gameObject.AddComponent<Juice>();
            j.Pop(delay);
        }

        void Buy(Upgrade u)
        {
            if (!Save.Buy(u)) return;
            app.Sfx.Level(); Haptics.Medium(); sparks.Burst(nudge, 18, 900, 52, Ui.Gold, Color.white); purse.Run(Save.Data.Coins, 0.35f); purseCoin.Punch(0.12f);
            Ui.Toast(u.ToString() + " is now level " + Save.Level(u) + "!"); Nudge(0.25f);
        }
    }
}
