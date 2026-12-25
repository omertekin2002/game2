using System.Collections.Generic;
using TowerWar.Sim;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering.Universal;
using EventType = TowerWar.Sim.EventType;

namespace TowerWar.Game
{
    /// <summary>Shows one World and turns touches into orders.</summary>
    public class Battle : MonoBehaviour
    {
        static readonly int ColorId = Shader.PropertyToID("_Color"), PhaseId = Shader.PropertyToID("_Phase"), BadId = Shader.PropertyToID("_Bad"), RushId = Shader.PropertyToID("_Rush"), EdgeId = Shader.PropertyToID("_Edge"), AuraId = Shader.PropertyToID("_Aura"), BladeId = Shader.PropertyToID("_Blade");
        /// <summary>How far the mesh of a road reaches beyond its edge, for the casing and the glow.</summary>
        const float Glow = 0.12f;
        const float Step = 1f / 60f;

        class PathView { public GameObject Go; public Mesh Mesh; public float Grow, Fade = 1, Length; public int Team, Version; public Vector4 Quiet; public readonly Vector3[] Line = new Vector3[LaneShape.Points]; }

        public World World { get; private set; }
        public bool Paused;
        public Commander AutoPlayer;
        public System.Action<bool> Finished;
        public int Soldiers { get { int n = 0; foreach (var lane in World.Lanes) n += lane.Count; return n; } }

        Camera cam; Sfx sfx; Fx fx; Army army; LaneMap lanes;
        readonly List<TowerView> views = new List<TowerView>();
        readonly Dictionary<Link, PathView> paths = new Dictionary<Link, PathView>();
        readonly List<Link> stale = new List<Link>(); readonly List<PathView> dying = new List<PathView>(); readonly Stack<PathView> spare = new Stack<PathView>();
        readonly Material[] roads = new Material[Art.Teams.Length], heads = new Material[Art.Teams.Length]; readonly Material[][] looks = new Material[Art.Teams.Length][]; Material aimMat, trail; float flow, rush, gloom, show; int salvo;
        PathView aim; MeshRenderer sourceRing, targetRing; LineRenderer swipe; Transform hand; Material handMat;
        int finger; bool mouse, swiped, taught; readonly int[] seen = new int[16]; float nextMagic; int pushSeen;
        Tower dragFrom; bool swiping, over; Vector3 lastSwipe; float acc, endTimer; Vector3 camHome; int lastW, lastH;

        public void Begin(LevelDef def, PlayerPerks perks, Camera camera, Sfx audio)
        {
            cam = camera; sfx = audio;
            World = new World(def, perks, System.Environment.TickCount & 0xffff);
            var theme = Art.ThemeFor(def.Number); cam.transform.rotation = Tilt;
            fx = new Fx(theme, Tilt); lanes = new LaneMap(World); army = new Army(fx, lanes);
            Art.UseTheme(theme); cam.backgroundColor = theme.Ground;
            BuildLand(theme, def);
            foreach (var t in World.Towers)
            {
                int rank = 0; foreach (var o in World.Towers) if (o.Pos.Y > t.Pos.Y || o.Pos.Y == t.Pos.Y && o.Id < t.Id) rank++;
                views.Add(new TowerView(t, transform, fx, rank, def.Boss && t.Kind == TowerKind.Fortress && t.Owner > World.Player));
            }
            // One layer per side, so that crossings never flicker; the player's charges lie on top.
            for (int i = 0; i < roads.Length; i++) { roads[i] = Art.NewMark(Art.Teams[i], 0); roads[i].renderQueue = i == World.Player ? 2446 : 2440 + i; heads[i] = Art.NewMark(Art.Teams[i], 6); looks[i] = new[] { roads[i], heads[i] }; }
            roads[World.Player].SetFloat(EdgeId, 1);
            aimMat = Art.NewMark(Color.white, 0); aimMat.renderQueue = 2448; aimMat.SetFloat(EdgeId, 1); aim = MakePath(new[] { aimMat }); aim.Go.SetActive(false);
            sourceRing = MakeRing(1); targetRing = MakeRing(4);
            swipe = new GameObject("Swipe").AddComponent<LineRenderer>();
            swipe.transform.SetParent(transform, false);
            swipe.sharedMaterial = trail = Art.NewMark(Color.Lerp(Art.Teams[1], Color.white, 0.25f), 5); swipe.positionCount = 0; swipe.numCapVertices = 0;
            swipe.widthCurve = new AnimationCurve(new Keyframe(0, 0), new Keyframe(0.8f, 0.34f), new Keyframe(1, 0.05f));
            swipe.startColor = new Color(1, 1, 1, 0.1f); swipe.endColor = Color.white; swipe.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            if (def.Number <= 3) hand = MakeHand();
            // A finger still down from the last screen gives no orders here.
            PollTouch(false); FitCamera();
        }

