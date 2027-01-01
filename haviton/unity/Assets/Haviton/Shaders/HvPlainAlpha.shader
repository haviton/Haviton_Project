Shader "Haviton/PlainAlpha"
{
    Properties
    {
        _Color ("Колір", Color) = (1,1,1,1)
        _MainTex ("Текстура", 2D) = "white" {}
        _UvScale ("Масштаб", Vector) = (1,1,1,0)
        _VCol ("Колір вершин", Range(0,1)) = 0
        _Smooth ("Гладкість", Range(0,1)) = 0.2
        _Metal ("Метал", Range(0,1)) = 0
        _Glow ("Світіння", Color) = (0,0,0,1)
        _Tri ("Текстура з трьох боків", Range(0,1)) = 0
        _TriWorld ("…за світом", Range(0,1)) = 0
        _Unlit ("Без світла", Range(0,1)) = 0
        _Tint ("Відтінок", Vector) = (1,1,1,1)
        _TintUse ("Відтінок діє", Range(0,1)) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Бік", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" }
        Cull [_Cull]
        CGPROGRAM
        #pragma surface surf Standard alpha:fade vertex:vert
        #pragma target 3.5
        #include "HvPlain.cginc"

        void surf (Input IN, inout SurfaceOutputStandard o)
        {
            float4 c = HvColor(IN);
            o.Albedo = c.rgb * (1.0 - _Unlit);
            o.Emission = _Glow.rgb + c.rgb * _Unlit;
            o.Smoothness = _Smooth;
            o.Metallic = _Metal;
            o.Alpha = c.a;
        }
        ENDCG
    }
    FallBack "Transparent/Diffuse"
}
