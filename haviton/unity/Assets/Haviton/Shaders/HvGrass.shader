Shader "Haviton/Grass"
{
    Properties
    {
        _Noise ("Шум", 2D) = "gray" {}
        _ColA ("Колір", Color) = (0.30,0.47,0.13,1)
        _ColB ("Колір 2", Color) = (0.47,0.60,0.20,1)
        _Gale ("Вітер", Float) = 1
        _Tint ("Відтінок", Vector) = (1,1,1,1)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull Off
        CGPROGRAM
        #pragma surface surf HvGrass addshadow fullforwardshadows vertex:vert
        #pragma target 3.5
        #include "UnityCG.cginc"
        #include "Lighting.cginc"
        #define HV_LIGHT
        #include "HvCommon.cginc"

        sampler2D _Noise;
        float4 _ColA, _ColB;
        float _Gale;

        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
        UNITY_INSTANCING_BUFFER_END(Props)

        struct Input
        {
            float3 tone;
        };

        half4 LightingHvGrass (SurfaceOutput s, half3 lightDir, half3 viewDir, half atten)
        {
            return half4(HvWrap(s.Albedo, s.Normal, lightDir, viewDir, atten, 0.6), 1);
        }

        void vert (inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            float2 at = float2(unity_ObjectToWorld._m03, -unity_ObjectToWorld._m23);
            float up = v.texcoord.y;
            float n0 = tex2Dlod(_Noise, float4(at / 61.0, 0, 0)).r;
            float n1 = tex2Dlod(_Noise, float4(at / 9.7, 0, 0)).r;
            float m = saturate((n0 - 0.5) * 1.9 + (n1 - 0.5) * 0.9 + 0.5);
            float4 t = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint);
            o.tone = lerp(_ColA.rgb, _ColB.rgb, m) * lerp(0.72, 1.42, up) * v.color.rgb * t.rgb;
            o.tone.r += up * 0.03;
            float w = sin(_Time.y * 1.7 + at.x * 0.35 + at.y * 0.27) * 0.6 + sin(_Time.y * 3.1 + at.x * 1.3) * 0.25;
            float3 wind = float3(w, 0.0, w * 0.55) * up * up * 0.10 * _Gale;
            v.vertex.xyz += mul((float3x3)unity_WorldToObject, wind);
            v.normal = normalize(mul(float3(0, 1, 0), (float3x3)unity_ObjectToWorld));
        }

        void surf (Input IN, inout SurfaceOutput o)
        {
            o.Albedo = IN.tone;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
