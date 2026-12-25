Shader "Keepfall/Path"
{
    // Ground markings and the finger trail. Everything except the trail is drawn at the end of the opaque queue, after the
    // soldiers, so it sits under their feet and still receives their shadows.
    Properties
    {
        _Color ("Color", Color) = (1,1,1,1)
        _Shape ("0 road, 1 ring, 2 disc, 3 frost field, 4 target, 5 trail, 6 arrowhead in a crowd", Float) = 0
        _Phase ("Arrow travel", Float) = 0 _Bad ("Forbidden", Range(0,1)) = 0 _Rush ("Rush", Range(0,1)) = 0
        [Enum(UnityEngine.Rendering.CompareFunction)] _Depth ("Depth test", Float) = 4 [Enum(UnityEngine.Rendering.CompareFunction)] _Where ("Stencil test", Float) = 8
        _Edge ("Dark casing, for roads that lie on top", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent-10" "RenderPipeline"="UniversalPipeline" }
        HLSLINCLUDE
            #include "Keepfall.hlsl"
            CBUFFER_START(UnityPerMaterial)
                half4 _Color; float _Shape, _Phase; half _Bad, _Rush, _Edge; float _Depth, _Where;
            CBUFFER_END
            // Roads: uv is the place along and across in world units; size is length, width, opacity and half the width of the
            // arrowhead; quiet holds the centre and half length of two stretches that fade beside other towers.
            struct A { float4 p : POSITION; float2 uv : TEXCOORD0; float4 size : TEXCOORD1; float4 quiet : TEXCOORD2; half4 c : COLOR; };
            struct V { float4 p : SV_POSITION; float2 uv : TEXCOORD0; float4 size : TEXCOORD1; float3 w : TEXCOORD2; float4 quiet : TEXCOORD3; half4 c : COLOR; };
            V vert(A i) { V o; o.w = TransformObjectToWorld(i.p.xyz); o.p = TransformWorldToHClip(o.w); o.uv = i.uv; o.size = i.size; o.quiet = i.quiet; o.c = i.c; return o; }

            half4 Road(V i)
            {
                float wide = i.size.w, tall = min(wide * 1.42, i.size.x * 0.8), neck = i.size.x - tall * 0.8;
                float2 b = float2(max(neck, i.size.y), i.size.y) * 0.5, q = abs(i.uv - float2(b.x, 0)) - b + b.y;
                float side = abs(i.uv.y), aa = fwidth(i.uv.y) * 0.8 + 0.002;
                float shaft = length(max(q, 0)) + min(max(q.x, q.y), 0) - b.y;
                // The arrowhead points at the foot of the target. Its corners are rounded a little.
                const float r = 0.045; float2 n = normalize(float2(wide, tall)), h = float2(i.uv.x - i.size.x, side);
                float2 e = float2(dot(h, n) + r, -tall - h.x + r); float head = length(max(e, 0)) + min(max(e.x, e.y), 0) - r;
                float d = min(shaft, head), along = saturate(i.uv.x / max(i.size.x, 0.01)); half tip = 1 - smoothstep(-aa, aa, head);
                half inside = 1 - smoothstep(-aa, aa, d);
                half rim = smoothstep(-0.032 - aa, -0.032 + aa, d);                                     // dark outer edge
                half line_ = smoothstep(-0.060 - aa, -0.060 + aa, d - 0.012 * tip) * (1 - rim);          // bright inner kerb
                half3 fill = _Color.rgb * lerp(0.60h, 0.86h, along);
                half pulse = pow(saturate(1 - abs(frac(i.uv.x * 0.22 - _Phase * 0.22) - 0.5) * 3.2), 2);
                fill += (_Color.rgb * 0.4h + 0.10h) * pulse * (0.4h + 0.5h * _Rush);
                // Chevrons with a pointed nose that ride towards the target.
                float t = frac((i.uv.x + side * 0.85 - _Phase) / 0.56), w = 0.30;
                float soft = aa / 0.56 + 0.02;
                half chev = smoothstep(0, soft, t) * (1 - smoothstep(w, w + soft, t)) * (1 - smoothstep(b.y * 0.56 - aa, b.y * 0.56 + aa, side));
                chev *= smoothstep(0.02, 0.22, i.uv.x) * (1 - smoothstep(neck - 0.22, neck - 0.06, i.uv.x)) * (1 - _Bad);
                half3 c = lerp(fill, lerp(_Color.rgb, 1, 0.78h), chev * lerp(0.72h, 1, along));
                c = lerp(c, _Color.rgb * 1.05h + 0.05h, tip);
                c = lerp(c, lerp(_Color.rgb, 1, lerp(0.45h, 0.92h, tip)), line_ * lerp(0.85h, 1, tip));
                c = lerp(c, _Color.rgb * 0.20h, rim * 0.92h);
                // A forbidden road breaks into slanted bars.
                half bars = smoothstep(0.42, 0.42 + soft, abs(frac((i.uv.x + i.uv.y) / 0.36) - 0.5) * 2);
                half a = inside * lerp(lerp(0.90h, 0.97h, max(chev, max(rim, line_))), max(bars, tip) * 0.95h, _Bad);
                // The casing darkens whatever this road crosses; beyond it a faint glow.
                half casing = (1 - smoothstep(0.045 - aa, 0.045 + aa, d)) * (1 - inside) * 0.72h * _Edge;
                half halo = saturate(1 - d / 0.11); halo = halo * halo * (1 - inside) * (1 - _Edge * step(d, 0.045)) * (0.17h + 0.12h * _Rush);
                half all = saturate(a + casing + halo);
                c = (c * a + _Color.rgb * 0.10h * casing + lerp(_Color.rgb, 1, 0.15h) * halo) / max(a + casing + halo, 0.001h);
                c *= lerp(0.52h, 1, SunShadow(i.w));
                float2 near = smoothstep(i.quiet.yw * 0.45, i.quiet.yw, abs(i.uv.x - i.quiet.xz));
                return half4(c, all * _Color.a * i.size.z * lerp(0.20h, 1, near.x * near.y));
            }

            half4 frag(V i) : SV_Target
            {
                half4 c = _Color; float2 q = i.uv - 0.5; float r = length(q) * 2, turn = atan2(q.y, q.x) / 6.2832;
                if (_Shape < 0.5) return Road(i);
                if (_Shape > 5.5) { clip(i.uv.x - i.size.x + i.size.w * 1.42); c = Road(i); clip(c.a - 0.3h); c.a *= 0.62h; return c; }
                if (_Shape < 1.5) c.a *= (1 - smoothstep(0.94, 1.0, r)) * (0.16 + 0.84 * smoothstep(0.80, 0.86, r));
                else if (_Shape < 2.5) c.a *= 1 - smoothstep(0.94, 1.0, r);
                else if (_Shape < 3.5)
                {
                    // Cold mist: spiral wisps, a crisp rim and a slowly turning ring of runes.
                    float t = _Time.y; half outer = 1 - smoothstep(0.985, 1.0, r);
                    half swirl = 0.5 + 0.5 * sin(turn * 18.85 + r * 9 - t * 1.1), wisp = 0.5 + 0.5 * sin(turn * 31.42 - r * 13 - t * 0.7);
                    half rim = smoothstep(0.965, 0.978, r), runes = smoothstep(0.86, 0.87, r) * (1 - smoothstep(0.925, 0.935, r));
                    float k = frac(turn * 26 + t * 0.12); runes *= smoothstep(0.12, 0.16, abs(k - 0.5)) * step(abs(k - 0.5), 0.42);
                    c.rgb = lerp(c.rgb, half3(0.80, 0.95, 1), 0.35h + 0.35h * swirl * wisp);
                    c.a *= outer * (0.07 + 0.30 * swirl * wisp * smoothstep(0.25, 0.9, r) + 0.75 * rim + 0.42 * runes);
                }
                else if (_Shape < 4.5)
                {
                    // Target: four turning brackets, or a cross on a red plate when the charge is not allowed.
                    half arc = smoothstep(0.80, 0.83, r) * (1 - smoothstep(0.95, 0.98, r)), gap = smoothstep(0.10, 0.12, abs(frac(turn * 4 + _Time.y * 0.35) - 0.5));
                    half thin = smoothstep(0.70, 0.72, r) * (1 - smoothstep(0.74, 0.76, r));
                    float2 x = float2(q.x + q.y, q.x - q.y) * 1.4142; half cross_ = (1 - smoothstep(0.09, 0.115, min(abs(x.x), abs(x.y)))) * (1 - smoothstep(0.93, 0.95, r));
                    half good = max(max(arc * gap, thin * 0.6), 0.16 * (1 - smoothstep(0.9, 0.95, r)));
                    half bad = max(max(arc, cross_), 0.3 * (1 - smoothstep(0.93, 0.95, r)));
                    c.a *= lerp(good, bad, _Bad);
                }
                else
                {
                    // Blade trail: white-hot core in a coloured sheath, thinning towards the tail.
                    float side = abs(i.uv.y - 0.5) * 2; half core = 1 - smoothstep(0.2, 0.5, side), sheath = 1 - smoothstep(0.45, 1, side);
                    c.rgb = lerp(c.rgb, 1, core); c.a *= max(core, sheath * 0.7) * i.c.a;
                }
                return c;
            }
        ENDHLSL
        Pass
        {
            // Soldiers mark the stencil, towers do not, so targets show through a crowd but never through a wall.
            Blend SrcAlpha OneMinusSrcAlpha ZWrite Off ZTest [_Depth] Cull Off
            Stencil { Ref 1 ReadMask 1 Comp [_Where] }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            ENDHLSL
        }
    }
}
