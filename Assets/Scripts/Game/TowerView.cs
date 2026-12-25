using TMPro;
using TowerWar.Sim;
using UnityEngine;

namespace TowerWar.Game
{
    /// <summary>One tower on screen: its model for the current tier, moving part, guards, troop badge and charge pips.</summary>
    public class TowerView
    {
        static readonly int TeamId = Shader.PropertyToID("_Team"), FlashId = Shader.PropertyToID("_Flash"), ColorId = Shader.PropertyToID("_Color"), AuraId = Shader.PropertyToID("_Aura");
        const float GrowTime = 0.95f, ShrinkTime = 0.6f, SwapAt = 0.3f, BossScale = 1.35f, PipSize = 0.61f;
        /// <summary>The boss's entrance: the seal opens, the castle drops onto it, the crown follows.</summary>
        const float SealAt = 0.35f, DropAt = 0.75f, LandAt = 1.15f, CrownAt = 1.4f, CrownedAt = 1.85f;
        /// <summary>Towers widen with their tier. Two full ones still fit side by side at the least spacing of a level.</summary>
        static readonly float[] Sizes = { 1f, 1.08f, 1.18f, 1.3f };
        static readonly string[] Numbers = new string[(int)World.MaxUnits + 1];

        /// <summary>A squeeze when something happens to the tower, and a white flash. Both fade by themselves.</summary>
        public float Punch, Flash;
        public float Size => Sizes[tier - 1] * grand;
        /// <summary>Height grows half as much as width, so that a big tower does not hide the one behind it.</summary>
        float Rise => (1 + (Sizes[tier - 1] - 1) * 0.5f) * grand;
        public float Top => model.Top * Rise;
        /// <summary>How far behind its centre the tower hides the ground.</summary>
        public float Behind => (peak.y * High + peak.z * Deep) / Deep;
        /// <summary>True on the frame in which the boss's castle hits the ground.</summary>
        public bool Landed { get; private set; }

        readonly Tower t; readonly Transform root, body, part, badge; readonly MeshFilter bodyMesh, partMesh; readonly Material mat;
        readonly SpriteRenderer plate; readonly TextMeshPro label; readonly SpriteRenderer[] pips = new SpriteRenderer[3], rims = new SpriteRenderer[3];
        readonly GameObject field; readonly Material fieldMat; readonly Vector3 at; readonly int boss = -1; readonly Transform crown, seal; readonly Mesh crownMesh;
        TowerModel model; Color colour; int tier, shown = -1, owner;
        float morph, yaw, yawTo, yawSpeed, recoil, guards, grand = 1, entrance = 99; bool grew; readonly Fx fx;
        /// <summary>The highest point on screen of walls and moving part, from the tower's foot; and where the badge hangs.</summary>
        Vector3 peak, walls, hang; float nudge, nudgeTo, half = 0.28f;

        /// <summary>How much a step back and a step up move a point up the screen, along the line of sight to this tower.</summary>
        float Deep = 0.891f, High = 0.454f; Vector3 eye = new Vector3(0, 30, -15);

        /// <summary>Towers at the far end of the board are seen at a flatter angle, so they look taller.</summary>
        void Look(Vector3 from)
        {
            if ((from - eye).sqrMagnitude < 0.01f) return;
            eye = from; Vector3 d = from - at - Vector3.up * 1.5f; float len = Mathf.Sqrt(d.y * d.y + d.z * d.z); Deep = d.y / len; High = -d.z / len; walls = Highest(model.Outline, 0, default);
        }

