using UnityEngine;

namespace Haviton
{
    /// Стежки й подвір'я на землі: передає їх матеріалу (масиви в самому матеріалі Unity не зберігає).
    [ExecuteAlways]
    [RequireComponent(typeof(MeshRenderer))]
    public class HvGround : MonoBehaviour
    {
        public Vector4[] paths = new Vector4[16];
        public float[] widths = new float[16];
        public Vector4[] yards = new Vector4[8];
        public Vector4[] zones = new Vector4[8], zoneA = new Vector4[8], zoneB = new Vector4[8];
        public int pathCount, yardCount, zoneCount;

        void OnEnable() { Apply(); }
        void OnValidate() { Apply(); }

        public void Apply()
        {
            var b = new MaterialPropertyBlock();
            b.SetVectorArray("_Paths", paths);
            b.SetFloatArray("_Widths", widths);
            b.SetVectorArray("_Yards", yards);
            b.SetVectorArray("_Zones", zones);
            b.SetVectorArray("_ZoneA", zoneA);
            b.SetVectorArray("_ZoneB", zoneB);
            b.SetFloat("_ZoneN", zoneCount);
            b.SetFloat("_PathN", pathCount);
            b.SetFloat("_YardN", yardCount);
            GetComponent<MeshRenderer>().SetPropertyBlock(b);
        }
    }
}
