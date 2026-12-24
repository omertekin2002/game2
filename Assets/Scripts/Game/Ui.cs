using System;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.UI;

namespace TowerWar.Game
{
    /// <summary>Small toolkit for building the interface in code.</summary>
    public class Ui : MonoBehaviour
    {
        public static readonly Color Ink = new Color(0.13f, 0.15f, 0.30f), Blue = new Color(0.13f, 0.52f, 1f), Green = new Color(0.20f, 0.76f, 0.35f),
            Gold = new Color(1f, 0.74f, 0.12f), Paper = new Color(1f, 0.985f, 0.95f), Red = new Color(1f, 0.32f, 0.34f), Mute = new Color(0.55f, 0.58f, 0.70f);

        static TMP_FontAsset font; static Material outline; static Sprite round, circle, star;
        static Ui current; Coroutine toast; RectTransform toastBox; TextMeshProUGUI toastText;
        public RectTransform Safe { get; private set; }
        Canvas canvas; Rect lastSafe; Vector2Int lastScreen;

        public static TMP_FontAsset Font
        {
            get
            {
                if (font == null) { font = TMP_FontAsset.CreateFontAsset(Resources.Load<Font>("Fonts/LilitaOne")); font.name = "LilitaOne"; }
                return font;
            }
        }

        public static Material OutlineMaterial
        {
            get
            {
                if (outline != null) return outline;
                outline = new Material(Font.material);
                outline.EnableKeyword("OUTLINE_ON");
                outline.SetFloat(ShaderUtilities.ID_FaceDilate, 0.18f);
                outline.SetFloat(ShaderUtilities.ID_OutlineWidth, 0.26f);
                outline.SetColor(ShaderUtilities.ID_OutlineColor, Ink);
                return outline;
            }
        }

        static Sprite Paint(int size, Func<float, float, float> alpha, Vector4 border)
        {
            var t = new Texture2D(size, size, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++) px[y * size + x] = new Color32(255, 255, 255, (byte)(255 * Mathf.Clamp01(alpha(x + 0.5f, y + 0.5f))));
            t.SetPixels32(px); t.Apply();
            return Sprite.Create(t, new Rect(0, 0, size, size), Vector2.one * 0.5f, 100, 0, SpriteMeshType.FullRect, border);
        }

        static Sprite Round => round != null ? round : round = Paint(96, (x, y) =>
        {
            float dx = Mathf.Max(0, Mathf.Abs(x - 48) - 8), dy = Mathf.Max(0, Mathf.Abs(y - 48) - 8);
            return 40.5f - Mathf.Sqrt(dx * dx + dy * dy);
        }, Vector4.one * 44);

        public static Sprite Circle => circle != null ? circle : circle = Paint(128, (x, y) => 63 - Vector2.Distance(new Vector2(x, y), Vector2.one * 64), Vector4.zero);

        public static Sprite Star => star != null ? star : star = Paint(128, (x, y) =>
        {
            var p = new Vector2(x - 64, y - 62); float a = Mathf.Repeat(Mathf.Atan2(p.x, p.y), Mathf.PI * 2 / 5) - Mathf.PI / 5;
            // Distance to the edge between an outer tip and the inner notch, folded into one fifth of the star.
            Vector2 q = p.magnitude * new Vector2(Mathf.Cos(a), Mathf.Abs(Mathf.Sin(a)));
            Vector2 notch = new Vector2(30, 0), tip = 60 * new Vector2(Mathf.Cos(Mathf.PI / 5), Mathf.Sin(Mathf.PI / 5));
            Vector2 e = (tip - notch).normalized; return -Vector2.Dot(q - notch, new Vector2(e.y, -e.x)) + 1;
        }, Vector4.zero);

        public static Ui Create()
        {
            var go = new GameObject("UI", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var ui = go.AddComponent<Ui>(); current = ui;
            ui.canvas = go.GetComponent<Canvas>(); ui.canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var s = go.GetComponent<CanvasScaler>(); s.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            s.referenceResolution = new Vector2(1080, 1920); s.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
            if (EventSystem.current == null) new GameObject("EventSystem", typeof(EventSystem), typeof(InputSystemUIInputModule));
            ui.Safe = Node("Safe", go.transform); Stretch(ui.Safe);
            ui.FitSafe();
            return ui;
        }

        void Update() => FitSafe();

        void FitSafe()
        {
            var area = Screen.safeArea; var size = new Vector2Int(Screen.width, Screen.height);
            if (area == lastSafe && size == lastScreen) return;
            lastSafe = area; lastScreen = size;
            Safe.anchorMin = new Vector2(area.xMin / size.x, area.yMin / size.y); Safe.anchorMax = new Vector2(area.xMax / size.x, area.yMax / size.y);
        }

        static readonly List<RaycastResult> hits = new List<RaycastResult>();
        public static bool Blocks(Vector2 screen)
        {
            if (EventSystem.current == null) return false;
            hits.Clear(); EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = screen }, hits);
            return hits.Count > 0;
        }

