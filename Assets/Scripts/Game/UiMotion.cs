using System;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace TowerWar.Game
{
    /// <summary>
    /// All motion of one interface element: entrances, press feedback, punches, shakes, idle breathing and spin. It runs on
    /// unscaled time, allocates nothing per frame and switches itself off while the element rests.
    /// </summary>
    public class Juice : MonoBehaviour, IPointerDownHandler, IPointerUpHandler, IPointerExitHandler
    {
        public bool Pressable;
        /// <summary>Idle breathing: size of the swing and its speed.</summary>
        public float Pulse, PulseSpeed = 4;
        /// <summary>Degrees per second.</summary>
        public float Spin;

        /// <summary>Unscaled frame time, capped so that a slow frame while loading does not swallow an entrance.</summary>
        public static float Delta => Mathf.Min(Time.unscaledDeltaTime, 0.04f);

        RectTransform rect; CanvasGroup group; Vector2 home, from; Action done;
        float wait, length, age = 1, press, punch, shake, scale = 1; bool pops, slides, fades, held, resting = true;

        RectTransform Rect { get { if (rect == null) rect = (RectTransform)transform; return rect; } }

        void Begin(float delay, float time) { wait = delay; length = time; age = 0; enabled = true; }

        /// <summary>Grows from nothing with a little overshoot.</summary>
        public Juice Pop(float delay = 0, float time = 0.34f, Action then = null) { pops = true; done = then; Begin(delay, time); Apply(); return this; }

        /// <summary>Slides in from an offset and settles.</summary>
        public Juice SlideIn(Vector2 offset, float delay = 0, float time = 0.4f)
        {
            if (!slides) home = Rect.anchoredPosition;
            slides = true; from = offset; Begin(delay, time); Apply(); return this;
        }

        public Juice FadeIn(float delay = 0, float time = 0.25f)
        {
            if (group == null && !TryGetComponent(out group)) group = gameObject.AddComponent<CanvasGroup>();
            fades = true; Begin(delay, time); Apply(); return this;
        }

        /// <summary>A quick swell, for example when a counter goes up.</summary>
        public void Punch(float amount = 0.18f) { punch = Mathf.Max(punch, amount); enabled = true; }

        /// <summary>A refusal: the element shakes its head.</summary>
        public void Shake() { if (!slides && shake <= 0) home = Rect.anchoredPosition; shake = 1; enabled = true; }

        public void OnPointerDown(PointerEventData e) { if (Pressable) { held = true; enabled = true; } }
        public void OnPointerUp(PointerEventData e) => Release();
        public void OnPointerExit(PointerEventData e) => Release();
        void Release() { if (held) { held = false; punch = Mathf.Max(punch, 0.07f); enabled = true; } }
        void OnDisable() => held = false;

        void Update()
        {
            float dt = Delta;
            if (wait > 0) wait -= dt;
            else if (age < 1)
            {
                age = Mathf.Min(1, age + dt / length);
                if (age >= 1 && done != null) { var d = done; done = null; d(); }
            }
            press = Mathf.MoveTowards(press, held ? 1 : 0, dt * 14); punch = Mathf.MoveTowards(punch, 0, dt * 0.75f); shake = Mathf.MoveTowards(shake, 0, dt * 3);
            if (Spin != 0) transform.Rotate(0, 0, Spin * dt);
            Apply();
            if (wait <= 0 && age >= 1 && press <= 0 && punch <= 0 && shake <= 0 && !held && Pulse == 0 && Spin == 0) { pops = slides = fades = false; enabled = false; }
        }

        void Apply()
        {
            float k = age - 1, back = 1 + 2.7f * k * k * k + 1.7f * k * k, smooth = 1 + k * k * k;
            float s = (pops ? Mathf.Max(0, back) : 1) * (1 - 0.07f * press) * (1 + punch);
            if (Pulse != 0) s *= 1 + Pulse * Mathf.Sin(Time.unscaledTime * PulseSpeed);
            if (s != scale || age == 0) { scale = s; transform.localScale = new Vector3(s, s, 1); }
            if (slides || shake > 0 || !resting)
            {
                resting = !slides && shake <= 0;
                Rect.anchoredPosition = home + (slides ? from * (1 - back) : Vector2.zero) + new Vector2(Mathf.Sin(shake * 28) * 14 * shake, 0);
            }
            if (fades) group.alpha = smooth;
        }
    }

    /// <summary>A number that counts to its new value.</summary>
    public class Counter : MonoBehaviour
    {
        public string Format = "{0}";
        TextMeshProUGUI text; int shown = int.MinValue; float from, to, age, length, wait;
        public int Target => (int)to;

        public void Set(int v) { from = to = v; age = length = 0; Show(v); enabled = false; }
        public void Run(int v, float time = 0.6f, float delay = 0) { from = shown; to = v; age = 0; length = time; wait = delay; enabled = true; }

        void Show(int v)
        {
            if (v == shown) return;
            if (text == null) text = GetComponent<TextMeshProUGUI>();
            shown = v; text.SetText(Format, v);
        }

        void Update()
        {
            if ((wait -= Juice.Delta) > 0) return;
            age += Juice.Delta; float k = length > 0 ? Mathf.Clamp01(age / length) : 1;
            Show(Mathf.RoundToInt(Mathf.Lerp(from, to, 1 - (1 - k) * (1 - k))));
            if (k >= 1) enabled = false;
        }
    }

    /// <summary>Particles for the interface, drawn as one mesh: bursts that fall, or icons that fly to a target.</summary>
    public class Sparks : MaskableGraphic
    {
        struct Bit { public Vector2 P, V, Goal, Bend; public float Wait, Age, Life, Size, Angle, Turn; public Color32 C; public bool Flies; }

        readonly Bit[] bits = new Bit[96]; int count; Sprite sprite; Action landed;
        public override Texture mainTexture => sprite != null ? sprite.texture : s_WhiteTexture;

        public static Sparks Create(Transform parent, Sprite s)
        {
            var r = Ui.Node("Sparks", parent); r.gameObject.AddComponent<CanvasRenderer>();
            var p = r.gameObject.AddComponent<Sparks>(); Ui.Stretch(r); p.sprite = s; p.raycastTarget = false; return p;
        }

        Vector2 Local(Transform t) => transform.InverseTransformPoint(((RectTransform)t).TransformPoint(((RectTransform)t).rect.center));

        /// <summary>Throws bits out of the centre of an element.</summary>
        public void Burst(Transform at, int n, float speed, float size, Color a, Color b, float life = 0.9f)
        {
            var p = Local(at);
            for (int i = 0; i < n && count < bits.Length; i++)
            {
                float angle = (i + UnityEngine.Random.value) / n * Mathf.PI * 2, v = speed * UnityEngine.Random.Range(0.45f, 1f), l = life * UnityEngine.Random.Range(0.7f, 1.2f);
                var d = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
                bits[count++] = new Bit { P = p + d * size, V = d * v + Vector2.up * speed * 0.25f, Life = l, Size = size * UnityEngine.Random.Range(0.5f, 1.1f), Angle = angle, Turn = UnityEngine.Random.Range(-7f, 7f), C = Color.Lerp(a, b, UnityEngine.Random.value) };
            }
            enabled = true; SetVerticesDirty();
        }

        /// <summary>Sends bits from one element to another, one after the other.</summary>
        public void Fly(Transform start, Transform goal, int n, float size, float delay, Action onLand)
        {
            Vector2 a = Local(start), b = Local(goal); landed = onLand;
            for (int i = 0; i < n && count < bits.Length; i++)
            {
                var spread = UnityEngine.Random.insideUnitCircle * 150;
                bits[count++] = new Bit { P = a, Goal = b, Bend = a + spread + Vector2.down * 40, Wait = delay + i * 0.05f, Life = UnityEngine.Random.Range(0.6f, 0.72f), Size = size, Angle = 0, Turn = 0, C = Color.white, Flies = true };
            }
            enabled = true; SetVerticesDirty();
        }

        void Update()
        {
            if (count == 0) { enabled = false; return; }
            float dt = Juice.Delta;
            for (int i = count - 1; i >= 0; i--)
            {
                ref var b = ref bits[i];
                if (b.Wait > 0) { b.Wait -= dt; continue; }
                b.Age += dt;
                if (b.Age >= b.Life) { bool flies = b.Flies; bits[i] = bits[--count]; if (flies) landed?.Invoke(); continue; }
                b.Angle += b.Turn * dt;
                if (b.Flies) continue;
                b.V *= 1 - 2.2f * dt; b.V.y -= 1500 * dt; b.P += b.V * dt;
            }
            SetVerticesDirty();
        }

        protected override void OnPopulateMesh(VertexHelper vh)
        {
            vh.Clear();
            for (int i = 0; i < count; i++)
            {
                var b = bits[i];
                if (b.Wait > 0) continue;
                float k = b.Age / b.Life, size = b.Size; Vector2 p = b.P;
                if (b.Flies)
                {
                    // Out in a small scatter first, then a run at the target.
                    float o = Mathf.Clamp01(k / 0.4f), g = Mathf.Clamp01((k - 0.3f) / 0.7f); o = 1 - (1 - o) * (1 - o); g *= g;
                    p = Vector2.Lerp(Vector2.Lerp(b.P, b.Bend, o), b.Goal, g); size *= Mathf.Lerp(1.15f, 0.8f, g) * Mathf.Min(1, k * 8);
                }
                else size *= Mathf.Clamp01((1 - k) * 2.2f);
                float c = Mathf.Cos(b.Angle) * size * 0.5f, s = Mathf.Sin(b.Angle) * size * 0.5f; int v = vh.currentVertCount;
                vh.AddVert(new Vector3(p.x - c + s, p.y - s - c), b.C, new Vector4(0, 0)); vh.AddVert(new Vector3(p.x - c - s, p.y - s + c), b.C, new Vector4(0, 1));
                vh.AddVert(new Vector3(p.x + c - s, p.y + s + c), b.C, new Vector4(1, 1)); vh.AddVert(new Vector3(p.x + c + s, p.y + s - c), b.C, new Vector4(1, 0));
                vh.AddTriangle(v, v + 1, v + 2); vh.AddTriangle(v, v + 2, v + 3);
            }
        }
    }
}
