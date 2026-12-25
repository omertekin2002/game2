using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.UI;

namespace TowerWar.Game
{
    /// <summary>Small toolkit for building the interface in code from the art in Resources/UI.</summary>
    public class Ui : MonoBehaviour
    {
        public static readonly Color Ink = new Color(0.13f, 0.15f, 0.30f), Blue = new Color(0.13f, 0.52f, 1f), Green = new Color(0.20f, 0.78f, 0.33f),
            Gold = new Color(1f, 0.74f, 0.12f), Paper = new Color(1f, 0.985f, 0.95f), Red = new Color(1f, 0.32f, 0.34f), Mute = new Color(0.55f, 0.58f, 0.70f),
            Brown = new Color(0.45f, 0.33f, 0.25f), Night = new Color(0.17f, 0.20f, 0.42f), Brand = new Color(0.07f, 0.16f, 0.42f);
        public static readonly Vector2 Mid = new Vector2(0.5f, 0.5f), Top = new Vector2(0.5f, 1), Bottom = new Vector2(0.5f, 0), Left = new Vector2(0, 0.5f), Right = new Vector2(1, 0.5f),
            TopLeft = new Vector2(0, 1), TopRight = new Vector2(1, 1), BottomLeft = Vector2.zero, BottomRight = new Vector2(1, 0);

        const float PlateSize = 96;
        static TMP_FontAsset font; static Material outline, title; static Sprite glow, rays, fade; static readonly Sprite[] arrows = new Sprite[2];
        static readonly Dictionary<string, Sprite> icons = new Dictionary<string, Sprite>();
        static Ui current;

        /// <summary>For testing notches in the editor: replaces the screen's safe area, in pixels.</summary>
        public static Rect? SimulatedSafeArea;

        // The editor keeps statics between plays.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void Reset() { SimulatedSafeArea = null; probe = null; current = null; lastClick = -1; }

        public RectTransform Safe { get; private set; }
        /// <summary>Where toasts appear, measured down from the top of the safe area.</summary>
        public float ToastY = 160;
        Canvas canvas; Rect lastSafe; Vector2Int lastScreen; Image curtain; Toaster toaster;

        public static TMP_FontAsset Font
        {
            get
            {
                if (font == null) { font = TMP_FontAsset.CreateFontAsset(Resources.Load<Font>("Fonts/LilitaOne")); font.name = "LilitaOne"; }
                return font;
            }
        }

        static Material NewOutline(float dilate, float width)
        {
            var m = new Material(Font.material);
            m.EnableKeyword("OUTLINE_ON");
            m.SetFloat(ShaderUtilities.ID_FaceDilate, dilate); m.SetFloat(ShaderUtilities.ID_OutlineWidth, width); m.SetColor(ShaderUtilities.ID_OutlineColor, Ink);
            return m;
        }

        public static Material OutlineMaterial => outline != null ? outline : outline = NewOutline(0.18f, 0.26f);

        /// <summary>Outline with a hard drop shadow, which gives headings and button labels the weight of the logo.</summary>
        static Material TitleMaterial
        {
            get
            {
                if (title != null) return title;
                title = NewOutline(0.16f, 0.24f);
                title.EnableKeyword("UNDERLAY_ON");
                title.SetColor(ShaderUtilities.ID_UnderlayColor, new Color(0.09f, 0.10f, 0.22f, 1)); title.SetFloat(ShaderUtilities.ID_UnderlayOffsetX, 0);
                title.SetFloat(ShaderUtilities.ID_UnderlayOffsetY, -0.62f); title.SetFloat(ShaderUtilities.ID_UnderlayDilate, 0.42f); title.SetFloat(ShaderUtilities.ID_UnderlaySoftness, 0);
                return title;
            }
        }

        // ---- Art ----

        public static Sprite Load(string name)
        {
            if (!icons.TryGetValue(name, out var s) || s == null) icons[name] = s = Resources.Load<Sprite>("UI/" + name);
            return s;
        }

        static Sprite Paint(int w, int h, Func<float, float, float> alpha)
        {
            var t = new Texture2D(w, h, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[w * h];
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++) px[y * w + x] = new Color32(255, 255, 255, (byte)(255 * Mathf.Clamp01(alpha((x + 0.5f) / w, (y + 0.5f) / h))));
            t.SetPixels32(px); t.Apply(false, true);
            return Sprite.Create(t, new Rect(0, 0, w, h), Mid, 100, 0, SpriteMeshType.FullRect);
        }

