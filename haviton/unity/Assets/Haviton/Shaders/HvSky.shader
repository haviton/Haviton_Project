Shader "Haviton/Sky"
{
    Properties
    {
        _Top ("Небо", Color) = (0.16,0.40,0.80,1)
        _Hor ("Обрій", Color) = (0.70,0.83,0.93,1)
        _Low ("Під обрієм", Color) = (0.45,0.52,0.42,1)
        _Curve ("Перехід", Float) = 0.12
        _Clouds ("Хмари", 2D) = "black" {}
        _CloudPow ("Сила хмар", Color) = (0.85,0.85,0.85,1)
        _SunDir ("Сонце", Vector) = (0,1,0,0)
        _SunCol ("Колір сонця", Color) = (1,0.93,0.8,1)
        _Drift ("Хід хмар", Float) = 0.0012
        _Pano ("Небо — світлина", Range(0,1)) = 0
        _Fog ("Імла вкриває небо", Range(0,1)) = 0
        _FogCol ("Колір імли", Color) = (0.7,0.8,0.9,1)
    }
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" }
        Cull Off
        ZWrite Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"

            sampler2D _Clouds;
            float4 _Top, _Hor, _Low, _CloudPow, _SunDir, _SunCol, _FogCol;
            float _Curve, _Drift, _Pano, _Fog;

            struct v2f
            {
                float4 pos : SV_POSITION;
                float3 dir : TEXCOORD0;
            };

            v2f vert (float4 vertex : POSITION)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(vertex);
                o.dir = vertex.xyz;
                return o;
            }

            float4 frag (v2f i) : SV_Target
            {
                float3 d = normalize(i.dir);
                float c = saturate(1.0 - acos(clamp(d.y, 0.0, 1.0)) / 1.5707963);
                float3 col = lerp(_Hor.rgb, _Top.rgb, saturate(1.0 - pow(1.0 - c, 0.6 / max(_Curve, 0.01))));
                float2 uv = float2(atan2(d.x, d.z) / 6.2831853 + _Time.y * _Drift, 1.0 - acos(clamp(d.y, -1.0, 1.0)) / 3.14159265);
                col += tex2Dlod(_Clouds, float4(uv, 0, 0)).rgb * _CloudPow.rgb * step(0.0, d.y);
                float s = saturate(dot(d, normalize(_SunDir.xyz)));
                col += _SunCol.rgb * (pow(s, 2500.0) * 6.0 + pow(s, 90.0) * 0.28 + pow(s, 9.0) * 0.10);
                col = lerp(col, _Low.rgb, smoothstep(0.0, -0.35, d.y));
                col = lerp(col, tex2Dlod(_Clouds, float4(uv.x, uv.y, 0, 0)).rgb, _Pano);
                col = lerp(col, _FogCol.rgb, _Fog);
                return float4(col, 1.0);
            }
            ENDCG
        }
    }
    FallBack Off
}