        GameObject NewObject(string n, Mesh m, Material mat)
        {
            var go = new GameObject(n, typeof(MeshFilter), typeof(MeshRenderer));
            go.transform.SetParent(transform, false);
            go.GetComponent<MeshFilter>().sharedMesh = m; go.GetComponent<MeshRenderer>().sharedMaterial = mat;
            return go;
        }

        static Vector3 P(V2 p, float y = 0) => new Vector3(p.X, y, p.Y);

        void BuildLand(Theme theme, LevelDef def)
        {
            var ground = Models.Env(theme, "Ground"); var water = Models.Env(theme, "Water");
            if (ground != null) NewObject("Ground", ground, Art.Scenery);
            else NewObject("Board", board = Art.Board(theme, def), Art.Scenery);
            if (water != null) NewObject("Water", water, Resources.Load<Material>("Water"));

            var rng = new System.Random(def.Number * 131 + 7); int variant = rng.Next(3);
            foreach (var r in def.Rocks)
            {
                var mesh = Models.Env(theme, "Rock_" + (char)('A' + variant++ % 3)) ?? Models.Env(theme, "Rock_A");
                if (mesh == null) break;
                var rock = NewObject("Rock", mesh, Art.Scenery).transform;
                rock.SetPositionAndRotation(P(r.Pos), Quaternion.Euler(0, rng.Next(360), 0)); rock.localScale = Vector3.one * r.Radius;
            }
        }
        Mesh board;

        PathView MakePath(Material[] mats)
        {
            if (spare.Count > 0) { var old = spare.Pop(); old.Go.SetActive(true); old.Go.GetComponent<MeshRenderer>().sharedMaterials = mats; old.Grow = 0; old.Fade = 1; return old; }
            var p = new PathView { Mesh = new Mesh { name = "Road" } }; p.Mesh.MarkDynamic();
            p.Go = NewObject("Road", p.Mesh, null); p.Go.GetComponent<MeshRenderer>().sharedMaterials = mats; return p;
        }

        MeshRenderer MakeRing(int shape)
        {
            var r = NewObject("Ring", Art.Quad, Art.NewMark(Color.white, shape)).GetComponent<MeshRenderer>();
            r.gameObject.SetActive(false); return r;
        }

        Transform MakeHand()
        {
            var go = NewObject("Hand", Art.Quad, handMat = Art.NewMark(new Color(1, 1, 1, 0.9f), 2));
            go.transform.localScale = Vector3.one * 0.7f; return go.transform;
        }

        static readonly Quaternion Tilt = Quaternion.Euler(63, 0, 0);
        const int Points = LaneShape.Points;
        static readonly Vector3[] corners = new Vector3[Points * 2]; static readonly Vector2[] marks = new Vector2[Points * 2]; static readonly Vector4[] sizes = new Vector4[Points * 2], quiets = new Vector4[Points * 2]; static int[] ribbon;

