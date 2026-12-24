Shader "Keepfall/Path"
{
    // Ground markings: scrolling chevrons for charges, soft discs for highlights.
    Properties { _Color ("Color", Color) = (1,1,1,1) _Scroll ("Scroll", Float) = 0 _Shape ("0 path, 1 ring, 2 disc", Float) = 0 }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent-10" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Blend SrcAlpha OneMinusSrcAlpha ZWrite Off Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            CBUFFER_START(UnityPerMaterial)
                half4 _Color; float _Scroll; float _Shape;
            CBUFFER_END
            struct A { float4 p : POSITION; float2 uv : TEXCOORD0; };
            struct V { float4 p : SV_POSITION; float2 uv : TEXCOORD0; };
            V vert(A i) { V o; o.p = TransformObjectToHClip(i.p.xyz); o.uv = i.uv; return o; }
            half4 frag(V i) : SV_Target
            {
                half4 c = _Color;
                if (_Shape < 0.5)
                {
                    float side = abs(i.uv.y - 0.5) * 2;
                    float chev = frac(i.uv.x + side * 0.45 - _Time.y * _Scroll);
                    float band = smoothstep(0.0, 0.06, chev) * (1 - smoothstep(0.42, 0.48, chev));
                    float edge = 1 - smoothstep(0.88, 1.0, side);
                    c.a *= edge * (0.45 + 0.55 * band);
                    c.rgb = lerp(c.rgb, half3(1,1,1), band * 0.28);
                }
                else
                {
                    float r = length(i.uv - 0.5) * 2;
                    float outer = 1 - smoothstep(0.94, 1.0, r);
                    c.a *= _Shape < 1.5 ? outer * (0.18 + 0.82 * smoothstep(0.76, 0.82, r)) : outer;
                }
                return c;
            }
            ENDHLSL
        }
    }
}
