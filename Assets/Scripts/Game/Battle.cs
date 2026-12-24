using System.Collections.Generic;
using TMPro;
using TowerWar.Sim;
using UnityEngine;
using UnityEngine.InputSystem;
using EventType = TowerWar.Sim.EventType;

namespace TowerWar.Game
{
    /// <summary>Shows one World and turns touches into orders.</summary>
    public class Battle : MonoBehaviour
    {
        const float Step = 1f / 60f;

        class TowerView
        {
            public Transform Root, Body; public MeshFilter Filter; public MeshRenderer Renderer; public Material Mat; public TextMeshPro Label; public SpriteRenderer[] Pips;
            public int Level, Shown = -1; public float Punch, Flash; public Color Colour;
        }
        class PathView { public GameObject Go; public Mesh Mesh; public Material Mat; public float Grow; }

        public World World { get; private set; }
        public bool Paused;
        public Commander AutoPlayer;
        public System.Action<bool> Finished;

        Camera cam; Sfx sfx; Fx fx; Crowd soldiers;
        readonly List<TowerView> views = new List<TowerView>();
        readonly Dictionary<Link, PathView> paths = new Dictionary<Link, PathView>();
        readonly List<Link> stale = new List<Link>();
        PathView aim; MeshRenderer sourceRing, targetRing; LineRenderer swipe; Transform hand;
        Tower dragFrom; bool swiping, over; Vector3 lastSwipe; float acc, endTimer; Vector3 camHome; int lastW, lastH;

        public void Begin(LevelDef def, PlayerPerks perks, Camera camera, Sfx audio)
        {
            cam = camera; sfx = audio;
            World = new World(def, perks, System.Environment.TickCount & 0xffff);
            fx = new Fx(transform); soldiers = new Crowd(Art.Soldier);
            var theme = Art.ThemeFor(def.Number);
            cam.backgroundColor = theme.Ground;
            var board = NewObject("Board", Art.Board(theme, def), Art.Solid(0));
            board.transform.SetParent(transform, false);
            foreach (var t in World.Towers) views.Add(MakeTower(t));
            aim = MakePath(Color.white); aim.Go.SetActive(false);
            sourceRing = MakeRing(); targetRing = MakeRing();
            swipe = new GameObject("Swipe").AddComponent<LineRenderer>();
            swipe.transform.SetParent(transform, false);
            swipe.sharedMaterial = Art.NewMark(Color.white, 2); swipe.positionCount = 0; swipe.numCapVertices = 4;
            swipe.widthCurve = AnimationCurve.Linear(0, 0.02f, 1, 0.16f);
            if (def.Number == 1) hand = MakeHand();
            FitCamera();
        }

        GameObject NewObject(string n, Mesh m, Material mat)
        {
            var go = new GameObject(n, typeof(MeshFilter), typeof(MeshRenderer));
            go.transform.SetParent(transform, false);
            go.GetComponent<MeshFilter>().sharedMesh = m; go.GetComponent<MeshRenderer>().sharedMaterial = mat;
            return go;
        }

        static Vector3 P(V2 p, float y = 0) => new Vector3(p.X, y, p.Y);

        TowerView MakeTower(Tower t)
        {
            var v = new TowerView { Level = t.Level, Colour = Art.Teams[t.Owner], Mat = Art.NewSolid(Art.Teams[t.Owner]) };
            v.Root = new GameObject("Tower " + t.Id).transform; v.Root.SetParent(transform, false); v.Root.position = P(t.Pos);
            var body = NewObject("Body", Art.TowerMesh(t.Kind, t.Level), v.Mat); body.transform.SetParent(v.Root, false);
            v.Body = body.transform; v.Filter = body.GetComponent<MeshFilter>(); v.Renderer = body.GetComponent<MeshRenderer>();
            v.Label = MakeText(v.Root, 6.2f); 
            v.Pips = new SpriteRenderer[3];
            for (int i = 0; i < 3; i++)
            {
                var pip = new GameObject("Pip").AddComponent<SpriteRenderer>(); pip.transform.SetParent(v.Root, false);
                pip.sprite = Ui.Circle; pip.transform.localScale = Vector3.one * 0.18f; pip.sortingOrder = 5; v.Pips[i] = pip;
            }
            return v;
        }