        /// <summary>Soft round light.</summary>
        public static Sprite Glow => glow != null ? glow : glow = Paint(128, 128, (x, y) => { float d = Mathf.Clamp01(1 - Vector2.Distance(new Vector2(x, y), Mid) * 2); return d * d * (3 - 2 * d); });

        /// <summary>Sunburst that fades out towards its rim.</summary>
        public static Sprite Rays => rays != null ? rays : rays = Paint(512, 512, (x, y) =>
        {
            Vector2 p = new Vector2(x, y) - Mid; float r = p.magnitude * 2, a = Mathf.Repeat(Mathf.Atan2(p.y, p.x) / (Mathf.PI * 2) * 14, 1);
            float edge = (0.25f - Mathf.Abs(a - 0.5f)) * r * 512 * Mathf.PI / 14 + 0.5f;
            return Mathf.Clamp01(edge) * Mathf.Clamp01(1 - r) * Mathf.Clamp01(r * 6);
        });

        /// <summary>Solid at the bottom, clear at the top.</summary>
        public static Sprite Fade => fade != null ? fade : fade = Paint(4, 128, (x, y) => { float k = 1 - y; return k * k * (3 - 2 * k); });

        /// <summary>A chevron pointing left, with a bolder one to lay underneath as its outline.</summary>
        public static Sprite Arrow(bool bold)
        {
            ref var s = ref arrows[bold ? 1 : 0]; if (s != null) return s;
            float r = bold ? 0.17f : 0.095f; Vector2 tip = new Vector2(0.34f, 0.5f);
            float Dist(Vector2 p, Vector2 b) { Vector2 d = b - tip; return (p - tip - d * Mathf.Clamp01(Vector2.Dot(p - tip, d) / d.sqrMagnitude)).magnitude; }
            return s = Paint(96, 96, (x, y) => (r - Mathf.Min(Dist(new Vector2(x, y), new Vector2(0.62f, 0.78f)), Dist(new Vector2(x, y), new Vector2(0.62f, 0.22f)))) * 96 + 0.5f);
        }

        // ---- Screen ----