        /// <summary>A ribbon a little larger than the road: the shader draws the kerb, the arrowhead and the glow outside them.</summary>
        static void Lay(PathView p, float width, float fade)
        {
            var line = p.Line; float half = LaneMap.HeadHalf + Glow, s = 0;
            for (int i = 0; i < Points; i++)
            {
                Vector3 d = line[Mathf.Min(i + 1, Points - 1)] - line[Mathf.Max(i - 1, 0)]; d = d.sqrMagnitude > 1e-8f ? d.normalized : Vector3.forward;
                if (i > 0) s += (line[i] - line[i - 1]).magnitude;
                float extra = i == 0 ? -Glow : i == Points - 1 ? Glow : 0; Vector3 side = new Vector3(-d.z, 0, d.x) * half, at = line[i] + d * extra + Vector3.up * 0.03f;
                corners[i * 2] = at - side; corners[i * 2 + 1] = at + side; marks[i * 2] = new Vector2(s + extra, -half); marks[i * 2 + 1] = new Vector2(s + extra, half);
            }
            p.Length = s; var size = new Vector4(s, width, fade, LaneMap.HeadHalf * Mathf.Clamp01(s / 0.7f + 0.2f));
            for (int i = 0; i < Points * 2; i++) { sizes[i] = size; quiets[i] = p.Quiet; }
            p.Mesh.SetVertices(corners); p.Mesh.SetUVs(0, marks); p.Mesh.SetUVs(1, sizes); p.Mesh.SetUVs(2, quiets);
            if (ribbon == null) { ribbon = new int[(Points - 1) * 6]; for (int i = 0, k = 0; i < Points - 1; i++) { int v = i * 2; ribbon[k++] = v; ribbon[k++] = v + 1; ribbon[k++] = v + 3; ribbon[k++] = v; ribbon[k++] = v + 3; ribbon[k++] = v + 2; } }
            if (p.Mesh.GetIndexCount(0) == 0) p.Mesh.SetTriangles(ribbon, 0);
            p.Mesh.RecalculateBounds();
        }

        static readonly Vector4 Loud = new Vector4(-9, 0.01f, -9, 0.01f);

        /// <summary>Pulls the camera back until the whole board fits between the HUD bars on any screen shape.</summary>
        void FitCamera()
        {
            lastW = Screen.width; lastH = Screen.height;
            cam.fieldOfView = 32; cam.transform.rotation = Tilt;
            Vector3 focus = Vector3.zero;
            for (float dist = 14; dist < 70; dist += 0.4f)
            {
                cam.transform.position = focus - cam.transform.forward * dist;
                float lo = cam.WorldToViewportPoint(new Vector3(0, 0, -6.9f)).y, hi = cam.WorldToViewportPoint(new Vector3(0, 1.5f, 6.9f)).y;
                float left = cam.WorldToViewportPoint(new Vector3(-4.55f, 0, -6.6f)).x;
                if (left >= 0.01f && hi - lo <= 0.75f)
                {
                    // Centre the board in the band between the top bar and the rush button.
                    float shift = ((lo + hi) * 0.5f - 0.495f) * 2 * dist * Mathf.Tan(16 * Mathf.Deg2Rad);
                    cam.transform.position += cam.transform.up * shift;
                    break;
                }
            }
            camHome = cam.transform.position;
            // Clip and cast shadows only where the board is, which spends the whole shadow map on it.
            cam.nearClipPlane = Mathf.Max(1, Vector3.Dot(new Vector3(0, 3, -11) - camHome, cam.transform.forward));
            cam.farClipPlane = Vector3.Dot(new Vector3(0, -2, 34) - camHome, cam.transform.forward);
            if (UniversalRenderPipeline.asset != null) UniversalRenderPipeline.asset.shadowDistance = Vector3.Distance(camHome, new Vector3(5, 0, 11));
        }