        TextMeshPro MakeText(Transform parent, float size)
        {
            var tm = new GameObject("Text").AddComponent<TextMeshPro>();
            tm.transform.SetParent(parent, false); tm.font = Ui.Font; tm.fontSize = size; tm.alignment = TextAlignmentOptions.Center;
            tm.rectTransform.sizeDelta = new Vector2(3, 1); tm.textWrappingMode = TextWrappingModes.NoWrap;
            tm.fontSharedMaterial = Ui.OutlineMaterial;
            tm.GetComponent<MeshRenderer>().sortingOrder = 10;
            return tm;
        }

        PathView MakePath(Color c)
        {
            var p = new PathView { Mesh = new Mesh { name = "Path" }, Mat = Art.NewMark(c, 0, 1.3f) };
            p.Go = NewObject("Path", p.Mesh, p.Mat);
            return p;
        }

        MeshRenderer MakeRing()
        {
            var r = NewObject("Ring", Art.Quad, Art.NewMark(Color.white, 1)).GetComponent<MeshRenderer>();
            r.gameObject.SetActive(false); return r;
        }

        Transform MakeHand()
        {
            var go = NewObject("Hand", Art.Quad, Art.NewMark(new Color(1, 1, 1, 0.9f), 2));
            go.transform.localScale = Vector3.one * 0.7f; return go.transform;
        }

        static void SetPath(PathView p, Vector3 a, Vector3 b, float width)
        {
            Vector3 d = b - a; float len = d.magnitude; d = len > 0.001f ? d / len : Vector3.forward;
            Vector3 s = new Vector3(-d.z, 0, d.x) * width * 0.5f; Vector3 up = Vector3.up * 0.04f;
            p.Mesh.Clear();
            p.Mesh.vertices = new[] { a - s + up, a + s + up, b + s + up, b - s + up };
            p.Mesh.uv = new[] { new Vector2(0, 0), new Vector2(0, 1), new Vector2(len * 1.7f, 1), new Vector2(len * 1.7f, 0) };
            p.Mesh.triangles = new[] { 0, 1, 2, 0, 2, 3 };
            p.Mesh.RecalculateBounds();
        }

        /// <summary>Pulls the camera back until the whole board fits between the HUD bars on any screen shape.</summary>
        void FitCamera()
        {
            lastW = Screen.width; lastH = Screen.height;
            cam.fieldOfView = 32; cam.transform.rotation = Quaternion.Euler(63, 0, 0);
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
        }

        void Update()
        {
            if (World == null) return;
            if (Screen.width != lastW || Screen.height != lastH) FitCamera();
            float dt = Mathf.Min(Time.deltaTime, 0.1f);
            if (!Paused)
            {
                if (!over && AutoPlayer == null) HandleInput();
                acc += dt;
                while (acc >= Step) { acc -= Step; AutoPlayer?.Tick(Step); World.Step(Step); }
                if (AutoPlayer != null) World.TryRush();
                foreach (var e in World.Events) React(e);
                World.Events.Clear();
            }
            else CancelDrag();
            DrawTowers(dt); DrawPaths(dt); DrawSoldiers(); DrawAim(); AnimateHand();
            fx.Tick(Paused ? 0 : dt);
            cam.transform.position = camHome + (Vector3)(Random.insideUnitCircle * fx.Shake * fx.Shake * 0.5f);

            if (World.Winner != 0 && !over)
            {
                over = true; endTimer = 1.1f; CancelDrag();
                bool won = World.Winner == World.Player;
                foreach (var t in World.Towers) if (won && t.Owner == World.Player) { fx.Burst(P(t.Pos, 1.5f), Random.Range(1, 5), 26, 7, 0.17f); fx.Shockwave(P(t.Pos), Art.Teams[1], 4); }
                if (won) sfx.Win(); else sfx.Lose();
            }
            if (over && endTimer > 0 && (endTimer -= dt) <= 0) Finished?.Invoke(World.Winner == World.Player);
        }