        public static Ui Create()
        {
            var go = new GameObject("UI", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var ui = go.AddComponent<Ui>(); current = ui;
            ui.canvas = go.GetComponent<Canvas>(); ui.canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var s = go.GetComponent<CanvasScaler>(); s.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            s.referenceResolution = new Vector2(1080, 1920); s.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
            if (EventSystem.current == null) new GameObject("EventSystem", typeof(EventSystem), typeof(InputSystemUIInputModule));
            // The default of ten pixels is less than a millimetre on a phone, where a tap would turn into a drag.
            EventSystem.current.pixelDragThreshold = Mathf.Max(10, Screen.width / 50);
            ui.Safe = Node("Safe", go.transform); Stretch(ui.Safe);
            ui.curtain = Fill(go.transform, Brand, true); ui.curtain.gameObject.SetActive(false);
            ui.FitSafe();
            return ui;
        }

        void Update() => FitSafe();

        /// <summary>Width of the safe area in canvas units: 1080 on phones, more on tablets.</summary>
        public float Width => lastSafe.width / Mathf.Min(lastScreen.x / 1080f, lastScreen.y / 1920f);

        void FitSafe()
        {
            var area = SimulatedSafeArea ?? Screen.safeArea; var size = new Vector2Int(Screen.width, Screen.height);
            if (area == lastSafe && size == lastScreen) return;
            lastSafe = area; lastScreen = size;
            Safe.anchorMin = new Vector2(area.xMin / size.x, area.yMin / size.y); Safe.anchorMax = new Vector2(area.xMax / size.x, area.yMax / size.y);
        }

        static readonly List<RaycastResult> hits = new List<RaycastResult>(); static PointerEventData probe;
        public static bool Blocks(Vector2 screen)
        {
            var system = EventSystem.current;
            if (system == null) return false;
            probe ??= new PointerEventData(system); probe.position = screen;
            hits.Clear(); system.RaycastAll(probe, hits);
            return hits.Count > 0;
        }

        /// <summary>Covers the screen while the next one is built; 0 is open and 1 closed.</summary>
        public void Curtain(float closed)
        {
            curtain.gameObject.SetActive(closed > 0);
            var c = Brand; c.a = Mathf.SmoothStep(0, 1, closed); curtain.color = c;
        }

        public void Clear()
        {
            toaster = null;
            // Destroyed objects linger until the end of the frame, so they are hidden at once.
            foreach (Transform c in Safe) { c.gameObject.SetActive(false); Destroy(c.gameObject); }
        }

        // ---- Layout ----

        public static RectTransform Node(string name, Transform parent)
        {
            var r = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>(); r.SetParent(parent, false); return r;
        }

        public static RectTransform Node(string name, Transform parent, Vector2 anchor, Vector2 offset, Vector2 size) => Place(Node(name, parent), anchor, offset, size);

        public static void Stretch(RectTransform r) { r.anchorMin = Vector2.zero; r.anchorMax = Vector2.one; r.offsetMin = r.offsetMax = Vector2.zero; }

        /// <summary>Pins the element's own matching point to an anchor on its parent. The pivot stays central, so it scales in place.</summary>
        public static RectTransform Place(RectTransform r, Vector2 anchor, Vector2 offset, Vector2 size)
        {
            r.anchorMin = r.anchorMax = anchor; r.pivot = Mid; r.sizeDelta = size; r.anchoredPosition = offset + (Mid - anchor) * size; return r;
        }

        /// <summary>Gives fast-changing elements their own canvas, so that a change does not rebuild the whole screen.</summary>
        public static void Isolate(RectTransform r, bool touch)
        {
            var c = r.gameObject.AddComponent<Canvas>();
            c.additionalShaderChannels = AdditionalCanvasShaderChannels.TexCoord1 | AdditionalCanvasShaderChannels.TexCoord2 | AdditionalCanvasShaderChannels.TexCoord3 | AdditionalCanvasShaderChannels.Normal | AdditionalCanvasShaderChannels.Tangent;
            if (touch) r.gameObject.AddComponent<GraphicRaycaster>();
        }

        // ---- Elements ----

        /// <summary>A flat colour over the whole screen, beyond the safe area too.</summary>
        public static Image Fill(Transform parent, Color c, bool solid)
        {
            var i = Node("Fill", parent).gameObject.AddComponent<Image>(); i.color = c; i.raycastTarget = solid;
            Place(i.rectTransform, Mid, Vector2.zero, new Vector2(4000, 6000)); return i;
        }

        /// <summary>A stretchable plate: Panel, PanelDark, Button or Badge.</summary>
        public static Image Plate(Transform parent, string art, Color c, Vector2 anchor, Vector2 offset, Vector2 size, bool solid = false)
        {
            var i = Node(art, parent).gameObject.AddComponent<Image>();
            i.sprite = Load(art); i.type = Image.Type.Sliced; i.color = c; i.raycastTarget = solid;
            // Borders shrink with small plates; otherwise their corners would be squashed.
            i.pixelsPerUnitMultiplier = Mathf.Max(1, PlateSize / Mathf.Min(size.x, size.y));
            Place(i.rectTransform, anchor, offset, size); return i;
        }

        public static Image Icon(Transform parent, string art, Vector2 anchor, Vector2 offset, float size) => Picture(parent, Load(art), Color.white, anchor, offset, Vector2.one * size);

        public static Image Picture(Transform parent, Sprite s, Color c, Vector2 anchor, Vector2 offset, Vector2 size)
        {
            var i = Node(s.name, parent).gameObject.AddComponent<Image>(); i.sprite = s; i.color = c; i.raycastTarget = false;
            Place(i.rectTransform, anchor, offset, size); return i;
        }

        public static TextMeshProUGUI Text(Transform parent, string s, float size, Color c, Vector2 anchor, Vector2 offset, Vector2 box, bool outlined = false, TextAlignmentOptions align = TextAlignmentOptions.Center)
        {
            var t = Node("Text", parent).gameObject.AddComponent<TextMeshProUGUI>();
            t.font = Font; if (outlined) t.fontSharedMaterial = size >= 40 ? TitleMaterial : OutlineMaterial;
            t.text = s; t.fontSize = size; t.color = c; t.alignment = align; t.raycastTarget = false;
            t.enableAutoSizing = true; t.fontSizeMax = size; t.fontSizeMin = size * 0.5f;
            Place(t.rectTransform, anchor, offset, box); return t;
        }

        /// <summary>Least touch size: 44 points on the narrowest current phone. Smaller buttons react around their edges too.</summary>
        public const float MinTouch = 128;
        const float ClickGap = 0.25f; static float lastClick = -1;

        /// <summary>Swallows the second half of a double tap, which could otherwise hit whatever the first one brought up.</summary>
        static bool Again()
        {
            float now = Time.unscaledTime;
            if (now - lastClick < ClickGap) return true;
            lastClick = now; return false;
        }

        /// <summary>Chunky button; children go on the returned face, which is centred above the lip.</summary>
        public static Button Button(Transform parent, Color c, Vector2 anchor, Vector2 offset, Vector2 size, Action click, out RectTransform face)
        {
            var plate = Plate(parent, "Button", c, anchor, offset, size, true); float lip = Mathf.Min(1, Mathf.Min(size.x, size.y) / PlateSize);
            face = Node("Face", plate.transform); Stretch(face); face.offsetMin = new Vector2(0, 14 * lip); face.offsetMax = new Vector2(0, -4 * lip);
            var b = plate.gameObject.AddComponent<Button>(); b.targetGraphic = plate; b.navigation = new Navigation { mode = Navigation.Mode.None };
            var colours = b.colors; colours.pressedColor = new Color(0.86f, 0.86f, 0.9f); colours.disabledColor = Color.white; colours.fadeDuration = 0.05f; b.colors = colours;
            plate.gameObject.AddComponent<Juice>().Pressable = true;
            b.onClick.AddListener(() => { if (!Again()) click(); });
            plate.raycastPadding = new Vector4(Mathf.Min(0, size.x - MinTouch), Mathf.Min(0, size.y - MinTouch), Mathf.Min(0, size.x - MinTouch), Mathf.Min(0, size.y - MinTouch)) * 0.5f;
            return b;
        }

        public static Button Button(Transform parent, string label, float text, Color c, Vector2 anchor, Vector2 offset, Vector2 size, Action click)
        {
            var b = Button(parent, c, anchor, offset, size, click, out var face);
            Text(face, label, text, Color.white, Mid, Vector2.zero, size - new Vector2(40, 24), true); return b;
        }

        public static Button IconButton(Transform parent, string art, Color c, Vector2 anchor, Vector2 offset, float size, Action click, out Image icon)
        {
            var b = Button(parent, c, anchor, offset, Vector2.one * size, click, out var face);
            icon = Icon(face, art, Mid, Vector2.zero, size * 0.66f); return b;
        }

        /// <summary>Dark counter with the coin icon hanging over its left end.</summary>
        public static Counter Purse(Transform parent, Vector2 anchor, Vector2 offset, int coins, out Juice coin)
        {
            var pill = Plate(parent, "Badge", Night, anchor, offset, new Vector2(236, 76)).transform;
            coin = Icon(pill, "Coin", Left, new Vector2(-18, 0), 96).gameObject.AddComponent<Juice>();
            var c = Text(pill, "", 46, Color.white, Right, new Vector2(-20, 2), new Vector2(140, 60), true).gameObject.AddComponent<Counter>();
            c.Set(coins); return c;
        }

        // ---- Toast ----

        public static void Toast(string s)
        {
            if (current == null) return;
            if (current.toaster == null) current.toaster = Toaster.Create(current.Safe, current.ToastY);
            current.toaster.Show(s);
        }
    }

    /// <summary>One short message that pops in and leaves by itself.</summary>
    public class Toaster : MonoBehaviour
    {
        TextMeshProUGUI text; RectTransform box; Juice juice; float left;

        public static Toaster Create(Transform parent, float y)
        {
            var plate = Ui.Plate(parent, "Badge", Ui.Night, Ui.Top, new Vector2(0, -y), new Vector2(800, 84));
            var t = plate.gameObject.AddComponent<Toaster>(); t.box = plate.rectTransform; t.juice = plate.gameObject.AddComponent<Juice>();
            t.text = Ui.Text(plate.transform, "", 40, Color.white, Ui.Mid, new Vector2(0, 2), new Vector2(740, 70), true); return t;
        }

        public void Show(string s)
        {
            text.text = s; box.sizeDelta = new Vector2(Mathf.Clamp(text.GetPreferredValues(s, 2000, 70).x + 90, 300, 960), 84); text.rectTransform.sizeDelta = box.sizeDelta - new Vector2(60, 14);
            transform.SetAsLastSibling(); gameObject.SetActive(true); juice.Pop(0, 0.22f); left = 1.6f;
        }

        void Update() { left -= Juice.Delta; if (left <= 0) gameObject.SetActive(false); }
    }
}
