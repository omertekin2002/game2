using System.Collections.Generic;
using UnityEngine;

namespace TowerWar.Game
{
    /// <summary>Draws every soldier and particle in a handful of instanced calls.</summary>
    public class Crowd
    {
        readonly Mesh mesh; readonly List<Matrix4x4>[] lists;
        public Crowd(Mesh m) { mesh = m; lists = new List<Matrix4x4>[Art.Teams.Length]; for (int i = 0; i < lists.Length; i++) lists[i] = new List<Matrix4x4>(256); }
        public void Add(int team, Matrix4x4 m) { if (lists[team].Count < 1000) lists[team].Add(m); }
        public void Draw(bool shadows)
        {
            for (int i = 0; i < lists.Length; i++)
            {
                if (lists[i].Count == 0) continue;
                var rp = new RenderParams(Art.Solid(i))
                {
                    shadowCastingMode = shadows ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.Off,
                    receiveShadows = true, worldBounds = new Bounds(Vector3.zero, Vector3.one * 60)
                };
                Graphics.RenderMeshInstanced(rp, mesh, 0, lists[i]);
                lists[i].Clear();
            }
        }
    }

    public class Fx
    {
        struct Bit { public Vector3 P, V, Axis; public float Life, Max, Size; public int Team; }
        struct Ring { public Transform T; public Material M; public float Age, Size; public Color C; }

        readonly List<Bit> bits = new List<Bit>(512); readonly List<Ring> rings = new List<Ring>();
        readonly Crowd chips = new Crowd(Art.Chip); readonly Transform root;
        public float Shake;

        public Fx(Transform parent) { root = parent; }

        public void Burst(Vector3 at, int team, int count, float speed, float size)
        {
            for (int i = 0; i < count && bits.Count < 900; i++)
            {
                var d = Random.insideUnitSphere; d.y = Mathf.Abs(d.y) + 0.5f;
                float life = Random.Range(0.35f, 0.8f);
                bits.Add(new Bit { P = at, V = d * speed * Random.Range(0.5f, 1f), Axis = Random.onUnitSphere, Life = life, Max = life, Size = size * Random.Range(0.6f, 1.2f), Team = team });
            }
        }

        public void Shockwave(Vector3 at, Color c, float size)
        {
            var go = new GameObject("Shockwave", typeof(MeshFilter), typeof(MeshRenderer));
            go.transform.SetParent(root, false); go.transform.position = new Vector3(at.x, 0.07f, at.z);
            go.GetComponent<MeshFilter>().sharedMesh = Art.Quad;
            var m = Art.NewMark(c, 1); go.GetComponent<MeshRenderer>().sharedMaterial = m;
            rings.Add(new Ring { T = go.transform, M = m, Size = size, C = c });
        }

        public void Tick(float dt)
        {
            Shake = Mathf.Max(0, Shake - dt * 1.6f);
            for (int i = bits.Count - 1; i >= 0; i--)
            {
                var b = bits[i]; b.Life -= dt;
                if (b.Life <= 0) { bits[i] = bits[bits.Count - 1]; bits.RemoveAt(bits.Count - 1); continue; }
                b.V.y -= 11f * dt; b.P += b.V * dt;
                if (b.P.y < 0.05f) { b.P.y = 0.05f; b.V = new Vector3(b.V.x * 0.6f, -b.V.y * 0.4f, b.V.z * 0.6f); }
                bits[i] = b;
                chips.Add(b.Team, Matrix4x4.TRS(b.P, Quaternion.AngleAxis(b.Life * 700, b.Axis), Vector3.one * b.Size * Mathf.Clamp01(b.Life / b.Max * 2)));
            }
            chips.Draw(false);
            for (int i = rings.Count - 1; i >= 0; i--)
            {
                var r = rings[i]; r.Age += dt * 2.2f;
                if (r.Age >= 1) { Object.Destroy(r.T.gameObject); Object.Destroy(r.M); rings.RemoveAt(i); continue; }
                float e = 1 - (1 - r.Age) * (1 - r.Age);
                r.T.localScale = Vector3.one * Mathf.Lerp(0.8f, r.Size, e);
                r.M.SetColor("_Color", new Color(r.C.r, r.C.g, r.C.b, 1 - r.Age));
                rings[i] = r;
            }
        }
    }
}
