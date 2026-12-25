Shader "Keepfall/Water"
{
    // Flat painted surfaces: drifting ripples and foam lines on water, a glowing broken crust where UV.y says lava.
    Properties { _Ripple ("Ripple scale", Float) = 1.15 _Speed ("Speed", Float) = 0.55 _Foam ("Foam", Range(0,1)) = 0.5 }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        HLSLINCLUDE
        #include "Keepfall.hlsl"
        CBUFFER_START(UnityPerMaterial)
            float _Ripple, _Speed;
            half _Foam;
        CBUFFER_END
        ENDHLSL
        Pass
        {
            Name "Forward" Tags { "LightMode"="UniversalForward" }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            struct A { float4 p : POSITION; half4 c : COLOR; float2 uv : TEXCOORD0; };
            struct V { float4 p : SV_POSITION; float3 w : TEXCOORD0; half4 c : COLOR; };
            V vert(A i)
            {
                V o; o.w = TransformObjectToWorld(i.p.xyz); o.p = TransformWorldToHClip(o.w);
                o.c = half4(Paint(i.c.rgb), i.uv.y); return o;
            }
            float2 Hash(float2 p) { p = frac(p * float2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return frac((p.xx + p.yx) * p.xy); }

            // Distance to the border between wandering cells: thin bright lines, like light on shallow water.
            half Cells(float2 p, float t)
            {
                float2 c = floor(p), f = p - c; float a = 8, b = 8;
                for (int y = -1; y <= 1; y++)
                    for (int x = -1; x <= 1; x++)
                    {
                        float2 g = float2(x, y), d = g + 0.5 + 0.38 * sin(t + 6.2831 * Hash(c + g)) - f;
                        float r = dot(d, d);
                        if (r < a) { b = a; a = r; } else if (r < b) b = r;
                    }
                return sqrt(b) - sqrt(a);
            }
            // Lava: rounded plates of crust that drift on the melt. Everything follows from the place in the world, so nothing
            // stretches with the mesh. x is the distance to the nearest gap, y a random shade for the plate.
            float2 Scatter(float2 p) { float3 q = frac(p.xyx * float3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return frac((q.xx + q.yz) * q.zy); }
            half2 Crust(float2 p, float t)
            {
                float2 c = floor(p), f = p - c, near = 0, cell = 0; float best = 8;
                for (int y = -1; y <= 1; y++)
                    for (int x = -1; x <= 1; x++)
                    {
                        float2 g = float2(x, y), d = g + 0.5 + 0.32 * sin(t + 6.2831 * Scatter(c + g)) - f; float r = dot(d, d);
                        if (r < best) { best = r; near = d; cell = c + g; }
                    }
                // The true distance to each border; a soft minimum rounds the corners of the plates.
                float sum = 0;
                for (int v = -1; v <= 1; v++)
                    for (int u = -1; u <= 1; u++)
                    {
                        float2 g = float2(u, v), d = g + 0.5 + 0.32 * sin(t + 6.2831 * Scatter(c + g)) - f, e = d - near;
                        if (dot(e, e) > 0.0001) sum += exp(-14 * dot(0.5 * (d + near), normalize(e)));
                    }
                return half2(-log(max(sum, 1e-5)) / 14, Scatter(cell + 7.7).x);
            }
            half3 Lava(float3 w, half3 paint)
            {
                float t = _Time.y; float2 p = w.xz * 0.62 + float2(0.03, -0.06) * t;
                p += 0.10 * float2(sin(p.y * 1.3 + t * 0.25), sin(p.x * 1.1 - t * 0.2));
                half2 plate = Crust(p, t * 0.18); half gap = 1 - smoothstep(0.02h, 0.20h, plate.x), core = 1 - smoothstep(0.0h, 0.07h, plate.x);
                half beat = 0.92h + 0.08h * sin(t * 1.3 + w.x * 0.6 + w.z * 0.5), swell = 0.5h + 0.5h * sin(w.x * 0.45 + w.z * 0.6 - t * 0.35);
                half3 crust = lerp(half3(0.50, 0.075, 0.02), half3(0.80, 0.17, 0.03), saturate(plate.y * 0.6h + swell * 0.5h)), melt = lerp(half3(1.0, 0.36, 0.05), half3(1.0, 0.70, 0.20), core);
                // The painted mesh only warms or cools whole areas a little.
                half heat = dot(paint, half3(0.4h, 0.5h, 0.1h));
                return lerp(crust, melt, gap) * (beat * lerp(0.88h, 1.12h, saturate(heat * 2)));
            }
            half4 frag(V i) : SV_Target
            {
                float t = _Time.y * _Speed; half lava = saturate(i.c.a * 1.5h);
                float2 p = i.w.xz * _Ripple; p += 0.18 * sin(p.yx * 2.1 + t * 1.7) + float2(0.12, -0.2) * t;
                if (lava > 0.99h) return half4(Finish(Lava(i.w, i.c.rgb), i.w), 1);
                half edge = Cells(p, t * 1.6);
                half swell = 0.5h + 0.5h * sin(i.w.x * 0.9 + i.w.z * 1.4 + t * 2.2 + 1.5 * sin(i.w.z * 0.5 - t));

                // Thin the foam in patches so the surface never turns into a net.
                half foam = (1 - smoothstep(0.02h, 0.13h, edge)) * smoothstep(0.35h, 0.95h, swell) * _Foam;
                half3 base = i.c.rgb * lerp(0.9h, 1.1h, swell);
                half2 tilt = half2(cos(p.x * 3.1 + t * 3), cos(p.y * 2.7 - t * 2.6)) * 0.09h;
                half3 water = Shade(base, normalize(half3(tilt.x, 1, tilt.y)), i.w, 0.5h);
                water += foam * (0.35h * _KfSun.rgb + 0.4h * _KfSky.rgb);

                half3 hot = lava > 0 ? Lava(i.w, i.c.rgb) : 0;
                return half4(Finish(lerp(water, hot, lava), i.w), 1);
            }
            ENDHLSL
        }
    }
}
