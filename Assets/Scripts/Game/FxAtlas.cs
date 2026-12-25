using System;
using UnityEngine;

namespace TowerWar.Game
{
    /// <summary>Pictures in the particle atlas, in cell order.</summary>
    public enum Cell { Glow, Puff, Star, Streak, Ring, Petal, Ball, Flake, Leaf, Ribbon, Slash, Rays, Beam, Butterfly, Disc, Stone }

    /// <summary>Paints the 4 by 4 particle atlas at start-up: brightness in rgb, coverage in alpha.</summary>
    public static class FxAtlas
    {
        const int Size = 512, Half = Size / 8;
        static Texture2D texture;

        public static Texture2D Texture
        {
            get
            {
                if (texture != null) return texture;
                texture = new Texture2D(Size, Size, TextureFormat.RGBA32, true) { name = "Fx atlas", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear, anisoLevel = 1 };
                var px = new Color32[Size * Size];
                for (int c = 0; c < 16; c++)
                    for (int y = 0; y < Half * 2; y++)
                        for (int x = 0; x < Half * 2; x++)
                        {
                            // A margin keeps neighbours apart in the smaller mip levels.
                            float u = (x + 0.5f - Half) / (Half - 5), v = (y + 0.5f - Half) / (Half - 5);
                            Paint((Cell)c, u, v, out float light, out float cover);
                            if (Mathf.Abs(u) > 1.03f || Mathf.Abs(v) > 1.03f) cover = 0;
                            byte b = (byte)(255 * Mathf.Clamp01(light));
                            px[(c / 4 * Half * 2 + y) * Size + c % 4 * Half * 2 + x] = new Color32(b, b, b, (byte)(255 * Mathf.Clamp01(cover)));
                        }
                texture.SetPixels32(px); texture.Apply(true, true);
                return texture;
            }
        }

        static float Soft(float edge, float d, float blur) => Mathf.Clamp01((edge - d) / blur + 0.5f);
        static float Hump(float x, float width) => Mathf.Exp(-x * x / (width * width));

