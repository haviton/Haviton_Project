Shader "Haviton/Figure"
{
    Properties
    {
        _Glow ("Світіння", Range(0,3)) = 0
        _Rim ("Світла облямівка", Range(0,1)) = 0.35
        _Snow ("Сніг", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows addshadow
        #pragma target 3.5

        float _Glow, _Rim, _Snow;

        struct Input
        {
            float4 color : COLOR;
            float3 viewDir;
            float3 worldNormal;
        };

        void surf (Input IN, inout SurfaceOutputStandard o)
        {
            float3 c = pow(max(IN.color.rgb, 0.0), 2.2);
            c = lerp(c, float3(0.93, 0.95, 0.99), _Snow * smoothstep(0.45, 0.62, IN.worldNormal.y));
            float edge = pow(1.0 - saturate(dot(normalize(IN.viewDir), normalize(IN.worldNormal))), 3.0);
            o.Albedo = c;
            o.Smoothness = 0.30;
            o.Metallic = 0;
            o.Emission = c * (_Glow + edge * _Rim * (0.4 + 0.6 * saturate(IN.worldNormal.y)));
        }
        ENDCG
    }
    FallBack "Diffuse"
}
