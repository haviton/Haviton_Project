#ifndef HV_PLAIN
#define HV_PLAIN
// Звичайний матеріал: колір, текстура (по розгортці або з трьох боків), колір вершин, світіння.
sampler2D _MainTex;
float4 _Color, _UvScale, _Glow;
float _VCol, _Smooth, _Metal, _Tri, _TriWorld, _Unlit, _TintUse;

UNITY_INSTANCING_BUFFER_START(Props)
    UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
UNITY_INSTANCING_BUFFER_END(Props)

struct Input
{
    float2 huv;
    float3 tone;
    float3 tp;
    float3 tn;
};

void vert (inout appdata_full v, out Input o)
{
    UNITY_INITIALIZE_OUTPUT(Input, o);
    o.huv = float2(v.texcoord.x * _UvScale.x, 1.0 - v.texcoord.y * _UvScale.y);
    o.tone = lerp(float3(1,1,1), v.color.rgb * lerp(float3(1,1,1), UNITY_ACCESS_INSTANCED_PROP(Props, _Tint).rgb, _TintUse), _VCol);
    float3 wp = mul(unity_ObjectToWorld, v.vertex).xyz;
    float3 wn = normalize(mul((float3x3)unity_ObjectToWorld, v.normal));
    o.tp = lerp(v.vertex.xyz, wp, _TriWorld) * _UvScale.xyz;
    o.tn = lerp(v.normal, wn, _TriWorld);
}

float4 HvColor (Input IN)
{
    float4 c = tex2D(_MainTex, IN.huv);
    if (_Tri > 0.5)
    {
        float3 w = pow(abs(IN.tn), 4);
        w /= max(w.x + w.y + w.z, 0.0001);
        c = tex2D(_MainTex, IN.tp.zy) * w.x + tex2D(_MainTex, IN.tp.xz) * w.y + tex2D(_MainTex, IN.tp.xy) * w.z;
    }
    return float4(c.rgb * IN.tone, c.a) * _Color;
}

#endif
