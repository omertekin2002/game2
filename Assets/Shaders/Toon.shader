Shader "Keepfall/Toon"
{
    // Vertex colour carries the sRGB paint; its alpha says how much of the faction colour to apply.
    // UV.x is how far a vertex sways in the wind, UV.y how much it glows.
    Properties
    {
        _Team ("Team", Color) = (1,1,1,1) _Flash ("Flash", Range(0,1)) = 0
        _Calm ("Windows go dark", Range(0,1)) = 0 _Blade ("Glow of weapons", Color) = (0,0,0,0)
        _Trim ("Replaces gold trim (alpha is how much)", Color) = (1,1,1,0) _Aura ("Rim glow", Color) = (0,0,0,0) _Ground ("Scenery", Range(0,1)) = 0
        [IntRange] _Mark ("1 for soldiers, which target markers show through", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        HLSLINCLUDE
        #include "Keepfall.hlsl"
        CBUFFER_START(UnityPerMaterial)
            half4 _Team, _Trim, _Aura, _Blade;
            half _Flash, _Ground, _Calm, _Mark;
        CBUFFER_END
        ENDHLSL
        Pass
        {
            Name "Forward" Tags { "LightMode"="UniversalForward" }
            Stencil { Ref [_Mark] WriteMask 1 Comp Always Pass Replace }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            struct A { float4 p : POSITION; float3 n : NORMAL; half4 c : COLOR; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct V { float4 p : SV_POSITION; float3 w : TEXCOORD0; half4 n : TEXCOORD1; half4 c : COLOR; half blade : TEXCOORD2; };
            half4 _KfBoard;   // what the playfield is multiplied by, so that pieces stand out from it
            V vert(A i)
            {
                V o; UNITY_SETUP_INSTANCE_ID(i);
                o.w = Wind(TransformObjectToWorld(i.p.xyz), i.uv.x);
                o.p = TransformWorldToHClip(o.w);
                o.n = half4(TransformObjectToWorldNormal(i.n), i.uv.y * (1 - _Calm));
                // Unpainted bright yellow is gold trim. It would blur with the gold faction, and make grey towers look owned.
                half gold = step(0.72h, i.c.r) * step(i.c.b, i.c.r * 0.52h) * step(i.c.g, i.c.r * 0.92h) * step(i.c.r * 0.55h, i.c.g) * step(i.c.a, 0.2h) * step(i.uv.y, 0.1);
                // On unclaimed towers gold turns to grey metal in the shade and on banners too.
                half dull = _Calm * step(i.uv.y, 0.1) * step(0.38h, i.c.r) * step(i.c.b, i.c.r * 0.60h) * step(i.c.g, i.c.r * 0.93h) * step(i.c.r * 0.72h, i.c.g);
                gold = max(gold, dull);
                // Bright bare metal held away from the body is a weapon.
                half high = max(i.c.r, max(i.c.g, i.c.b)), low = min(i.c.r, min(i.c.g, i.c.b));
                o.blade = step(0.62h, high) * step(high - low, 0.16h) * step(i.c.a, 0.2h) * smoothstep(0.16, 0.26, length(i.p.xz));
                half3 c = Paint(i.c.rgb);
                // Nobody is home: a lit pane turns to dark slate.
                c = lerp(c, half3(0.035, 0.042, 0.065), step(0.1, i.uv.y) * _Calm * (1 - dull));
                o.c = half4(lerp(c, _Trim.rgb * (0.45h + 0.55h * c.r), gold * _Trim.a), i.c.a * (1 - dull));
                return o;
            }
            half4 frag(V i) : SV_Target
            {
                half3 base = i.c.rgb * lerp(1, _Team.rgb, i.c.a);
                if (_Ground > 0)
                {
                    float2 e = abs(i.w.xz) - float2(4.5, 6.9); half board = (1 - smoothstep(-0.05, 0.05, max(e.x, e.y))) * step(-0.05, i.w.y);
                    base *= lerp(1, _KfBoard.rgb * lerp(1, 0.86h, smoothstep(0.35, 1.25, length(i.w.xz / float2(4.5, 6.9)))), board);
                    // Clouds pass slowly overhead.
                    float2 p = i.w.xz * 0.21 + float2(_Time.y * 0.045, _Time.y * -0.02);
                    half cloud = sin(p.x * 1.7 + sin(p.y * 1.9)) * sin(p.y * 1.3 + 1.7 * sin(p.x * 0.8 + 1)) + 0.35 * sin(p.x * 3.9 + p.y * 2.7);
                    base *= 1 - _KfBoard.a * smoothstep(0.12h, 0.62h, cloud);
                }
                half3 n = normalize(i.n.xyz), c = Shade(base, n, i.w, 0.16h);
                half rim = 1 - saturate(dot(n, normalize(GetWorldSpaceViewDir(i.w))));
                c += _Aura.rgb * (rim * rim * 1.1h + 0.10h);
                c = lerp(c, _Blade.rgb, i.blade * _Blade.a);
                half pulse = 1 + 0.1h * sin(_Time.y * 3 + i.w.x * 2 + i.w.z * 1.5);
                c = lerp(c, base * (1.45h * pulse) + 0.08h, saturate(i.n.w));
                return half4(lerp(Finish(c, i.w), half3(1, 1, 1), _Flash), 1);
            }
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster" Tags { "LightMode"="ShadowCaster" }
            ColorMask 0
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection;
            struct A { float4 p : POSITION; float3 n : NORMAL; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            float4 vert(A i) : SV_POSITION
            {
                UNITY_SETUP_INSTANCE_ID(i);
                float3 w = Wind(TransformObjectToWorld(i.p.xyz), i.uv.x);
                return ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(w, TransformObjectToWorldNormal(i.n), _LightDirection)));
            }
            half4 frag() : SV_Target { return 0; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly" Tags { "LightMode"="DepthOnly" }
            ColorMask R
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            struct A { float4 p : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            float4 vert(A i) : SV_POSITION { UNITY_SETUP_INSTANCE_ID(i); return TransformWorldToHClip(Wind(TransformObjectToWorld(i.p.xyz), i.uv.x)); }
            half4 frag(float4 p : SV_POSITION) : SV_Target { return p.z; }
            ENDHLSL
        }
    }
}