        /// <param name="rank">Place in the order from the back of the board to the front.</param>
        public TowerView(Tower tower, Transform parent, Fx effects, int rank, bool isBoss)
        {
            t = tower; fx = effects; owner = t.Owner; colour = Art.Teams[owner]; tier = t.Tier; at = new Vector3(t.Pos.X, 0, t.Pos.Y);
            mat = Art.NewSolid(Art.Roof(owner)); Art.Dress(mat, owner);
            root = new GameObject("Tower " + t.Id).transform; root.SetParent(parent, false); root.position = at;
            bodyMesh = Part("Body", root); body = bodyMesh.transform; partMesh = Part("Part", body); part = partMesh.transform;
            if (isBoss)
            {
                boss = owner; grand = BossScale; entrance = 0;
                var c = Part("Crown", root); c.sharedMesh = crownMesh = Models.Crown; crown = c.transform; var s = Part("Emblem", root); s.sharedMesh = Models.Emblem; seal = s.transform; seal.localScale = Vector3.zero;
            }
            // Later stages are measured now, so that growing never costs a frame.
            for (int i = 1; i <= 4; i++) Models.Tower(t.Kind, i);
            Use(tier); hang = peak = Peak();

            // Badges nearer to the player always lie on top, plate, pips and number together.
            int order = 10 + rank * 4;
            badge = new GameObject("Badge").transform; badge.SetParent(root, false);
            plate = Sprite(badge, order); plate.drawMode = SpriteDrawMode.Sliced; plate.size = new Vector2(0.56f, 0.5f);
            label = new GameObject("Count").AddComponent<TextMeshPro>(); label.transform.SetParent(badge, false);
            label.font = Ui.Font; label.fontSharedMaterial = Ui.OutlineMaterial; label.fontSize = 4.1f; label.alignment = TextAlignmentOptions.Center;
            label.rectTransform.sizeDelta = new Vector2(2, 1); label.textWrappingMode = TextWrappingModes.NoWrap;
            label.GetComponent<MeshRenderer>().sortingOrder = order + 3;
            for (int i = 0; i < 3; i++)
            {
                rims[i] = Sprite(badge, order + 1); rims[i].transform.localScale = Vector3.one * (PipSize * 1.14f); rims[i].color = new Color(0.08f, 0.07f, 0.14f);
                pips[i] = Sprite(badge, order + 2); pips[i].transform.localScale = Vector3.one * PipSize;
            }

            if (t.Kind != TowerKind.Mage) return;
            field = new GameObject("Slow field", typeof(MeshFilter), typeof(MeshRenderer)); field.transform.SetParent(root, false);
            field.transform.localPosition = Vector3.up * 0.03f; field.transform.localScale = Vector3.one * World.SlowRange * 2;
            fieldMat = Art.NewMark(colour, 3); field.GetComponent<MeshFilter>().sharedMesh = Art.Quad; field.GetComponent<MeshRenderer>().sharedMaterial = fieldMat;
        }

        MeshFilter Part(string name, Transform parent)
        {
            var go = new GameObject(name, typeof(MeshFilter), typeof(MeshRenderer)); go.transform.SetParent(parent, false);
            go.GetComponent<MeshRenderer>().sharedMaterial = mat; return go.GetComponent<MeshFilter>();
        }

        static SpriteRenderer Sprite(Transform parent, int order)
        {
            var s = new GameObject("Sprite").AddComponent<SpriteRenderer>(); s.transform.SetParent(parent, false);
            s.sprite = Art.Badge; s.sortingOrder = order; return s;
        }

        void Use(int newTier)
        {
            tier = newTier; model = Models.Tower(t.Kind, tier); bodyMesh.sharedMesh = model.Body;
            var moving = model.Turret != null ? model.Turret : model.Spin;
            partMesh.sharedMesh = moving; part.gameObject.SetActive(moving != null); walls = Highest(model.Outline, 0, default);
        }

        /// <summary>Of all measured points near the middle, the one that reaches furthest up the screen.</summary>
        Vector3 Highest(Vector3[] points, float turn, Vector3 best)
        {
            float wide = Size, tall = Rise, c = Mathf.Cos(turn * Mathf.Deg2Rad), s = Mathf.Sin(turn * Mathf.Deg2Rad), top = best.y * High + best.z * Deep;
            foreach (var p in points)
            {
                float x = (p.x * c + p.z * s) * wide, y = p.y * tall, z = (p.z * c - p.x * s) * wide, up = y * High + z * Deep;
                // Corner turrets beside the badge do not matter.
                if (up > top && (points != model.Outline || Mathf.Abs(x) < 0.46f)) { top = up; best = new Vector3(0, y, z); }
            }
            return best;
        }

        Vector3 Peak()
        {
            var p = model.Moving.Length == 0 ? walls : Highest(model.Moving, model.Turret != null ? yaw : 0, walls);
            if (model.Spin != null && p != walls) p.y += 0.05f;
            return p;
        }

