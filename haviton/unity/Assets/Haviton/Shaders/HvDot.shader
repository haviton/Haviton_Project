Shader "Haviton/Dot"
{
    Properties { _Stretch ("Видовження", Float) = 1 }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" "IgnoreProjector"="True" }
        Blend SrcAlpha OneMinusSrcAlpha
        Cull Off
        ZWrite Off
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"

            struct v2f
            {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                float4 color : COLOR;
            };

            v2f vert (float4 vertex : POSITION, float2 uv : TEXCOORD0, float4 color : COLOR)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(vertex);
                o.uv = uv;
                o.color = color;
                return o;
            }

            float4 frag (v2f i) : SV_Target
            {
                float d = length(i.uv - 0.5) * 2.0;
                return float4(i.color.rgb, i.color.a * (1.0 - smoothstep(0.55, 1.0, d)));
            }
            ENDCG
        }
    }
    FallBack Off
}