        public void Clear() { StopAllCoroutines(); toastBox = null; foreach (Transform c in Safe) Destroy(c.gameObject); }

        public static RectTransform Node(string name, Transform parent)
        {
            var r = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>(); r.SetParent(parent, false); return r;
        }

        public static void Stretch(RectTransform r) { r.anchorMin = Vector2.zero; r.anchorMax = Vector2.one; r.offsetMin = r.offsetMax = Vector2.zero; }

        /// <param name="anchor">Point on the parent that the element's own matching point is pinned to.</param>
        public static RectTransform Place(RectTransform r, Vector2 anchor, Vector2 offset, Vector2 size)
        { r.anchorMin = r.anchorMax = r.pivot = anchor; r.anchoredPosition = offset; r.sizeDelta = size; return r; }

        public static Image Box(Transform parent, Color c, Vector2 anchor, Vector2 offset, Vector2 size, Sprite sprite = null, bool solid = false)
        {
            var i = Node("Box", parent).gameObject.AddComponent<Image>();
            i.sprite = sprite != null ? sprite : Round; i.type = sprite != null ? Image.Type.Simple : Image.Type.Sliced; i.color = c; i.raycastTarget = solid;
            Place(i.rectTransform, anchor, offset, size); return i;
        }

        public static TextMeshProUGUI Text(Transform parent, string s, float size, Color c, Vector2 anchor, Vector2 offset, Vector2 box, bool outlined = false)
        {
            var t = Node("Text", parent).gameObject.AddComponent<TextMeshProUGUI>();
            t.font = Font; if (outlined) t.fontSharedMaterial = OutlineMaterial;
            t.text = s; t.fontSize = size; t.color = c; t.alignment = TextAlignmentOptions.Center; t.raycastTarget = false;
            t.enableAutoSizing = true; t.fontSizeMax = size; t.fontSizeMin = size * 0.5f;
            Place(t.rectTransform, anchor, offset, box); return t;
        }

        /// <summary>Chunky button with a darker lip; children go on the returned face.</summary>
        public static Button Button(Transform parent, Color c, Vector2 anchor, Vector2 offset, Vector2 size, Action click, out RectTransform face)
        {
            var root = Box(parent, Color.Lerp(c, Ink, 0.38f), anchor, offset, size, null, true);
            var top = Box(root.transform, c, new Vector2(0.5f, 1), Vector2.zero, size - new Vector2(0, 14)); face = top.rectTransform;
            var b = root.gameObject.AddComponent<Button>(); b.targetGraphic = top;
            var colours = b.colors; colours.pressedColor = new Color(0.8f, 0.8f, 0.85f); colours.disabledColor = new Color(0.78f, 0.78f, 0.8f, 0.75f); b.colors = colours;
            b.onClick.AddListener(() => click());
            return b;
        }

        public static Button Button(Transform parent, string label, float text, Color c, Vector2 anchor, Vector2 offset, Vector2 size, Action click)
        {
            var b = Button(parent, c, anchor, offset, size, click, out var face);
            Text(face, label, text, Color.white, Vector2.one * 0.5f, Vector2.zero, size - new Vector2(30, 24), true); return b;
        }

        public static void Coin(Transform parent, Vector2 anchor, Vector2 offset, float size)
        {
            var c = Box(parent, new Color(0.88f, 0.55f, 0.05f), anchor, offset, Vector2.one * size, Circle);
            Box(c.transform, Gold, Vector2.one * 0.5f, Vector2.zero, Vector2.one * size * 0.8f, Circle);
            Box(c.transform, new Color(1, 0.93f, 0.55f), Vector2.one * 0.5f, Vector2.zero, Vector2.one * size * 0.5f, Star);
        }

        public static IEnumerator PopIn(Transform t, float delay = 0f, float time = 0.32f)
        {
            t.localScale = Vector3.zero;
            if (delay > 0) yield return new WaitForSeconds(delay);
            for (float a = 0; a < 1 && t != null; a += Time.deltaTime / time)
            {
                float k = a - 1; t.localScale = Vector3.one * (1 + 2.7f * k * k * k + 1.7f * k * k); yield return null;
            }
            if (t != null) t.localScale = Vector3.one;
        }

        public static void Toast(string s) { if (current != null) { if (current.toast != null) current.StopCoroutine(current.toast); current.toast = current.StartCoroutine(current.ShowToast(s)); } }

        IEnumerator ShowToast(string s)
        {
            if (toastBox == null)
            {
                toastBox = Box(Safe, new Color(Ink.r, Ink.g, Ink.b, 0.9f), new Vector2(0.5f, 0), new Vector2(0, 300), new Vector2(820, 96)).rectTransform;
                toastText = Text(toastBox, "", 44, Color.white, Vector2.one * 0.5f, Vector2.zero, new Vector2(770, 80));
            }
            toastText.text = s; toastBox.gameObject.SetActive(true);
            yield return PopIn(toastBox, 0, 0.18f); yield return new WaitForSeconds(1.2f);
            if (toastBox != null) toastBox.gameObject.SetActive(false);
        }
    }
}