        void Update()
        {
            if (World == null) return;
            if (Screen.width != lastW || Screen.height != lastH) FitCamera();
            float dt = Mathf.Min(Time.deltaTime, 0.1f);
            HandleInput(!Paused && !over && AutoPlayer == null);
            if (!Paused)
            {
                // Once the battle is decided the soldiers stand where the last step left them.
                if (World.Winner == 0) acc += dt; else acc = Step;
                while (World.Winner == 0 && acc >= Step) { acc -= Step; AutoPlayer?.Tick(Step); World.Step(Step); }
                if (AutoPlayer != null) World.TryRush();
                foreach (var e in World.Events) React(e);
                World.Events.Clear();
            }
            float live = Paused ? 0 : dt;
            rush = Mathf.MoveTowards(rush, World.RushLeft > 0.3f && World.Winner == 0 ? 1 : 0, live * 4); army.Rush = rush;
            var soldier = Art.Solid(World.Player); soldier.SetColor(AuraId, Color.Lerp(Art.Teams[World.Player], Color.white, 0.2f) * (rush * 0.18f));
            soldier.SetColor(BladeId, new Color(0.80f, 1f, 1f, rush * (0.92f + 0.08f * Mathf.Sin(Time.time * 11))));
            foreach (var v in views)
            {
                v.Draw(dt, World, army, camHome);
                if (v.Landed && AutoPlayer == null) { sfx.Cannon(); Haptics.Heavy(); }
            }
            lanes.Update(World, views, dt); army.March(World, live, acc / Step); army.Draw(live);
            DrawPaths(dt, live); DrawAim(); DrawSwipe(dt); AnimateHand();
            if (over) Aftermath(live);
            // Effects play out even when the battle is paused, as the towers do.
            fx.Tick(dt, Time.time);
            cam.transform.position = camHome + (Vector3)(Random.insideUnitCircle * fx.Shake * fx.Shake * 0.5f);
            TowerView.Settle(views, dt); foreach (var v in views) v.Hang(dt, cam.transform);

            if (World.Winner != 0 && !over)
            {
                over = true; bool won = World.Winner == World.Player; endTimer = won ? 2.1f : 1.6f; CancelDrag();
                foreach (var t in World.Towers) if (won && t.Owner == World.Player) fx.Triumph(P(t.Pos), Art.Teams[1]);
                if (won) { sfx.Win(); Haptics.Success(); } else { sfx.Lose(); fx.Shake = 0.7f; }
            }
            if (over && endTimer > 0 && (endTimer -= dt) <= 0) Finished?.Invoke(World.Winner == World.Player);
        }

        static readonly Color[] party = { new Color(0.25f, 0.65f, 1f), new Color(1f, 0.78f, 0.15f), new Color(1f, 0.35f, 0.55f), new Color(0.4f, 0.95f, 0.5f), new Color(0.75f, 0.45f, 1f) };
        readonly Vector4[] rockets = new Vector4[5];

        /// <summary>Fireworks over a victory, which go on behind the result card; ash and fading colour after a defeat.</summary>
        void Aftermath(float dt)
        {
            if (dt <= 0) return;
            show += dt;
            if (World.Winner != World.Player)
            {
                gloom = Mathf.MoveTowards(gloom, 0.72f, dt * 0.8f); Art.Gloom(gloom);
                if (Random.value < dt * 16) { var t = World.Towers[Random.Range(0, World.Towers.Count)]; if (t.Owner != World.Neutral && show < 5) fx.Smoulder(P(t.Pos), 1.4f); }
                return;
            }
            const float flight = 0.42f;
            for (int i = 0; i < rockets.Length; i++)
            {
                var k = rockets[i]; if (k.w <= 0) continue;
                k.w -= dt; rockets[i] = k; if (k.w <= 0) fx.Firework(k, party[(salvo + i) % party.Length]);
            }
            if (show > 9 || show < salvo * 0.26f) return;
            int slot = salvo % rockets.Length; salvo++;
            var at = new Vector3(Random.Range(-3.4f, 3.4f), 2.5f, salvo % 2 == 0 ? Random.Range(1.5f, 5.5f) : Random.Range(-4.5f, 1.5f));
            rockets[slot] = new Vector4(at.x, at.y, at.z, flight); fx.Rocket(at, flight);
        }

