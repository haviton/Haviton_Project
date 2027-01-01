Shader "Haviton/Water"
{
    Properties
    {
        _ColA ("Колір", Color) = (0.15,0.45,0.75,0.72)
        _Noise ("Шум", 2D) = "gray" {}
        _Half ("Половина розміру", Vector) = (0,0,0,0)
        _Wave ("Висота хвилі", Float) = 0
        _Span ("Довжина хвилі", Float) = 9
        _Calm ("Де тихо", Vector) = (0,0,0,0)
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" }
        Cull Off
        CGPROGRAM
        #pragma surface surf Standard alpha:fade vertex:vert
        #pragma target 3.5
        #include "HvCommon.cginc"

        sampler2D _Noise;
        float4 _ColA, _Half, _Calm;
        float _Wave, _Span;

        struct Input
        {
            float3 lp;
            float crest;
            float3 worldPos;
            float3 viewDir;
        };

        // Хвиля Герстнера: частинки води ходять по колу, тож гребінь гострий, а западина полога
        float3 Gerstner (float2 p, float2 d, float len, float amp, float t, inout float3 n, inout float top)
        {
            float k = 6.28318 / len;
            float f = k * dot(d, p) - sqrt(9.8 * k) * t;
            float q = 0.62;
            n.xz -= d * k * amp * cos(f);
            n.y -= q * k * amp * sin(f);
            top += sin(f) * amp;
            return float3(d.x * q * amp * cos(f), amp * sin(f), d.y * q * amp * cos(f));
        }

        void vert (inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            o.lp = v.vertex.xyz;
            float3 n = float3(0, 1, 0);
            float top = 0;
            if (_Wave > 0.001)
            {
                float2 wp = mul(unity_ObjectToWorld, v.vertex).xz;
                float2 e = _Half.xy - abs(v.vertex.xz);
                float a = _Wave * (_Half.x > 0.01 ? smoothstep(0.0, _Span * 0.35, min(e.x, e.y)) : 1.0);
                float2 g = float2(wp.x, -wp.y);
                if (_Calm.z > _Calm.x) a *= lerp(0.32, 1.0, smoothstep(14.0, 70.0, length(g - clamp(g, _Calm.xy, _Calm.zw))));
                float3 off = Gerstner(wp, normalize(float2(1.0, 0.35)), _Span, a, _Time.y, n, top);
                off += Gerstner(wp, normalize(float2(0.6, -0.9)), _Span * 0.61, a * 0.5, _Time.y, n, top);
                off += Gerstner(wp, normalize(float2(-0.35, 1.0)), _Span * 0.37, a * 0.28, _Time.y, n, top);
                v.vertex.xyz += off;
                top /= max(_Wave, 0.001);
            }
            else v.vertex.y += sin(v.vertex.x * 1.4 + _Time.y * 1.6) * 0.03 + cos(v.vertex.z * 1.1 + _Time.y * 1.3) * 0.03;
            o.crest = top;
            v.normal = normalize(n);
            v.tangent = HvTangent(v.normal);
        }

        void surf (Input IN, inout SurfaceOutputStandard o)
        {
            float2 p = IN.worldPos.xz;
            float2 f1 = tex2D(_Noise, p / 5.0 + float2(0.018, 0.011) * _Time.y).rg - 0.5;
            float2 f2 = tex2D(_Noise, p / 2.6 - float2(0.021, -0.016) * _Time.y).rg - 0.5;
            float shore = 10.0;
            if (_Half.x > 0.01)
            {
                float2 e = _Half.xy - abs(IN.lp.xz);
                float wmin = min(_Half.x, _Half.y);
                shore = min(e.x, e.y) - min(0.3, wmin * 0.1) - tex2D(_Noise, p / 7.0).r * min(1.1, wmin * 0.45);
                clip(shore);
            }
            float closeup = lerp(0.10, 0.55, 1.0 - smoothstep(12.0, 90.0, length(IN.worldPos - _WorldSpaceCameraPos)));
            o.Normal = normalize(float3((f1.x + f2.y) * closeup, (f1.y + f2.x) * closeup, 1.0));
            float fr = pow(1.0 - saturate(dot(normalize(IN.viewDir), o.Normal)), 3.0);
            float foam = 1.0 - smoothstep(0.0, 0.42, shore + f2.x * 0.5);
            foam = max(foam, smoothstep(0.95, 1.5, IN.crest + (f1.x + f2.x) * 1.4) * smoothstep(0.12, 0.35, _Wave) * 0.8);
            float3 c = lerp(_ColA.rgb * 0.75, _ColA.rgb * 1.5 + 0.06, saturate(fr + max(IN.crest, 0.0) * 0.12));
            o.Albedo = lerp(c, float3(0.93, 0.96, 0.97), foam * 0.75);
            o.Smoothness = 0.93 - foam * 0.5;
            o.Metallic = 0;
            o.Alpha = saturate(0.72 + smoothstep(0.0, 1.6, shore) * 0.24);
        }
        ENDCG
    }
    FallBack "Transparent/Diffuse"
}
