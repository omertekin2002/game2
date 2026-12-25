using UnityEngine;

namespace TowerWar.Game
{
    public enum Track { None, Menu, Battle1, Battle2, Battle3, Boss }

    /// <summary>Plays the sounds and music in Resources/Audio. Music crossfades between screens and dips under fanfares.</summary>
    public class Sfx : MonoBehaviour
    {
        const float FadeTime = 0.9f, MenuVolume = 0.30f, BattleVolume = 0.24f, Ducked = 0.22f;

        struct Voice { public AudioSource Source; public float Ends; public int Rank; }

        // Higher ranks may cut off lower ones when every voice is busy. Crowd sounds may only fill a few voices.
        const int Crowd = 0, Normal = 1, Important = 2, CrowdVoices = 5;
        readonly Voice[] voices = new Voice[12];
        readonly AudioSource[] decks = new AudioSource[2]; readonly float[] fades = new float[2];
        int deck; Track track; float duck = 1, duckUntil, lastPop, lastClash, lastCannon, lastMagic, lastGallop, lastCoin; int combo, clashes, coins;
        AudioClip pop, capture, lost, link, cut, click, win, lose, rush, level, cannon, magic, gallop, star, coin;
        readonly AudioClip[] clash = new AudioClip[3];

        public void Init()
        {
            for (int i = 0; i < voices.Length; i++) voices[i].Source = NewSource();
            for (int i = 0; i < decks.Length; i++) { decks[i] = NewSource(); decks[i].loop = true; decks[i].priority = 0; decks[i].volume = 0; }
            pop = Load("Pop"); capture = Load("Capture"); lost = Load("Lost"); link = Load("Link"); cut = Load("Cut"); click = Load("Click");
            win = Load("Win"); lose = Load("Lose"); rush = Load("Rush"); level = Load("LevelUp"); cannon = Load("Cannon"); magic = Load("Magic");
            gallop = Load("Gallop"); star = Load("Star"); coin = Load("Coin");
            for (int i = 0; i < clash.Length; i++) clash[i] = Load("Clash" + (i + 1));
        }

        AudioSource NewSource() { var s = gameObject.AddComponent<AudioSource>(); s.playOnAwake = false; s.spatialBlend = 0; return s; }
        static AudioClip Load(string name) => Resources.Load<AudioClip>("Audio/" + name);

        /// <summary>Applies the player's sound setting.</summary>
        public void Refresh()
        {
            bool on = Save.Data.Sound;
            if (!on) foreach (var v in voices) v.Source.Stop();
            foreach (var d in decks)
                if (d.clip != null) { if (!on) d.Pause(); else if (!d.isPlaying) { d.UnPause(); if (!d.isPlaying) d.Play(); } }
        }

        // ---- Music ----

        public static Track TrackFor(int level, bool boss) => boss ? Track.Boss : ((level - 1) / 10 % 5) switch { 0 => Track.Battle1, 1 => Track.Battle2, 2 => Track.Battle2, 3 => Track.Battle3, _ => Track.Battle1 };

        public void Music(Track next)
        {
            if (next == track) return;
            track = next; deck = 1 - deck; var d = decks[deck];
            // Going straight back to the music that is still fading out just turns the fade around.
            if (d.clip != null && d.clip.name == next.ToString()) return;
            d.Stop(); fades[deck] = 0; d.volume = 0; Unload(d);
            if (next == Track.None) return;
            d.clip = Load(next.ToString());
            if (Save.Data.Sound) d.Play();
        }

        static void Unload(AudioSource d) { var old = d.clip; d.clip = null; if (old != null) Resources.UnloadAsset(old); }

        void Duck(float seconds) => duckUntil = Mathf.Max(duckUntil, Time.unscaledTime + seconds);

        void Update()
        {
            float dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);
            bool low = Time.unscaledTime < duckUntil;
            duck = Mathf.MoveTowards(duck, low ? Ducked : 1, dt * (low ? 8 : 1.1f));
            float full = (track == Track.Menu ? MenuVolume : BattleVolume) * duck;
            for (int i = 0; i < decks.Length; i++)
            {
                if (decks[i].clip == null) continue;
                fades[i] = Mathf.MoveTowards(fades[i], i == deck ? 1 : 0, dt / FadeTime);
                // Equal-power curves keep the loudness steady through a crossfade.
                decks[i].volume = Mathf.Sin(fades[i] * Mathf.PI * 0.5f) * full;
                if (i != deck && fades[i] <= 0) { decks[i].Stop(); Unload(decks[i]); }
            }
        }

