Shader "Haviton/Ground"
{
    Properties
    {
        _Noise ("Шум", 2D) = "gray" {}
        _ColA ("Трава", Color) = (0.30,0.47,0.13,1)
        _ColB ("Трава 2", Color) = (0.47,0.60,0.20,1)
        _Dirt ("Стежка", Color) = (0.66,0.52,0.36,1)
        _Play ("Де грають", Vector) = (-14,-48,14,15)
        _Fields ("Поля вдалині", Range(0,1)) = 1
        _Detail ("Зблизька", 2D) = "gray" {}
        _DetailOn ("Зблизька діє", Range(0,1)) = 0
        _Wood ("Лісова підлога", Color) = (0.27,0.23,0.11,1)
        _Stony ("Каміння", Range(0,1)) = 1
        _Paved ("Вулиця", Range(0,1)) = 0
        _Shore ("Берег", Range(0,1)) = 0
        _Winter ("Зима", Range(0,1)) = 0
        _Rocky ("Скелі", Range(0,1)) = 0
        _Moss ("Мох", Range(0,1)) = 0
        _Peaks ("Сніг на вершинах", Range(0,1)) = 0
        _Wet ("Після дощу", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows vertex:vert
        #pragma target 3.5
        #include "HvCommon.cginc"

        sampler2D _Noise, _Detail;
        float4 _ColA, _ColB, _Dirt, _Play, _Wood;
        float _Fields, _PathN, _YardN, _ZoneN, _DetailOn, _Stony, _Paved, _Shore, _Winter, _Rocky, _Moss, _Peaks, _Wet;
        float4 _Zones[8];
        float4 _ZoneA[8];
        float4 _ZoneB[8];
        float4 _Paths[16];
        float _Widths[16];
        float4 _Yards[8];

        struct Input
        {
            float3 worldPos;
            float3 worldNormal;
            INTERNAL_DATA
        };

        void vert (inout appdata_full v)
        {
            v.tangent = HvTangent(v.normal);
        }

        void surf (Input IN, inout SurfaceOutputStandard o)
        {
            float2 p = float2(IN.worldPos.x, -IN.worldPos.z);
            float away = length(p - clamp(p, _Play.xy, _Play.zw));
            float3 n0 = tex2D(_Noise, p / 61.0).rgb;
            float3 n1 = tex2D(_Noise, p / 9.7).rgb;
            float3 n2 = tex2D(_Noise, p.yx / 2.3).rgb;
            float mixv = saturate((n0.r - 0.5) * 1.9 + (n1.r - 0.5) * 0.9 + 0.5);
            float3 col = lerp(_ColA.rgb, _ColB.rgb, mixv);
            float shade = 0.78 + 0.50 * (n2.g - 0.25) + 0.22 * (n1.g - 0.5);
            col *= lerp(shade, 1.0, smoothstep(30.0, 130.0, away));

            if (_DetailOn > 0.5)
            {
                float3 dt = tex2D(_Detail, p / 3.0).rgb;
                col *= lerp(1.0, 0.45 + 1.7 * dot(dt, float3(0.33, 0.33, 0.33)), 0.6 * (1.0 - smoothstep(10.0, 40.0, away)));
            }
            // місцини: галявина, узлісся, берег
            for (int z = 0; z < 8; z++)
            {
                if (z < (int)_ZoneN)
                {
                    float zk = 1.0 - smoothstep(-3.0, 5.0, length(p - _Zones[z].xy) - _Zones[z].z + (n1.r - 0.5) * 8.0);
                    if (_ZoneA[z].a > 0.5) col = lerp(col, lerp(_ZoneA[z].rgb, _ZoneB[z].rgb, mixv) * shade, zk);
                    if (_Zones[z].w > 0.5) col = lerp(col, lerp(_Wood.rgb, _ColA.rgb * 0.62, saturate(n1.r * 1.5 - 0.1)) * (0.7 + 0.6 * n2.g), zk * 0.85);
                }
            }
            // далекі поля: клапті жита, соняшнику й озимини
            float2 q = float2(0.83 * p.x - 0.56 * p.y, 0.56 * p.x + 0.83 * p.y) / float2(46.0, 74.0) + (n0.rg - 0.5) * 0.10;
            float h = frac(sin(dot(floor(q), float2(12.98, 78.23))) * 43758.5);
            float fk = _Fields * smoothstep(46.0, 56.0, away + (n0.r - 0.5) * 24.0) * step(frac(h * 7.31), 0.68);
            float3 fcol = h < 0.36 ? float3(0.80, 0.60, 0.16) : (h < 0.55 ? float3(0.86, 0.66, 0.07) : (h < 0.8 ? float3(0.44, 0.56, 0.17) : float3(0.40, 0.29, 0.15)));
            float2 fe = abs(frac(q) - 0.5);
            float edge = 1.0 - smoothstep(0.465, 0.485, max(fe.x, fe.y));
            col = lerp(col, fcol * (0.90 + 0.25 * n1.g), fk * edge * 0.9);

            // стежки й витоптаний двір
            float d = 1e6;
            for (int i = 0; i < 16; i++)
            {
                if (i < (int)_PathN)
                {
                    float2 a = _Paths[i].xy;
                    float2 ab = _Paths[i].zw - a;
                    float len = max(length(ab), 0.01);
                    float t = saturate(dot(p - a, ab) / max(dot(ab, ab), 0.0001));
                    float along = dot(p - a, ab) / len;
                    float2 side = float2(-ab.y, ab.x) / len * sin(along * 0.23) * 0.35;
                    d = min(d, length(p - a - ab * t - side) - _Widths[i]);
                }
            }
            for (int j = 0; j < 8; j++)
            {
                if (j < (int)_YardN)
                {
                    float2 yq = abs(p - _Yards[j].xy) - _Yards[j].zw;
                    d = min(d, length(max(yq, 0.0)) + min(max(yq.x, yq.y), 0.0) - 0.9);
                }
            }
            float wob = (1.0 - _Paved) * ((n1.g - 0.5) * 0.75 + (n1.r - 0.5) * 0.6 + (n2.g - 0.5) * 0.35);
            float pk = 1.0 - smoothstep(-0.22, 0.20, d + wob);
            float rim = (1.0 - smoothstep(0.0, 1.3, d + wob)) * (1.0 - pk);
            float3 dc = _Dirt.rgb * (0.74 + 0.42 * n2.g + 0.25 * (n1.r - 0.5));
            float stone = smoothstep(0.80, 0.90, tex2D(_Noise, p / 4.3).b) * step(0.5, n1.r);
            dc = lerp(dc, float3(0.56, 0.50, 0.42) * (0.75 + 0.5 * n2.g), stone * 0.6 * _Stony);
            dc *= 1.0 - 0.20 * smoothstep(-0.9, -0.2, d);
            dc = lerp(dc, _ColA.rgb * 0.9, 0.35 * smoothstep(0.62, 0.72, n1.g));
            col = lerp(col, col * float3(0.95, 0.86, 0.72), rim * 0.7);
            col = lerp(col, lerp(dc, float3(0.78, 0.82, 0.90) * (0.85 + 0.2 * n2.g), _Winter * 0.6), pk);
            if (_Paved > 0.5)                        // вулиця: асфальт, бордюр і тротуар із плит
            {
                float walk = 1.0 - smoothstep(2.35, 2.45, d);
                float2 tl = abs(frac(p / 0.9) - 0.5);
                float seam = smoothstep(0.47, 0.49, max(tl.x, tl.y));
                float3 slab = float3(0.60, 0.59, 0.57) * (0.86 + 0.3 * n2.g) * (1.0 - 0.28 * seam) * (0.94 + 0.12 * frac(sin(dot(floor(p / 0.9), float2(12.9, 78.2))) * 4375.5));
                col = lerp(col, slab, walk);
                col = lerp(col, float3(0.74, 0.73, 0.70), 1.0 - smoothstep(0.10, 0.16, abs(d - 0.05)));
                col = lerp(col, _Dirt.rgb * (0.86 + 0.3 * n2.g), 1.0 - smoothstep(-0.10, -0.04, d));
            }
            float py = IN.worldPos.y;
            if (_Shore > 0.5) col = lerp(col, float3(0.72, 0.60, 0.40) * (0.8 + 0.3 * n2.g), 1.0 - smoothstep(-0.5, 0.05, py));

            float3 wn = WorldNormalVector(IN, float3(0, 0, 1));
            float steep = 1.0 - wn.y;
            float gloss = 0.06;
            if (_Rocky > 0.01)                       // схили, порізані водою: скеля й мох на ній
            {
                float face = smoothstep(0.10, 0.30, steep + (n1.r - 0.5) * 0.16) * step(1.0, away);
                float3 rock = lerp(float3(0.34, 0.32, 0.31), float3(0.55, 0.51, 0.45), n1.g) * (0.62 + 0.75 * tex2D(_Noise, float2(p.x + p.y, py * 3.0) / 11.0).g);
                col = lerp(col, rock, face * min(_Rocky * 1.5, 1.0));
                float mk = smoothstep(0.62 - _Moss * 0.35, 0.72 - _Moss * 0.35, n0.g * 0.45 + n1.b * 0.55) * face * min(_Moss * 1.6, 1.0);
                col = lerp(col, lerp(_ColA.rgb * 0.8, float3(0.30, 0.38, 0.10), 0.5) * (0.7 + 0.6 * n2.g), mk);
            }
            if (_Peaks > 0.01)
            {
                float snowline = lerp(26.0, 5.0, _Peaks) + (n1.r - 0.5) * 7.0 + (n0.g - 0.5) * 6.0;
                float sk = smoothstep(snowline, snowline + 4.0, py) * (1.0 - smoothstep(0.30, 0.55, steep));
                col = lerp(col, float3(0.90, 0.93, 0.98) * (0.86 + 0.2 * n2.g), sk);
            }
            if (_Wet > 0.01)                         // після дощу: темніша земля, калюжі в заглибинах дороги
            {
                float pud = smoothstep(0.62 - _Wet * 0.14, 0.70 - _Wet * 0.14, tex2D(_Noise, p / 17.0).g * 0.6 + n1.r * 0.3 + n2.g * 0.1) * (0.15 + 0.85 * pk) * (1.0 - smoothstep(0.02, 0.10, steep));
                col *= 1.0 - 0.28 * _Wet - 0.25 * pud;
                gloss = lerp(lerp(0.06, 0.38, _Wet), 0.92, pud);
            }
            col = lerp(col, float3(0.46, 0.42, 0.35) * (0.7 + 0.6 * n1.g), smoothstep(0.32, 0.5, steep) * (1.0 - _Winter) * step(0.5, _Stony));

            o.Albedo = col;
            o.Smoothness = gloss;
            o.Metallic = 0;
            float2 g = (n2.rg - 0.5) * lerp(0.18, 0.55, pk) * (1.0 - smoothstep(5.0, 45.0, away)) * (1.0 - saturate(gloss));
            o.Normal = normalize(float3(g, 1.0));
        }
        ENDCG
    }
    FallBack "Diffuse"
}
