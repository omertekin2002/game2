using System;
using UnityEngine;

namespace TowerWar.Game
{
    /// <summary>All audio is synthesised at start-up, so the project ships no sound files.</summary>
    public class Sfx : MonoBehaviour
    {
        const int Rate = 44100;
        AudioSource[] voices; AudioSource music; int next; float lastPop; int combo;
        AudioClip pop, clash, capture, lost, link, cut, click, win, lose, rush, level, cannon;

        public void Init()
        {
            voices = new AudioSource[10];
            for (int i = 0; i < voices.Length; i++) { voices[i] = gameObject.AddComponent<AudioSource>(); voices[i].playOnAwake = false; }
            pop = Make("pop", 0.09f, t => Tone(520 + 900 * t, t) * Decay(t, 45));
            clash = Make("clash", 0.07f, t => (Noise() * 0.5f + Tone(190, t) * 0.5f) * Decay(t, 60));
            capture = Notes("capture", new[] { 523f, 659f, 784f, 1047f }, 0.07f, 0.35f);
            lost = Notes("lost", new[] { 392f, 311f, 233f }, 0.1f, 0.35f);
            level = Notes("level", new[] { 784f, 1175f }, 0.06f, 0.2f);
            link = Make("link", 0.16f, t => Tone(300 + 1700 * t, t) * Decay(t, 18));
            cut = Make("cut", 0.14f, t => (Noise() * 0.6f + Tone(900 - 4000 * t, t) * 0.4f) * Decay(t, 28));
            click = Make("click", 0.06f, t => Tone(680, t) * Decay(t, 70));
            rush = Make("rush", 0.7f, t => (Tone(180 + 900 * t, t) + Tone(270 + 1350 * t, t)) * 0.45f * Mathf.Sin(Mathf.PI * t / 0.7f));
            cannon = Make("cannon", 0.22f, t => (Noise() * 0.5f * Decay(t, 40) + Tone(150 - 300 * t, t) * Decay(t, 16)));
            win = Notes("win", new[] { 523f, 659f, 784f, 1047f, 784f, 1047f, 1319f }, 0.11f, 0.7f);
            lose = Notes("lose", new[] { 392f, 349f, 311f, 262f }, 0.2f, 0.6f);
            music = gameObject.AddComponent<AudioSource>(); music.clip = Song(); music.loop = true; music.volume = 0.16f;
            Refresh();
        }

        public void Refresh() { if (Save.Data.Sound) { if (!music.isPlaying) music.Play(); } else music.Stop(); }

        void Play(AudioClip c, float vol = 0.6f, float pitch = 1f)
        {
            if (!Save.Data.Sound) return;
            var v = voices[next++ % voices.Length];
            v.pitch = pitch; v.volume = vol; v.clip = c; v.Play();
        }

        /// <summary>Pops climb a pentatonic scale while soldiers keep landing.</summary>
        public void Pop()
        {
            float now = Time.unscaledTime;
            if (now - lastPop < 0.05f) return;
            combo = now - lastPop < 0.6f ? combo + 1 : 0; lastPop = now;
            int[] scale = { 0, 2, 4, 7, 9 }; int s = Mathf.Min(combo / 2, 12);
            Play(pop, 0.26f, Mathf.Pow(2, (scale[s % 5] + 12 * (s / 5)) / 12f) * 0.8f);
        }
        float lastClash;
        public void Clash() { if (Time.unscaledTime - lastClash < 0.07f) return; lastClash = Time.unscaledTime; Play(clash, 0.16f, UnityEngine.Random.Range(0.9f, 1.2f)); }
        public void Capture() => Play(capture, 0.6f);
        public void Lost() => Play(lost, 0.5f);
        public void Level() => Play(level, 0.35f);
        public void Link() => Play(link, 0.4f);
        public void Cut() => Play(cut, 0.4f);
        public void Click() => Play(click, 0.5f);
        public void Rush() => Play(rush, 0.6f);
        public void Cannon() => Play(cannon, 0.3f, UnityEngine.Random.Range(0.9f, 1.1f));
        public void Win() => Play(win, 0.7f);
        public void Lose() => Play(lose, 0.6f);

        static readonly System.Random rng = new System.Random(5);
        static float Noise() => (float)rng.NextDouble() * 2 - 1;
        static float Tone(float f, float t) { float p = 2 * Mathf.PI * f * t; return Mathf.Sin(p) * 0.8f + Mathf.Sin(p * 2) * 0.15f; }
        static float Decay(float t, float k) => Mathf.Exp(-t * k) * Mathf.Min(1, t * 400);

        static AudioClip Make(string name, float len, Func<float, float> f)
        {
            var d = new float[(int)(len * Rate)];
            for (int i = 0; i < d.Length; i++) d[i] = Mathf.Clamp(f(i / (float)Rate) * Mathf.Min(1, (d.Length - i) / 300f), -1, 1);
            var c = AudioClip.Create(name, d.Length, 1, Rate, false); c.SetData(d, 0); return c;
        }

        static AudioClip Notes(string name, float[] notes, float gap, float tail) => Make(name, gap * notes.Length + tail, t =>
        {
            float s = 0;
            for (int i = 0; i < notes.Length; i++) { float u = t - i * gap; if (u >= 0) s += Tone(notes[i], u) * Decay(u, i == notes.Length - 1 ? 6 : 12) * 0.5f; }
            return s;
        });

        static AudioClip Song()
        {
            const float beat = 60f / 104f / 2f; const int steps = 64;
            var d = new float[(int)(beat * steps * Rate)];
            int[] roots = { 0, -3, 5, 7 }; int[] tune = { 0, 4, 7, 12, 9, 7, 4, 7, 0, 7, 12, 14, 12, 9, 7, 4 };
            void Note(int step, float semis, float vol, float k)
            {
                float f = 261.63f * Mathf.Pow(2, semis / 12f); int start = (int)(step * beat * Rate), len = (int)(1.2f * Rate);
                // Wrapping note tails to the start keeps the loop seamless.
                for (int i = 0; i < len; i++) { float t = i / (float)Rate; d[(start + i) % d.Length] += Tone(f, t) * Decay(t, k) * Mathf.Min(1, (len - i) / 800f) * vol; }
            }
            for (int s = 0; s < steps; s++)
            {
                int root = roots[s / 16];
                if (s % 4 == 0) Note(s, root - 12, 0.4f, 5);
                if (s % 8 == 4) { Note(s, root + 4, 0.14f, 7); Note(s, root + 7, 0.14f, 7); }
                if ((s * 5 + s / 16) % 8 < 5) Note(s, root + tune[(s + s / 32 * 3) % 16], 0.2f, 9);
            }
            for (int i = 0; i < d.Length; i++) d[i] = Mathf.Clamp(d[i], -1, 1);
            var c = AudioClip.Create("Song", d.Length, 1, Rate, false); c.SetData(d, 0); return c;
        }
    }
}