        void React(SimEvent e)
        {
            switch (e.Type)
            {
                case EventType.Arrive:
                    var v = views[e.Tower]; v.Punch = Mathf.Max(v.Punch, 0.35f);
                    if (e.Owner != e.PrevOwner) { v.Flash = 0.35f; fx.Burst(P(e.Pos, 0.5f), e.Owner, 3, 3, 0.09f); }
                    if (e.Owner == World.Player) sfx.Pop();
                    break;
                case EventType.Clash:
                    fx.Burst(P(e.Pos, 0.3f), e.Owner, 3, 3.2f, 0.09f); fx.Burst(P(e.Pos, 0.3f), e.PrevOwner, 3, 3.2f, 0.09f); sfx.Clash();
                    break;
                case EventType.Capture:
                    views[e.Tower].Punch = 1.3f; views[e.Tower].Flash = 1f;
                    fx.Burst(P(e.Pos, 0.9f), e.Owner, 30, 6.5f, 0.17f); fx.Shockwave(P(e.Pos), Art.Teams[e.Owner], 4.2f);
                    if (e.Owner == World.Player) { sfx.Capture(); fx.Shake = Mathf.Max(fx.Shake, 0.5f); }
                    else if (e.PrevOwner == World.Player) { sfx.Lost(); fx.Shake = 0.75f; }
                    break;
                case EventType.LevelUp:
                    views[e.Tower].Punch = 1f;
                    if (e.Owner == World.Player) { sfx.Level(); fx.Shockwave(P(e.Pos), Color.white, 2.6f); }
                    break;
                case EventType.CannonShot:
                    fx.Burst(P(e.Pos, 0.3f), e.PrevOwner, 6, 4, 0.1f); fx.Shockwave(P(e.Pos), Art.Teams[e.Owner], 1.1f);
                    views[e.Tower].Punch = 0.5f; sfx.Cannon();
                    break;
                case EventType.LinkMade: if (e.Owner == World.Player) { sfx.Link(); views[e.Tower].Punch = 0.6f; } break;
                case EventType.LinkCut: if (e.Owner == World.Player) sfx.Cut(); break;
                case EventType.RushStart:
                    sfx.Rush(); fx.Shake = 0.6f;
                    foreach (var t in World.Towers) if (t.Owner == World.Player) fx.Shockwave(P(t.Pos), Art.Teams[1], 3.5f);
                    break;
            }
        }

        void DrawTowers(float dt)
        {
            Quaternion face = cam.transform.rotation;
            for (int i = 0; i < views.Count; i++)
            {
                var v = views[i]; var t = World.Towers[i];
                if (v.Level != t.Level) { v.Level = t.Level; v.Filter.sharedMesh = Art.TowerMesh(t.Kind, t.Level); }
                v.Punch = Mathf.MoveTowards(v.Punch, 0, dt * 3.4f); v.Flash = Mathf.MoveTowards(v.Flash, 0, dt * 4);
                float s = Mathf.Sin(v.Punch * Mathf.PI) * 0.13f * Mathf.Min(1, v.Punch + 0.3f);
                v.Body.localScale = new Vector3(1 + s, 1 - s * 0.8f, 1 + s);
                v.Colour = Color.Lerp(v.Colour, Art.Teams[t.Owner], dt * 12);
                v.Mat.SetColor("_Team", v.Colour);
                bool rush = World.RushLeft > 0 && t.Owner == World.Player;
                v.Mat.SetFloat("_Flash", Mathf.Max(v.Flash * 0.7f, rush ? 0.08f + 0.08f * Mathf.Sin(Time.time * 14) : 0));
                float top = Art.TowerTop(t.Kind, t.Level);
                v.Label.transform.SetPositionAndRotation(P(t.Pos, top + 0.42f), face);
                int n = Mathf.FloorToInt(t.Units);
                if (n != v.Shown) { v.Shown = n; v.Label.text = n >= (int)World.MaxUnits ? "MAX" : n.ToString(); }
                // One pip per charge the player's tower can launch; bright ones are still free.
                int pips = t.Owner == World.Player ? t.MaxLinks : 0;
                for (int k = 0; k < 3; k++)
                {
                    var pip = v.Pips[k]; pip.enabled = k < pips;
                    if (k >= pips) continue;
                    pip.transform.SetPositionAndRotation(P(t.Pos, 0.2f) + new Vector3((k - (pips - 1) * 0.5f) * 0.3f, 0, -0.95f), face);
                    pip.color = k < t.Links.Count ? new Color(0.13f, 0.15f, 0.30f, 0.45f) : Ui.Gold;
                }
            }
        }