        void React(SimEvent e)
        {
            switch (e.Type)
            {
                case EventType.Arrive:
                    var v = views[e.Tower]; v.Punch = Mathf.Max(v.Punch, 0.35f);
                    if (e.Owner != e.PrevOwner) v.Flash = Mathf.Max(v.Flash, 0.16f);
                    var gate = army.Enter(e.Tower, e.Owner, P(e.Pos), out var into); fx.Gate(gate, into, Art.Teams[e.Owner], e.Owner != e.PrevOwner);
                    if (e.Owner == World.Player) sfx.Pop();
                    break;
                case EventType.Clash:
                    army.Clash(e, P(e.Pos), P(e.Dir)); sfx.Clash();
                    break;
                case EventType.Capture:
                    views[e.Tower].Punch = 0.6f;
                    fx.Capture(P(e.Pos), views[e.Tower].Size, views[e.Tower].Top, Art.Teams[e.Owner], e.Owner == World.Player);
                    if (e.Owner == World.Player) { sfx.Capture(); Haptics.Medium(); fx.Shake = Mathf.Max(fx.Shake, 0.5f); }
                    else if (e.PrevOwner == World.Player) { sfx.Lost(); Haptics.Heavy(); fx.Shake = 0.75f; }
                    break;
                case EventType.LevelUp:
                    if (e.Owner == World.Player) sfx.Level();
                    break;
                case EventType.CannonShot:
                {
                    // The rules strike at once; on screen the ball needs a moment, so aim where the target will be by then.
                    float flight = 0.12f + 0.045f * V2.Dist(e.Pos, World.Towers[e.Tower].Pos), pace = World.SpeedOf(e.PrevUnit, e.PrevOwner, false);
                    Vector3 hit = army.Shot(e, P(e.Pos), P(e.Dir), pace, flight);
                    fx.Cannon(views[e.Tower].Shoot(hit), hit, flight, Art.Teams[e.Owner]); sfx.Cannon();
                    break;
                }
                case EventType.LinkMade:
                    if (e.Owner == World.Player) { sfx.Link(); Haptics.Light(); views[e.Tower].Punch = 0.6f; }
                    var kind = World.Towers[e.Tower].Kind;
                    if (kind == TowerKind.Stable) sfx.Gallop(); else if (kind == TowerKind.Mage) sfx.Magic();
                    break;
                case EventType.Slowed:
                    // Soldiers wade in all the time, so the field hums only now and then.
                    if (Time.time >= nextMagic) { nextMagic = Time.time + 2.5f; sfx.Magic(); }
                    break;
                case EventType.FinalPush:
                    int bit = e.Owner == World.Player ? 1 : 2;
                    if ((pushSeen & bit) == 0 && AutoPlayer == null) Ui.Toast(bit == 1 ? "Final push! Your attacks speed up!" : "The enemy is closing in!");
                    pushSeen |= bit;
                    break;
                case EventType.LinkCut: if (e.Owner == World.Player) sfx.Cut(); break;
                case EventType.RushStart:
                    sfx.Rush(); fx.Shake = 0.6f;
                    foreach (var t in World.Towers) if (t.Owner == World.Player) fx.RushStart(P(t.Pos), views[t.Id].Size, Art.Teams[1]);
                    fx.SpeedLines(Art.Teams[1]);
                    break;
            }
        }

        void DrawPaths(float dt, float live)
        {
            // Arrows are moved by hand, so that they speed up in a rush without jumping.
            flow = Mathf.Repeat(flow + live * 0.95f, 56);
            for (int i = 1; i < roads.Length; i++) roads[i].SetFloat(PhaseId, flow);
            rushFlow = Mathf.Repeat(rushFlow + live * rush * 1.5f, 56);
            roads[World.Player].SetFloat(PhaseId, flow + rushFlow); roads[World.Player].SetFloat(RushId, rush);

            stale.Clear();
            foreach (var kv in paths) if (!kv.Key.From.Links.Contains(kv.Key)) stale.Add(kv.Key);
            foreach (var l in stale) { var p = paths[l]; dying.Add(p); fx.Crumble(p.Line, p.Length, Art.Teams[p.Team]); paths.Remove(l); }
            for (int i = dying.Count - 1; i >= 0; i--)
            {
                var p = dying[i]; p.Fade -= dt * 5;
                if (p.Fade > 0) { Lay(p, LaneMap.Width * (0.4f + 0.6f * p.Fade), p.Fade); continue; }
                p.Go.SetActive(false); spare.Push(p); dying[i] = dying[dying.Count - 1]; dying.RemoveAt(dying.Count - 1);
            }
            foreach (var t in World.Towers)
                foreach (var l in t.Links)
                {
                    if (!paths.TryGetValue(l, out var p)) { paths[l] = p = MakePath(looks[t.Owner]); p.Team = t.Owner; }
                    var shape = lanes.Get(t.Id, l.To.Id); if (shape == null || p.Grow >= 1 && p.Version == shape.Version) continue;
                    p.Grow = Mathf.Min(1, p.Grow + dt * 4.5f); p.Version = shape.Version; p.Quiet = shape.Quiet;
                    float e = 1 - (1 - p.Grow) * (1 - p.Grow);
                    for (int i = 0; i < Points; i++) p.Line[i] = shape.At(shape.Length * e * i / (Points - 1), out _);
                    Lay(p, LaneMap.Width, 1);
                }
        }
        float rushFlow;

