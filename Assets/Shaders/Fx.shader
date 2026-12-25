Shader "Keepfall/Fx"
{
    // Every particle and ground decal: one atlas, one premultiplied blend that slides from alpha to additive per vertex.
    Properties { _Atlas ("Atlas", 2D) = "white" {} _Lift ("Depth lift towards the camera", Float) = 0 }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Blend One OneMinusSrcAlpha ZWrite Off Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            TEXTURE2D(_Atlas); SAMPLER(sampler_Atlas);
            CBUFFER_START(UnityPerMaterial)
                float _Lift;
            CBUFFER_END
            struct A { float4 p : POSITION; half4 c : COLOR; float3 uv : TEXCOORD0; };
            struct V { float4 p : SV_POSITION; half4 c : COLOR; float2 uv : TEXCOORD0; half glow : TEXCOORD1; };
            V vert(A i)
            {
                V o; o.p = TransformWorldToHClip(i.p.xyz);
                // Only the depth moves, so puffs are not sliced where they touch the ground.
                float4 q = TransformWorldToHClip(i.p.xyz + normalize(_WorldSpaceCameraPos - i.p.xyz) * _Lift);
                o.p.z = q.z / q.w * o.p.w;
                half3 c = i.c.rgb; c = c * (c * (c * 0.305306011h + 0.682171111h) + 0.012522878h);
                o.c = half4(c, i.c.a); o.uv = i.uv.xy; o.glow = i.uv.z; return o;
            }
            half4 frag(V i) : SV_Target
            {
                half4 t = SAMPLE_TEXTURE2D(_Atlas, sampler_Atlas, i.uv); half a = t.a * i.c.a;
                return half4(i.c.rgb * t.rgb * a, a * (1 - i.glow));
            }
            ENDHLSL
        }
    }
}
