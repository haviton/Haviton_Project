#ifndef HV_COMMON
#define HV_COMMON
// Спільне для матеріалів Haviton. Координати світу — як у файлі рівня: p = (x, -z).

// Будь-який дотик до нормалі потребує дотичної: рахуємо її з нормалі, бо у файлі форм її немає.
float4 HvTangent(float3 n)
{
    float3 a = abs(n.y) < 0.95 ? float3(0, 1, 0) : float3(1, 0, 0);
    return float4(normalize(cross(a, n)), 1);
}

#ifdef HV_LIGHT
// М'яке світло крізь листя й траву
float3 HvWrap(float3 albedo, float3 n, float3 l, float3 view, float atten, float through)
{
    float d = dot(n, l);
    float lit = saturate(d * 0.75 + 0.25);
    float back = pow(saturate(dot(view, -l)), 4) * 0.6 + saturate(-d) * 0.35;
    return albedo * _LightColor0.rgb * (lit + back * through) * atten;
}
#endif
#endif