        /// <summary>Points the cannon at what it just shot.</summary>
        /// <returns>The mouth of the barrel.</returns>
        public Vector3 Shoot(Vector3 target)
        {
            Vector3 d = target - at; recoil = 1;
            // The barrel is modelled pointing at the camera, down the negative z axis.
            if (d.x * d.x + d.z * d.z > 0.001f) yawTo = Mathf.Atan2(-d.x, -d.z) * Mathf.Rad2Deg;
            // Most of the turn happens at once, so that the flash leaves the barrel and not the wall.
            yaw = Mathf.LerpAngle(yaw, yawTo, 0.7f); d.y = 0; d.Normalize();
            var b = model.Turret != null ? model.Turret.bounds : model.Body.bounds;
            return at + d * (Size * Mathf.Min(0.95f, Mathf.Max(0.5f, -b.min.z))) + Vector3.up * (Rise * (model.Turret != null ? Mathf.Lerp(b.min.y, b.max.y, 0.62f) : model.Top * 0.8f));
        }

        /// <param name="camera">Where the camera rests, without any shaking.</param>
        public void Draw(float dt, World w, Army army, Vector3 camera)
        {
            float now = Time.time; Look(camera);
            if (owner != t.Owner) ChangeHands();
            UpdateTier();
            Punch = Mathf.MoveTowards(Punch, 0, dt * 3.4f); Flash = Mathf.MoveTowards(Flash, 0, dt * 4); recoil = Mathf.MoveTowards(recoil, 0, dt * 5);
            float squeeze = Mathf.Sin(Punch * Mathf.PI) * 0.13f * Mathf.Min(1, Punch + 0.3f), wide = 1 + squeeze, tall = 1 - squeeze * 0.8f;
            if (morph > 0) Morph(dt, ref wide, ref tall);
            body.localScale = new Vector3(wide * Size, tall * Rise, wide * Size); peak = Peak();
            Landed = false; if (boss >= 0) Reign(dt, now);

            mat.SetFloat(FlashId, Mathf.Min(1, Flash));
            aura = Mathf.MoveTowards(aura, w.RushLeft > 0.3f && t.Owner == World.Player && w.Winner == 0 ? 1 : 0, dt * 4);
            if (aura > 0 || glowing) { glowing = aura > 0; mat.SetColor(AuraId, Color.Lerp(Art.Teams[World.Player], Color.white, 0.35f) * (aura * 0.28f)); }
            if (entrance >= LandAt) fx.Pedestal(at, Size, colour, t.Owner != World.Neutral);
            if (aura > 0) fx.BaseRing(at, Size, Art.Teams[World.Player], aura);
            if (tier == 4 && t.Owner != World.Neutral && dt > 0) fx.Glint(at, Top, dt);
            if (t.Chilled && Random.value < dt * 5) { float a = Random.value * 6.28f; fx.Frost(at + new Vector3(Mathf.Cos(a) * 0.9f * Size, Random.value * 0.8f, Mathf.Sin(a) * 0.9f * Size)); }

            if (model.Turret != null)
            {
                yaw = Mathf.SmoothDampAngle(yaw, yawTo, ref yawSpeed, 0.07f, 1500, Mathf.Max(dt, 0.0001f));
                var turn = Quaternion.Euler(0, yaw, 0);
                part.SetLocalPositionAndRotation(turn * new Vector3(0, 0, recoil * recoil * 0.13f), turn);
            }
            else if (model.Spin != null)
                part.SetLocalPositionAndRotation(new Vector3(0, 0.045f * Mathf.Sin(now * 1.7f + t.Id), 0), Quaternion.Euler(0, now * 40 + t.Id * 70, 0));

            DrawBadge(dt); DrawGuards(dt, now, army, w.Winner);
            if (field == null) return;
            field.SetActive(t.Owner != World.Neutral);
            var c = colour; c.a = 0.8f; fieldMat.SetColor(ColorId, c);
            if (t.Owner != World.Neutral && dt > 0) fx.Field(at, colour, World.SlowRange, dt);
        }

        /// <summary>Everything that shows the owner changes on one frame, hidden by the flash: walls, roof, stage, badge and guards.</summary>
        void ChangeHands()
        {
            owner = t.Owner; colour = Art.Teams[owner]; mat.SetColor(TeamId, Art.Roof(owner)); Art.Dress(mat, owner);
            if (boss >= 0) grand = owner == boss ? BossScale : 1;
            grew = false; morph = 1 - SwapAt; Use(next = t.Tier); hang = peak = Peak(); guards = 1; Flash = 1;
        }