        // ---- Effects ----

        void Play(AudioClip c, float volume, float pitch = 1f, int rank = Normal)
        {
            if (c == null || !Save.Data.Sound) return;
            float now = Time.unscaledTime; int pick = -1, crowd = 0;
            for (int i = 0; i < voices.Length; i++)
            {
                if (voices[i].Ends <= now) { pick = i; continue; }
                if (voices[i].Rank == Crowd) crowd++;
            }
            if (rank == Crowd && (pick < 0 || crowd >= CrowdVoices)) return;
            if (pick < 0)
                for (int i = 0; i < voices.Length; i++)
                    if (voices[i].Rank <= rank && (pick < 0 || voices[i].Rank < voices[pick].Rank || voices[i].Rank == voices[pick].Rank && voices[i].Ends < voices[pick].Ends)) pick = i;
            if (pick < 0) return;
            var s = voices[pick].Source; s.pitch = pitch; s.volume = volume; s.clip = c; s.Play();
            voices[pick].Ends = now + c.length / pitch; voices[pick].Rank = rank;
        }

        static bool TooSoon(ref float last, float gap)
        {
            float now = Time.unscaledTime;
            if (now - last < gap) return true;
            last = now; return false;
        }

        static readonly int[] Scale = { 0, 2, 4, 7, 9 };
        static float Climb(int step) => Mathf.Pow(2, (Scale[step % 5] + 12 * (step / 5)) / 12f);

        /// <summary>Pops climb a pentatonic scale while soldiers keep landing.</summary>
        public void Pop()
        {
            float since = Time.unscaledTime - lastPop;
            if (TooSoon(ref lastPop, 0.05f)) return;
            combo = since < 0.6f ? combo + 1 : 0;
            Play(pop, 0.26f, Climb(Mathf.Min(combo / 2, 12)) * 0.8f, Crowd);
        }

        public void Clash() { if (!TooSoon(ref lastClash, 0.07f)) Play(clash[clashes++ % clash.Length], 0.2f, Random.Range(0.92f, 1.12f), Crowd); }
        public void Cannon() { if (!TooSoon(ref lastCannon, 0.08f)) Play(cannon, 0.36f, Random.Range(0.92f, 1.08f)); }
        /// <summary>A mage tower's slowing field at work.</summary>
        public void Magic() { if (!TooSoon(ref lastMagic, 0.45f)) Play(magic, 0.34f, Random.Range(0.95f, 1.05f)); }
        /// <summary>Cavalry setting off.</summary>
        public void Gallop() { if (!TooSoon(ref lastGallop, 0.5f)) Play(gallop, 0.26f, Random.Range(0.95f, 1.06f), Crowd); }
        public void Capture() { Duck(0.7f); Play(capture, 0.62f, 1, Important); }
        public void Lost() => Play(lost, 0.55f, 1, Important);
        public void Level() => Play(level, 0.42f);
        public void Link() => Play(link, 0.42f);
        public void Cut() => Play(cut, 0.42f);
        public void Click() => Play(click, 0.5f);
        public void Rush() => Play(rush, 0.65f, 1, Important);
        public void Win() { Duck(win.length - 0.4f); Play(win, 0.72f, 1, Important); }
        public void Lose() { Duck(lose.length - 0.3f); Play(lose, 0.65f, 1, Important); }
        /// <param name="index">The second and third stars of a result ring higher.</param>
        public void Star(int index = 0) => Play(star, 0.6f, Climb(index * 2), Important);
        /// <summary>The battle clock takes a star away.</summary>
        public void StarLost() => Play(star, 0.45f, 0.55f, Important);
        /// <summary>Coins landing in the purse climb in pitch like pops do.</summary>
        public void Coin()
        {
            float since = Time.unscaledTime - lastCoin;
            if (TooSoon(ref lastCoin, 0.045f)) return;
            coins = since < 0.4f ? coins + 1 : 0;
            Play(coin, 0.36f, Mathf.Min(1 + coins * 0.03f, 1.4f));
        }
    }
}