        static void Drop(PathView p) { Destroy(p.Go); Destroy(p.Mesh); }

        // ---- Input ----

        Vector3 Ground(Vector2 screen)
        {
            var ray = cam.ScreenPointToRay(screen);
            return ray.origin - ray.direction * (ray.origin.y / ray.direction.y);
        }

        /// <summary>Accepts touches on either the base or the body of a tower, which leans up the screen.</summary>
        Tower Pick(Vector3 g, float radius)
        {
            Tower best = null; float bd = radius;
            foreach (var t in World.Towers)
            {
                float d = V2.DistToSegment(new V2(g.x, g.z), t.Pos, t.Pos + new V2(0, 0.7f));
                if (d < bd) { bd = d; best = t; }
            }
            return best;
        }

        void HandleInput(bool live)
        {
            if (!live) { finger = 0; mouse = false; CancelDrag(); }
            if (PollTouch(live) || Mouse.current == null) return;
            Vector2 pos = Mouse.current.position.ReadValue(); var button = Mouse.current.leftButton;
            if (live && button.wasPressedThisFrame && !Ui.Blocks(pos)) { mouse = true; Press(pos); }
            if (!mouse) return;
            if (button.isPressed) Drag(pos); else { mouse = false; Release(pos); }
        }

        /// <summary>
        /// Follows one finger from its first contact to its end and ignores the others. A touch counts as new when its slot
        /// shows an unknown id, so even a flick that begins and ends within one frame is seen.
        /// </summary>
        /// <returns>Whether a finger is giving orders, so the mouse must not.</returns>
        bool PollTouch(bool live)
        {
            var screen = Touchscreen.current;
            if (screen == null) return false;
            bool active = finger != 0, found = false; int fresh = -1, n = Mathf.Min(seen.Length, screen.touches.Count);
            for (int i = 0; i < n; i++)
            {
                var touch = screen.touches[i]; int id = touch.touchId.ReadValue();
                if (id != 0 && id == finger) { found = true; Follow(touch); }
                else if (id != 0 && id != seen[i] && fresh < 0 && touch.phase.ReadValue() != UnityEngine.InputSystem.TouchPhase.Canceled) fresh = i;
                seen[i] = id;
            }
            if (active && !found) { finger = 0; CancelDrag(); }
            // A thumb that merely rests on the board gives way to a finger that means something.
            if (!live || fresh < 0 || finger != 0 && !(swiping && !swiped)) return active;
            var next = screen.touches[fresh]; Vector2 start = next.startPosition.ReadValue();
            if (Ui.Blocks(start)) return active;
            CancelDrag(); finger = next.touchId.ReadValue(); Press(start); Follow(next);
            return true;
        }

        void Follow(UnityEngine.InputSystem.Controls.TouchControl touch)
        {
            var phase = touch.phase.ReadValue(); Vector2 pos = touch.position.ReadValue();
            if (phase == UnityEngine.InputSystem.TouchPhase.Canceled) { finger = 0; CancelDrag(); }
            else if (phase == UnityEngine.InputSystem.TouchPhase.Ended) { finger = 0; Release(pos); }
            else Drag(pos);
        }

        public void Press(Vector2 pos)
        {
            Vector3 g = Ground(pos); var t = Pick(g, 0.95f);
            if (t != null && t.Owner == World.Player) { dragFrom = t; views[t.Id].Punch = 0.6f; }
            else { swiping = true; swiped = false; lastSwipe = g; swipe.positionCount = 0; }
            aimPoint = g;
        }

