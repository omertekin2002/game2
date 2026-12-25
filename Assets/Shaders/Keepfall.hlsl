#ifndef KEEPFALL_LIGHTING
#define KEEPFALL_LIGHTING
// Shared look: warm sun, cool coloured shade, gentle highlights. Art.UseTheme sets the globals per world.
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

half4 _KfSun, _KfSky, _KfBounce, _KfHaze;   // linear rgb; _KfHaze.a is its strength
half _KfGloom;                               // 0 to 1: colour drains away after a defeat

// Vertex paint is authored in sRGB.
half3 Paint(half3 c) { return c * (c * (c * 0.305306011h + 0.682171111h) + 0.012522878h); }

// Flags, leaves and plumes bend with the wind; w is the baked weight.
float3 Wind(float3 p, half w)
{
    float t = _Time.y * 2.6 + p.x * 1.3 + p.z * 0.9;
    float gust = 0.7 + 0.3 * sin(_Time.y * 0.7 + p.x * 0.25);
    return p + float3(sin(t) * 0.055 + sin(t * 2.3 + p.y * 3) * 0.02, sin(t * 1.7) * 0.012, cos(t * 0.8) * 0.045) * (w * gust);
}

half SunShadow(float3 w)
{
    half s = MainLightRealtimeShadow(TransformWorldToShadowCoord(w));
    return lerp(s, 1, GetMainLightShadowFade(w));
}

half3 Shade(half3 base, half3 n, float3 w, half gloss)
{
    half3 l = _MainLightPosition.xyz, v = normalize(GetWorldSpaceViewDir(w));
    half wrap = saturate((dot(n, l) + 0.3h) / 1.3h);
    half sun = wrap * wrap * (3 - 2 * wrap) * SunShadow(w);
    half3 light = lerp(_KfBounce.rgb, _KfSky.rgb, n.y * 0.5h + 0.5h) + _KfSun.rgb * sun;
    // Shaded sides keep their hue instead of turning grey: gold falls to amber, not to mustard.
    half top = max(max(base.r, base.g), max(base.b, 0.001h));
    half3 c = base * light * lerp(lerp(1, base / top, 0.20h), 1, sun);
    half spec = pow(saturate(dot(n, normalize(l + v))), 42) * sun * gloss;
    half rim = pow(1 - saturate(dot(n, v)), 3.5h) * (0.35h + 0.65h * saturate(n.y + 0.4h));
    return c + _KfSun.rgb * spec + (_KfSky.rgb * 0.5h + base * 0.5h) * rim * 0.24h;
}

// Rolls bright values off softly. Scaling all channels together keeps faction colours vivid in full sun.
half3 Finish(half3 c, float3 w)
{
    c = lerp(c, _KfHaze.rgb, _KfHaze.a * smoothstep(9, 24, w.z));
    c = lerp(c, dot(c, half3(0.3h, 0.55h, 0.15h)) * half3(0.50h, 0.56h, 0.78h), _KfGloom);
    half peak = max(max(c.r, c.g), max(c.b, 0.001h)), over = max(peak - 0.8h, 0);
    return c * ((min(peak, 0.8h) + over / (1 + over * 2.4h)) / peak);
}
#endif