        void DrawPaths(float dt)
        {
            stale.Clear();
            foreach (var kv in paths) if (!kv.Key.From.Links.Contains(kv.Key)) stale.Add(kv.Key);
            foreach (var l in stale) { Drop(paths[l]); paths.Remove(l); }
            foreach (var t in World.Towers)
                foreach (var l in t.Links)
                {
                    if (!paths.TryGetValue(l, out var p))
                    {
                        var c = Art.Teams[t.Owner]; c.a = 0.78f; paths[l] = p = MakePath(c);
                    }
                    if (p.Grow >= 1) continue;
                    p.Grow = Mathf.Min(1, p.Grow + dt * 5);
                    Vector3 a = P(t.Pos), b = P(l.To.Pos); Vector3 d = (b - a).normalized * 0.6f;
                    // Opposed charges share a road, so each keeps to its own side.
                    Vector3 side = new Vector3(d.z, 0, -d.x) * 0.22f;
                    SetPath(p, a + d + side, Vector3.Lerp(a + d, b - d, p.Grow) + side, 0.34f);
                }
        }

        void Drop(PathView p) { Destroy(p.Go); Destroy(p.Mesh); Destroy(p.Mat); }

        void DrawSoldiers()
        {
            foreach (var lane in World.Lanes)
                foreach (var u in lane)
                {
                    Vector3 a = P(World.Towers[u.From].Pos), b = P(World.Towers[u.To].Pos), d = (b - a) / u.Length;
                    Vector3 side = new Vector3(d.z, 0, -d.x) * (0.13f + (u.Id % 3 - 1) * 0.09f);
                    float hop = Mathf.Abs(Mathf.Sin(u.Dist * 7 + u.Id)) * 0.1f;
                    float grow = Mathf.Clamp01((u.Dist - 0.45f) * 5);
                    soldiers.Add(u.Owner, Matrix4x4.TRS(a + d * u.Dist + side + Vector3.up * hop, Quaternion.LookRotation(d), Vector3.one * grow * 1.3f));
                }
            soldiers.Draw(true);
        }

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

        void HandleInput()
        {
            var ptr = Pointer.current;
            if (ptr == null) return;
            Vector2 pos = ptr.position.ReadValue();
            if (ptr.press.wasPressedThisFrame && !Ui.Blocks(pos)) Press(pos);
            else if (ptr.press.isPressed) Drag(pos);
            if (ptr.press.wasReleasedThisFrame) Release(pos);
        }

        public void Press(Vector2 pos)
        {
            Vector3 g = Ground(pos); var t = Pick(g, 0.95f);
            if (t != null && t.Owner == World.Player) { dragFrom = t; views[t.Id].Punch = 0.6f; }
            else { swiping = true; lastSwipe = g; swipe.positionCount = 0; }
            aimPoint = g;
        }

        Vector3 aimPoint;