        Vector3 aimPoint;

        public void Drag(Vector2 pos)
        {
            Vector3 g = Ground(pos); aimPoint = g;
            if (dragFrom != null && dragFrom.Owner != World.Player) CancelDrag();
            if (!swiping || (g - lastSwipe).sqrMagnitude < 0.01f) return;
            swiped = true;
            V2 a = new V2(lastSwipe.x, lastSwipe.z), b = new V2(g.x, g.z);
            foreach (var t in World.Towers)
            {
                if (t.Owner != World.Player) continue;
                for (int i = t.Links.Count - 1; i >= 0; i--)
                    if (paths.TryGetValue(t.Links[i], out var road) && Crosses(road, a, b))
                    {
                        fx.Cut(g, (g - lastSwipe).normalized, Art.Teams[World.Player]);
                        World.Cut(t.Links[i]); taught |= World.Def.Number == 3;
                    }
            }
            lastSwipe = g;
            if (swipe.positionCount > 14)
            {
                for (int i = 1; i < swipe.positionCount; i++) swipe.SetPosition(i - 1, swipe.GetPosition(i));
                swipe.positionCount--;
            }
            swipe.positionCount++; swipe.SetPosition(swipe.positionCount - 1, g + Vector3.up * 0.25f);
        }

        /// <summary>Whether a swipe goes through a road as it is drawn.</summary>
        static bool Crosses(PathView road, V2 a, V2 b)
        {
            for (int i = 1; i < Points; i++) { Vector3 p = road.Line[i - 1], q = road.Line[i]; if (V2.SegmentsCross(a, b, new V2(p.x, p.z), new V2(q.x, q.z))) return true; }
            return false;
        }

        public void Release(Vector2 pos)
        {
            // A fast flick covers most of its way between the last two frames.
            Drag(pos);
            if (dragFrom != null)
            {
                var target = Pick(Ground(pos), 1.15f);
                if (target != null && target != dragFrom && !World.TryLink(World.Player, dragFrom, target))
                {
                    var existing = World.FindLink(dragFrom, target);
                    if (existing == null)
                        Ui.Toast(!World.CanReach(dragFrom, target) ? "Path blocked!" : dragFrom.MaxLinks < 3 ? "All paths in use! Grow this tower or cut one." : "Cut a path first!");
                }
            }
            CancelDrag();
        }

        void CancelDrag() { dragFrom = null; swiping = false; }

        /// <summary>The blade trail catches up with the finger and vanishes once it is lifted.</summary>
        void DrawSwipe(float dt)
        {
            int n = swipe.positionCount; if (n == 0) return;
            shrink += dt * (swiping ? 26 : 70);
            int drop = Mathf.Min(n, (int)shrink); shrink -= (int)shrink; if (drop == 0) return;
            for (int i = drop; i < n; i++) swipe.SetPosition(i - drop, swipe.GetPosition(i));
            swipe.positionCount = n - drop;
        }
        float shrink;

        void DrawAim()
        {
            bool on = dragFrom != null;
            aim.Go.SetActive(on); sourceRing.gameObject.SetActive(on); targetRing.gameObject.SetActive(false);
            if (!on) return;
            var target = Pick(aimPoint, 1.15f); if (target == dragFrom) target = null;
            bool ok = target == null || World.CanReach(dragFrom, target) && (World.FindLink(dragFrom, target) != null || dragFrom.Links.Count < dragFrom.MaxLinks);
            Color c = !ok ? new Color(1f, 0.22f, 0.20f) : target != null ? new Color(0.45f, 0.95f, 0.45f) : Color.Lerp(Art.Teams[1], Color.white, 0.45f);
            aimMat.SetColor(ColorId, c); aimMat.SetFloat(BadId, ok ? 0 : 1); aimMat.SetFloat(PhaseId, Mathf.Repeat(Time.time * 1.9f, 56)); aimMat.SetFloat(RushId, target != null && ok ? 0.8f : 0.2f);
            Vector3 a = P(dragFrom.Pos), b = target != null ? P(target.Pos) : new Vector3(aimPoint.x, 0, aimPoint.z), d = b - a; float len = d.magnitude; d = len > 0.01f ? d / len : Vector3.forward;
            // Over a tower the road stops at its foot; otherwise it follows the finger.
            aim.Go.SetActive(len > 0.8f);
            Vector3 start = a + d * (0.72f * views[dragFrom.Id].Size), stop = a + d * Mathf.Max(0.8f, target != null ? len - 0.76f * views[target.Id].Size : len);
            for (int i = 0; i < Points; i++) aim.Line[i] = Vector3.Lerp(start, stop, i / (Points - 1f));
            aim.Quiet = Loud; Lay(aim, 0.34f, 1);
            Place(sourceRing, a, Color.Lerp(Art.Teams[1], Color.white, 0.35f), 2f * views[dragFrom.Id].Size);
            if (target != null) { targetRing.gameObject.SetActive(true); targetRing.sharedMaterial.SetFloat(BadId, ok ? 0 : 1); Place(targetRing, b, c, 2.4f * views[target.Id].Size); }
        }