        /// <summary>The boss's seal, castle and crown, which are gone once somebody takes his seat.</summary>
        void Reign(float dt, float now)
        {
            float before = entrance; entrance += dt; bool rules = owner == boss;
            crown.gameObject.SetActive(rules && entrance >= CrownAt); seal.gameObject.SetActive(rules); body.gameObject.SetActive(entrance >= DropAt); badge.gameObject.SetActive(entrance >= LandAt);
            if (!rules) { body.localPosition = Vector3.zero; return; }
            float open = Mathf.Clamp01((entrance - SealAt) / 0.35f), back = open - 1; open = 1 + 2.4f * back * back * back + 1.4f * back * back;
            seal.SetLocalPositionAndRotation(Vector3.up * 0.012f, Quaternion.Euler(0, (1 - Mathf.Clamp01(open)) * 120, 0)); seal.localScale = new Vector3(open, 1, open) * BossScale;
            float fall = Mathf.Clamp01((entrance - DropAt) / (LandAt - DropAt)); body.localPosition = Vector3.up * (9 * (1 - fall * fall));
            if (before < LandAt && entrance >= LandAt) { Landed = true; Punch = 1.2f; fx.Slam(at, Size, Art.Teams[owner]); }
            float drop = Mathf.Clamp01((entrance - CrownAt) / (CrownedAt - CrownAt)); drop = 1 - (1 - drop) * (1 - drop);
            float roof = 0; foreach (var p in model.Outline) if (Mathf.Abs(p.x) < 0.4f && Mathf.Abs(p.z) < 0.4f) roof = Mathf.Max(roof, p.y);
            crownBase = roof * Rise + 0.12f + 0.05f * Mathf.Sin(now * 1.8f);
            crown.SetLocalPositionAndRotation(new Vector3(0, crownBase + 3 * (1 - drop), 0), Quaternion.Euler(0, now * 24 + 360 * drop, 0));
            if (before < CrownedAt && entrance >= CrownedAt) { fx.Crowned(at + Vector3.up * (crownBase + 0.2f)); Punch = Mathf.Max(Punch, 0.4f); }
            // Above the crown the badge would slip under the HUD, so it hangs at the castle gate instead.
            crowned = new Vector3(0, 0.2f, -1.2f);
        }
        float crownBase; Vector3 crowned;

        void UpdateTier()
        {
            if (morph > 0 || t.Tier == tier) return;
            grew = t.Tier > tier; morph = 1; next = t.Tier; fx.Build(at, grew);
        }
        int next; float aura; bool glowing;

        /// <summary>The old stage crouches and shakes in its dust; the new one springs out of the ground.</summary>
        void Morph(float dt, ref float wide, ref float tall)
        {
            float before = 1 - morph; morph = Mathf.Max(0, morph - dt / (grew ? GrowTime : ShrinkTime)); float p = 1 - morph;
            if (before < SwapAt && p >= SwapAt)
            {
                Use(next);
                if (grew) { Flash = 0.8f; fx.Raise(at, Top, Art.Teams[t.Owner], tier == 4); } else Flash = 0.15f;
            }
            if (p < SwapAt)
            {
                float k = p / SwapAt, shake = 0.05f * k * Mathf.Sin(p * 90);
                wide += (grew ? 0.16f : 0.08f) * k * k + shake; tall -= (grew ? 0.42f : 0.22f) * k * k; return;
            }
            float q = (p - SwapAt) / (1 - SwapAt), spring = Mathf.Exp(-4.6f * q) * Mathf.Cos(q * 13f) * (1 - q);
            wide += (grew ? 0.22f : 0.10f) * spring; tall -= (grew ? 0.62f : 0.25f) * spring;
        }

        float Lift => t.Owner == World.Player ? 0.42f : 0.27f;

        /// <summary>Where the badge would hang without giving way, projected through the camera onto the board.</summary>
        Vector2 Spot { get { Vector3 p = at + hang + new Vector3(0, High, Deep) * Lift, d = p - eye; p += d * (p.y / (eye.y - p.y)); return new Vector2(p.x, p.z); } }
        /// <summary>Half the size of badge and pips, laid onto the board in the same way.</summary>
        Vector2 Extent => new Vector2(half, (t.Owner == World.Player ? 0.33f : 0.23f) / Deep) * 1.06f;

