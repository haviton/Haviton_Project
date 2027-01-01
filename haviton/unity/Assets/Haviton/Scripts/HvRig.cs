using UnityEngine;

namespace Haviton
{
    /// Хода: руки й ноги навхрест; хто стоїть — легенько дихає.
    public class HvRig : MonoBehaviour
    {
        public Transform torso, armL, armR, legL, legR;
        public bool animal;
        [HideInInspector] public float speed;
        [HideInInspector] public bool air;

        float _phase, _time, _torsoY;

        void Start() { if (torso != null) _torsoY = torso.localPosition.y; _time = Random.value * 9f; }

        static void Turn(Transform t, float x, float z, float w)
        {
            if (t != null) t.localRotation = Quaternion.Slerp(t.localRotation, Quaternion.Euler(-x * Mathf.Rad2Deg, 0f, z * Mathf.Rad2Deg), w);
        }

        void LateUpdate()
        {
            float dt = Time.deltaTime;
            _time += dt;
            float k = Mathf.Clamp01(speed / (animal ? 1.2f : 3.5f));
            _phase += dt * (animal ? 4f + 10f * k : 3f + 9f * k);
            float sw = Mathf.Sin(_phase) * 0.8f * k;
            float w = Mathf.Min(12f * dt, 1f);
            if (animal)
            {
                Turn(legL, sw * 0.8f, 0f, w);
                Turn(legR, -sw * 0.8f, 0f, w);
                Turn(armL, -sw * 0.6f, 0f, w);
                Turn(armR, sw * 0.6f, 0f, w);
            }
            else if (air)
            {
                Turn(legL, 0.7f, 0f, w);
                Turn(legR, -0.3f, 0f, w);
                Turn(armL, 0f, -2.4f, w);
                Turn(armR, 0f, 2.4f, w);
            }
            else
            {
                Turn(legL, sw, 0f, w);
                Turn(legR, -sw, 0f, w);
                Turn(armL, -sw * 0.9f, -0.08f, w);
                Turn(armR, sw * 0.9f, 0.08f, w);
            }
            if (torso != null)
            {
                var p = torso.localPosition;
                p.y = _torsoY + (animal ? 0.15f : 1f) * (Mathf.Abs(Mathf.Sin(_phase)) * 0.05f * k + Mathf.Sin(_time * 2.2f) * 0.012f * (1f - k));
                torso.localPosition = p;
            }
        }
    }
}