        static void Place(MeshRenderer r, Vector3 at, Color c, float size)
        {
            r.transform.position = at + Vector3.up * 0.04f; r.transform.localScale = Vector3.one * (size + 0.12f * Mathf.Sin(Time.time * 8));
            r.sharedMaterial.SetColor(ColorId, c);
        }

        /// <summary>The stroke the hand shows: a first drag in level 1, two charges from one tower in level 2, a cut in level 3.</summary>
        bool Lesson(out Vector3 from, out Vector3 to)
        {
            var home = World.Towers[0]; Tower a = null, b = null; from = to = default;
            switch (World.Def.Number)
            {
                case 1:
                    a = World.Towers[1].Owner == World.Player ? World.Towers[1] : home; b = a == home ? World.Towers[1] : World.Towers[2];
                    if (a.Links.Count > 0) return false;
                    break;
                case 2:
                    taught |= home.Links.Count > 1; if (taught) return false;
                    a = home; b = World.FindLink(home, World.Towers[1]) == null ? World.Towers[1] : World.Towers[2];
                    if (home.Links.Count >= home.MaxLinks) return false;
                    break;
                default:
                    if (taught) return false;
                    // A path between two own towers has done its work, so it is the one to cut.
                    foreach (var t in World.Towers) if (t.Owner == World.Player) foreach (var l in t.Links) if (l.To.Owner == World.Player) { a = t; b = l.To; }
                    if (a == null)
                    {
                        if (home.Links.Count > 0) return false;
                        a = home; b = World.Towers[1]; break;
                    }
                    Vector3 mid = (P(a.Pos) + P(b.Pos)) * 0.5f, along = (P(b.Pos) - P(a.Pos)).normalized, side = new Vector3(along.z, 0, -along.x) * 1.1f;
                    from = mid - side; to = mid + side; return true;
            }
            if (a.Owner != World.Player) return false;
            from = P(a.Pos); to = P(b.Pos); return true;
        }

        void AnimateHand()
        {
            if (hand == null) return;
            bool show = Lesson(out var from, out var to) && dragFrom == null && !swiping && !over;
            hand.gameObject.SetActive(show); if (!show) return;
            float t = Mathf.Repeat(Time.time * 0.65f, 1);
            hand.position = Vector3.Lerp(from, to, Mathf.SmoothStep(0, 1, t * 1.25f)) + Vector3.up * 0.09f;
        }

        public Vector2 ScreenOf(int tower) => cam.WorldToScreenPoint(P(World.Towers[tower].Pos));

        void OnDestroy()
        {
            foreach (var p in paths.Values) Drop(p);
            foreach (var p in dying) Drop(p);
            foreach (var p in spare) Drop(p);
            foreach (var v in views) v.Dispose();
            foreach (var m in roads) Destroy(m); foreach (var m in heads) Destroy(m);
            if (aim != null) { Drop(aim); Destroy(aimMat); Destroy(trail); Destroy(sourceRing.sharedMaterial); Destroy(targetRing.sharedMaterial); }
            if (handMat != null) Destroy(handMat);
            if (board != null) Destroy(board);
            fx?.Dispose();
        }
    }
}
