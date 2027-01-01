using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace Haviton
{
    /// Гаї, трава й квіти: одна форма, намальована багато разів (відеокарта робить це швидко).
    [ExecuteAlways]
    public class HvInstances : MonoBehaviour
    {
        public Mesh mesh;
        public Material[] materials;
        public Matrix4x4[] places;
        public Vector4[] tints;
        public bool shadows;
        public bool plainTint;                // відтінок стосується всіх матеріалів, а не лише листя
        public float far;                     // далі цієї відстані не малюємо; 0 — завжди
        public Bounds bounds;

        const int Max = 1000;
        Matrix4x4[][] _parts;
        MaterialPropertyBlock[] _blocks;

        void OnEnable() { Prepare(); }
        void OnValidate() { _parts = null; }

        void Prepare()
        {
            if (places == null || places.Length == 0) { _parts = null; return; }
            int n = (places.Length + Max - 1) / Max;
            _parts = new Matrix4x4[n][];
            _blocks = new MaterialPropertyBlock[n];
            for (int i = 0; i < n; i++)
            {
                int len = Mathf.Min(Max, places.Length - i * Max);
                _parts[i] = new Matrix4x4[len];
                Array.Copy(places, i * Max, _parts[i], 0, len);
                var t = new Vector4[len];
                Array.Copy(tints, i * Max, t, 0, len);
                _blocks[i] = new MaterialPropertyBlock();
                _blocks[i].SetVectorArray("_Tint", t);
                _blocks[i].SetFloat("_TintUse", plainTint ? 1f : 0f);
            }
        }

        void Update()
        {
            var cam = Camera.main;
            Draw(cam != null ? cam.transform.position : Vector3.zero);
        }

        public void Draw(Vector3 eye)
        {
            if (mesh == null || materials == null) return;
            if (_parts == null) Prepare();
            if (_parts == null) return;
            if (far > 0f && bounds.SqrDistance(eye) > far * far) return;
            for (int s = 0; s < mesh.subMeshCount && s < materials.Length; s++)
            {
                if (materials[s] == null) continue;
                for (int i = 0; i < _parts.Length; i++)
                    Graphics.DrawMeshInstanced(mesh, s, materials[s], _parts[i], _parts[i].Length, _blocks[i],
                        shadows ? ShadowCastingMode.On : ShadowCastingMode.Off, true, 0);
            }
        }
    }
}