        public void Drag(Vector2 pos)
        {
            Vector3 g = Ground(pos); aimPoint = g;
            if (dragFrom != null && dragFrom.Owner != World.Player) CancelDrag();
            if (!swiping || (g - lastSwipe).sqrMagnitude < 0.01f) return;
            V2 a = new V2(lastSwipe.x, lastSwipe.z), b = new V2(g.x, g.z);
            foreach (var t in World.Towers)
            {
                if (t.Owner != World.Player) continue;
                for (int i = t.Links.Count - 1; i >= 0; i--)
                    if (V2.SegmentsCross(a, b, t.Pos, t.Links[i].To.Pos))
                    {
                        fx.Burst(new Vector3(g.x, 0.3f, g.z), World.Player, 8, 4, 0.1f);
                        World.Cut(t.Links[i]);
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

        public void Release(Vector2 pos)
        {
            if (dragFrom != null)
            {
                var target = Pick(Ground(pos), 1.15f);
                if (target != null && target != dragFrom && !World.TryLink(World.Player, dragFrom, target))
                {
                    var existing = World.FindLink(dragFrom, target);
                    if (existing == null)
                        Ui.Toast(!World.CanReach(dragFrom, target) ? "Path blocked!" : dragFrom.MaxLinks < 3 ? "Grow this tower to charge more!" : "Cut a path first!");
                }
            }
            CancelDrag();
        }

        void CancelDrag() { dragFrom = null; swiping = false; if (swipe != null) swipe.positionCount = 0; }

        void DrawAim()
        {
            bool on = dragFrom != null;
            aim.Go.SetActive(on); sourceRing.gameObject.SetActive(on); targetRing.gameObject.SetActive(false);
            if (!on) return;
            var target = Pick(aimPoint, 1.15f); if (target == dragFrom) target = null;
            bool ok = target == null || World.CanReach(dragFrom, target) && (World.FindLink(dragFrom, target) != null || dragFrom.Links.Count < dragFrom.MaxLinks);
            Color c = ok ? new Color(1, 1, 1, 0.85f) : new Color(0.25f, 0.2f, 0.25f, 0.7f);
            aim.Mat.SetColor("_Color", c);
            Vector3 a = P(dragFrom.Pos), b = target != null ? P(target.Pos) : new Vector3(aimPoint.x, 0, aimPoint.z);
            SetPath(aim, a + Vector3.up * 0.02f, b + Vector3.up * 0.02f, 0.36f);
            Place(sourceRing, a, Art.Teams[1]);
            if (target != null) { targetRing.gameObject.SetActive(true); Place(targetRing, b, c); }
        }

        void Place(MeshRenderer r, Vector3 at, Color c)
        {
            r.transform.position = at + Vector3.up * 0.05f; r.transform.localScale = Vector3.one * (2f + 0.12f * Mathf.Sin(Time.time * 8));
            r.sharedMaterial.SetColor("_Color", c);
        }

        void AnimateHand()
        {
            if (hand == null) return;
            var me = World.Towers[0]; int target = World.Towers[1].Owner == World.Player ? 2 : 1;
            var from = target == 2 ? World.Towers[1] : me;
            bool show = from.Owner == World.Player && from.Links.Count == 0 && dragFrom == null && !over;
            hand.gameObject.SetActive(show);
            float t = Mathf.Repeat(Time.time * 0.65f, 1);
            hand.position = Vector3.Lerp(P(from.Pos), P(World.Towers[target].Pos), Mathf.SmoothStep(0, 1, t * 1.25f)) + Vector3.up * 0.09f;
        }

        public Vector2 ScreenOf(int tower) => cam.WorldToScreenPoint(P(World.Towers[tower].Pos));

        void OnDestroy()
        {
            foreach (var p in paths.Values) Drop(p);
            foreach (var v in views) Destroy(v.Mat);
            if (aim != null) Drop(aim);
            var board = transform.Find("Board");
            if (board != null) Destroy(board.GetComponent<MeshFilter>().sharedMesh);
        }
    }
}