        static void Paint(Cell cell, float u, float v, out float light, out float cover)
        {
            float r = Mathf.Sqrt(u * u + v * v), a = Mathf.Atan2(v, u); light = 1; cover = 0;
            switch (cell)
            {
                case Cell.Glow: cover = Mathf.Pow(Mathf.Clamp01(1 - r), 2.2f); break;
                case Cell.Puff:
                {
                    // A cartoon cloud: five overlapping balls lit from above.
                    float best = -1, h = 0;
                    for (int i = 0; i < 6; i++)
                    {
                        float t = i * 1.2566f + 0.4f, k = i == 5 ? 0 : 0.42f, size = i == 5 ? 0.62f : 0.40f + 0.07f * Mathf.Sin(i * 2.4f);
                        float dx = u - Mathf.Cos(t) * k, dy = v - Mathf.Sin(t) * k, d = size - Mathf.Sqrt(dx * dx + dy * dy);
                        if (d > best) { best = d; h = dy / size; }
                    }
                    cover = Mathf.Clamp01(best / 0.16f); cover *= cover * (3 - 2 * cover); light = 0.86f + 0.16f * h; break;
                }
                case Cell.Star:
                {
                    float arms = Mathf.Max(Hump(v, 0.05f * (1.05f - Mathf.Abs(u))) * (1 - Mathf.Abs(u)), Hump(u, 0.05f * (1.05f - Mathf.Abs(v))) * (1 - Mathf.Abs(v)));
                    float p = (u + v) * 0.707f, q = (u - v) * 0.707f;
                    float small = Mathf.Max(Hump(q, 0.04f) * Mathf.Clamp01(1 - Mathf.Abs(p) * 1.9f), Hump(p, 0.04f) * Mathf.Clamp01(1 - Mathf.Abs(q) * 1.9f));
                    cover = Mathf.Max(Mathf.Sqrt(arms), small * 0.8f) + Mathf.Pow(Mathf.Clamp01(1 - r * 1.7f), 1.6f); break;
                }
                case Cell.Streak: { float w = 0.34f * Mathf.Clamp01((v + 1) * 0.62f) * Mathf.Sqrt(Mathf.Clamp01((1 - v) * 3)); cover = Soft(w, Mathf.Abs(u), 0.22f) * Mathf.Clamp01((v + 1) * 0.8f) * Mathf.Clamp01((1 - v) * 8); break; }
                case Cell.Ring: cover = Mathf.Clamp01((1 - r) * 14) * Mathf.Pow(Mathf.Clamp01(r), 12) + 0.05f * Soft(0.95f, r, 0.1f); break;
                case Cell.Petal:
                {
                    float y = (v + 1) * 0.5f, w = 0.62f * Mathf.Sin(Mathf.PI * Mathf.Pow(Mathf.Clamp01(y), 0.72f)); if (y > 0.86f) w -= 0;
                    cover = Soft(w, Mathf.Abs(u), 0.09f) * Soft(0.5f + Mathf.Abs(u) * 1.6f + 0.32f, v, 0.09f); light = 0.80f + 0.2f * y; break;
                }
                case Cell.Ball: cover = Soft(0.95f, r, 0.07f); light = 0.30f + 0.32f * Mathf.Clamp01(v * 0.6f + u * 0.4f + 0.2f) + 0.75f * Mathf.Pow(Mathf.Clamp01(1 - Mathf.Sqrt((u - 0.32f) * (u - 0.32f) + (v - 0.38f) * (v - 0.38f)) * 1.9f), 1.5f); break;
                case Cell.Flake:
                {
                    float t = Mathf.Repeat(a + Mathf.PI / 6, Mathf.PI / 3) - Mathf.PI / 6, x = r * Mathf.Cos(t), y = Mathf.Abs(r * Mathf.Sin(t));
                    float arm = Soft(0.07f, y, 0.06f) * Soft(0.95f, x, 0.06f), twig = Soft(0.06f, Mathf.Abs(y - (x - 0.48f) * 0.8f), 0.06f) * Soft(0.27f, y, 0.06f) * Soft(-0.45f, -x, 0.06f);
                    cover = Mathf.Max(arm, twig) + 0.6f * Mathf.Clamp01(1 - r * 3); break;
                }
                case Cell.Leaf: { float w = 0.46f * Mathf.Sin(Mathf.PI * Mathf.Clamp01((v + 1) * 0.5f)); cover = Soft(w, Mathf.Abs(u), 0.08f); light = (u > 0 ? 0.96f : 0.78f) - 0.25f * Hump(u, 0.05f); break; }
                case Cell.Ribbon: { float x = u - 0.34f * Mathf.Sin(v * 4.2f); cover = Soft(0.32f, Mathf.Abs(x), 0.08f) * Soft(0.95f, Mathf.Abs(v), 0.08f); light = 0.78f + 0.24f * Mathf.Cos(v * 4.2f); break; }
                case Cell.Slash:
                {
                    // A crescent: one circle minus another, brightest along its outer edge.
                    float outer = 0.96f - r, inner = Mathf.Sqrt((u + 0.30f) * (u + 0.30f) + v * v) - 0.86f;
                    float k = Mathf.Min(outer, inner); cover = Mathf.Clamp01(k / 0.05f) * (0.45f + 0.55f * Mathf.Clamp01(1 - outer * 3)); break;
                }
                case Cell.Rays: { float k = 0.5f + 0.5f * Mathf.Cos(a * 12); cover = Mathf.Clamp01((k - 0.35f) * 2.2f) * Mathf.Pow(Mathf.Clamp01(1 - r), 0.9f) * Mathf.Clamp01(r * 2.4f); break; }
                case Cell.Beam: { float x = Mathf.Abs(u); cover = (0.62f * Hump(u, 0.55f) + 0.7f * Hump(u, 0.22f)) * Mathf.Clamp01((1 - x) * 4) * Mathf.Pow(Mathf.Clamp01((1 - v) * 0.5f), 0.55f) * Mathf.Clamp01((v + 1) * 5); break; }
                case Cell.Butterfly:
                {
                    float x = Mathf.Abs(u), up = Mathf.Sqrt((x - 0.48f) * (x - 0.48f) + (v - 0.30f) * (v - 0.30f) * 1.25f), low = Mathf.Sqrt((x - 0.36f) * (x - 0.36f) + (v + 0.38f) * (v + 0.38f));
                    float body = Soft(0.075f, x, 0.04f) * Soft(0.55f, Mathf.Abs(v), 0.08f), wing = Mathf.Max(Soft(0.44f, up, 0.06f), Soft(0.30f, low, 0.06f));
                    cover = Mathf.Max(wing, body); light = body > 0.4f ? 0.15f : up < 0.24f || low < 0.14f ? 1 : 0.62f; break;
                }
                case Cell.Disc: cover = Mathf.SmoothStep(0, 1, Mathf.Clamp01((1 - r) * 2.1f)); break;
                case Cell.Stone:
                {
                    // A faceted lump: seven sides, three tones.
                    float s = Mathf.PI * 2 / 7, t = Mathf.Repeat(a, s) - s / 2, edge = 0.88f * Mathf.Cos(s / 2) / Mathf.Cos(t); int f = (int)(Mathf.Repeat(a, Mathf.PI * 2) / s);
                    cover = Soft(edge, r, 0.06f); light = r < edge * 0.5f ? 0.92f : f == 0 || f == 1 ? 1f : f == 2 || f == 6 ? 0.8f : 0.56f; break;
                }
            }
        }
    }
}
