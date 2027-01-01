Shader "Haviton/Stuff"
{
    Properties
    {
        _ColA ("Колір", Color) = (1,1,1,1)
        _ColB ("Колір 2", Color) = (0.5,0.5,0.5,1)
        _Noise ("Шум", 2D) = "gray" {}
        _Grain ("Волокно", Vector) = (1,1,0,0)
        _Amount ("Сила", Range(0,1)) = 0.5
        _Relief ("Рельєф", Range(0,1)) = 0.35
        _Snow ("Сніг", Range(0,1)) = 0
        _Tint ("Відтінок", Vector) = (1,1,1,1)
        _TintUse ("Відтінок діє", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull Off
        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows addshadow vertex:vert
        #pragma target 3.5
        #include "HvCommon.cginc"

        sampler2D _Noise;
        float4 _ColA, _ColB, _Grain;
        float _Amount, _Relief, _Snow, _TintUse;

        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
        UNITY_INSTANCING_BUFFER_END(Props)

        struct Input
        {
            float2 huv;
            float3 tone;
            float facing : VFACE;
            float3 worldNormal;
            INTERNAL_DATA
        };

        void vert (inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            v.tangent = HvTangent(v.normal);
            o.huv = v.texcoord.xy;
            o.tone = v.color.rgb * lerp(float3(1,1,1), UNITY_ACCESS_INSTANCED_PROP(Props, _Tint).rgb, _TintUse);
        }

        void surf (Input IN, inout SurfaceOutputStandard o)
        {
            float3 a = tex2D(_Noise, IN.huv * _Grain.xy).rgb;
            float3 b = tex2D(_Noise, IN.huv * _Grain.xy * 0.23 + 0.3).rgb;
            float k = saturate(0.5 + (a.g - 0.5) * 1.6 + (b.r - 0.5));
            o.Albedo = lerp(_ColA.rgb, _ColB.rgb, k * _Amount) * IN.tone;
            float upy = WorldNormalVector(IN, float3(0, 0, 1)).y * (IN.facing > 0 ? 1.0 : -1.0);
            o.Albedo = lerp(o.Albedo, float3(0.93, 0.95, 0.99), _Snow * smoothstep(0.35, 0.6, upy + (a.g - 0.5) * 0.3));
            o.Smoothness = 0.10;
            o.Metallic = 0;
            o.Occlusion = lerp(1.0, 0.72, k * _Amount);
            float2 r = (a.rg - 0.5) * _Relief;
            o.Normal = normalize(float3(r, IN.facing > 0 ? 1.0 : -1.0));
        }
        ENDCG
    }
    FallBack "Diffuse"
}