        /// <summary>Moves badges sideways off the doors and banners of the towers behind them, and off each other.</summary>
        public static void Settle(System.Collections.Generic.List<TowerView> all, float dt)
        {
            foreach (var v in all)
            {
                Vector2 c = v.Spot, e = v.Extent; float shift = 0;
                for (int pass = 0; pass < 2; pass++)
                    foreach (var o in all)
                    {
                        if (o == v) continue;
                        // Door and banner: the front of the neighbour, from its step up to the middle of the wall.
                        Avoid(ref shift, c, e, new Vector2(o.at.x, o.at.z - 0.25f * o.Size), new Vector2(0.27f, 0.50f) * o.Size, 0.02f);
                        // Of two badges that touch, both give way by half.
                        Avoid(ref shift, c, e, o.Spot + new Vector2(o.nudgeTo * 0.5f, 0), o.Extent, 0.04f);
                    }
                v.nudgeTo = Mathf.Clamp(shift, -0.55f, 0.55f); v.nudge = Mathf.Lerp(v.nudge, v.nudgeTo, 1 - Mathf.Exp(-8 * dt));
            }
        }

        static void Avoid(ref float shift, Vector2 c, Vector2 e, Vector2 thing, Vector2 room, float gap)
        {
            if (Mathf.Abs(c.y - thing.y) >= e.y + room.y) return;
            float d = c.x + shift - thing.x, need = e.x + room.x + gap - Mathf.Abs(d); if (need > 0) shift += d >= 0 ? need : -need;
        }

        public void Hang(float dt, Transform camera)
        {
            hang = Vector3.Lerp(hang, boss >= 0 && owner == boss && entrance >= CrownAt ? crowned : peak, 1 - Mathf.Exp(-12 * dt));
            // Slightly nearer to the camera than the tower it belongs to, so that no roof can cover it.
            Vector3 p = at + hang + camera.up * Lift + camera.right * nudge; const float near = 0.04f;
            badge.SetPositionAndRotation(Vector3.Lerp(p, camera.position, near), camera.rotation);
            badge.localScale = Vector3.one * ((1 - near) * (1 + 0.16f * Mathf.Sin(Mathf.Clamp01(Punch) * Mathf.PI)));
        }

        void DrawBadge(float dt)
        {
            // Neutral grey is darkened a little so the white number stands out as well as it does on faction colours.
            plate.color = t.Owner == World.Neutral ? colour * new Color(0.72f, 0.72f, 0.74f, 1) : colour;
            int n = Mathf.Clamp(Mathf.FloorToInt(t.Units), 0, Numbers.Length - 1);
            if (n != shown)
            {
                shown = n; label.text = Numbers[n] ??= n == Numbers.Length - 1 ? "MAX" : n.ToString();
                plate.size = new Vector2(n == Numbers.Length - 1 ? 1.12f : n > 9 ? 0.74f : 0.56f, 0.5f); half = plate.size.x * 0.5f - 0.03f;
            }
            // One pip per charge the player's tower can launch; gold ones are still free.
            int count = t.Owner == World.Player ? t.MaxLinks : 0;
            for (int k = 0; k < 3; k++)
            {
                rims[k].enabled = pips[k].enabled = k < count;
                if (k >= count) continue;
                rims[k].transform.localPosition = pips[k].transform.localPosition = new Vector3((k - (count - 1) * 0.5f) * 0.27f, -0.28f, 0);
                pips[k].color = k < t.Links.Count ? new Color(0.42f, 0.48f, 0.66f) : Ui.Gold;
            }
        }

        void DrawGuards(float dt, float now, Army army, int winner)
        {
            if (owner == World.Neutral || entrance < LandAt) return;
            guards = Mathf.MoveTowards(guards, 1, dt * 2.5f); bool cheer = winner != 0 && (owner == World.Player) == (winner == World.Player);
            var kind = World.UnitOf(t.Kind); float x = Size * (kind == UnitKind.Cavalry ? 0.94f : 0.84f), size = Mathf.SmoothStep(0, 1, guards);
            army.Guard(kind, owner, at + new Vector3(x, 0, -0.5f * Size), 168, size, now * 2.4f + t.Id, cheer, t.Id * 2);
            if (tier > 1) army.Guard(kind, owner, at + new Vector3(-x, 0, -0.5f * Size), 192, size, now * 2.4f + t.Id + 2, cheer, t.Id * 2 + 1);
        }

        public void Dispose() { Object.Destroy(mat); if (fieldMat != null) Object.Destroy(fieldMat); }
    }
}
