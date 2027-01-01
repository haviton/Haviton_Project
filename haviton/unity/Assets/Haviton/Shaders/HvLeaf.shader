Shader "Haviton/Leaf"
{
    Properties
    {
        _MainTex ("Листок", 2D) = "white" {}
        _ColA ("Колір", Color) = (0.30,0.46,0.13,1)
        _Sway ("Гойдання", Float) = 0.02
        _Gale ("Вітер", Float) = 1
        _Cutoff ("Поріг прозорості", Range(0,1)) = 0.42
        _Tint ("Відтінок", Vector) = (0,0,0,0)
        _Snow ("Сніг", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType"="TransparentCutout" "Queue"="AlphaTest" }
        Cull Off
        CGPROGRAM
        #pragma surface surf HvLeaf alphatest:_Cutoff addshadow fullforwardshadows vertex:vert
        #pragma target 3.5
        #include "UnityCG.cginc"
        #include "Lighting.cginc"
        #define HV_LIGHT
        #include "HvCommon.cginc"

        sampler2D _MainTex;
        float4 _ColA;
        float _Sway, _Gale, _Snow;

        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
        UNITY_INSTANCING_BUFFER_END(Props)

        struct Input
        {
            float2 huv;
            float3 tone;
            float up;
        };

        half4 LightingHvLeaf (SurfaceOutput s, half3 lightDir, half3 viewDir, half atten)
        {
            return half4(HvWrap(s.Albedo, s.Normal, lightDir, viewDir, atten, 0.9), s.Alpha);
        }

        void vert (inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            float3 at = float3(unity_ObjectToWorld._m03, unity_ObjectToWorld._m13, unity_ObjectToWorld._m23);
            float w = sin(_Time.y * 1.25 + at.x + v.vertex.y * 0.8) + 0.5 * sin(_Time.y * 2.9 + v.vertex.x * 2.0 + at.z);
            v.vertex.xz += float2(w, w * 0.6) * _Sway * _Gale * v.color.a;
            float4 t = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint);
            o.tone = v.color.rgb * lerp(float3(1,1,1), t.rgb, step(0.01, t.a));
            o.up = mul((float3x3)unity_ObjectToWorld, v.normal).y / max(length(mul((float3x3)unity_ObjectToWorld, v.normal)), 0.0001);
            o.huv = float2(v.texcoord.x, 1.0 - v.texcoord.y);
        }

        void surf (Input IN, inout SurfaceOutput o)
        {
            float4 t = tex2D(_MainTex, IN.huv);
            o.Albedo = _ColA.rgb * IN.tone * (0.55 + 0.75 * t.r);
            o.Albedo = lerp(o.Albedo, float3(0.93, 0.95, 0.99) * (0.75 + 0.3 * t.r), _Snow * smoothstep(-0.1, 0.5, IN.up));
            o.Alpha = t.a;
        }
        ENDCG
    }
    FallBack "Transparent/Cutout/VertexLit"
}
