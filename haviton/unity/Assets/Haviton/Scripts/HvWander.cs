using UnityEngine;

namespace Haviton
{
    /// Курка, кіт, горобець: гуляють біля свого місця й тікають від героя.
    public class HvWander : MonoBehaviour
    {
        public float radius = 2.5f, speed = 1.2f;
        public HvRig rig;
        public Transform hero;

        Vector3 _home, _to;
        float _wait, _lift;

        void Start()
        {
            _home = _to = transform.position;
            _wait = Random.Range(0.5f, 2f);
            RaycastHit h;
            if (Floor(_home, out h)) _lift = _home.y - h.point.y;
        }

        static bool Floor(Vector3 p, out RaycastHit hit)
        {
            return Physics.Raycast(p + Vector3.up * 1.2f, Vector3.down, out hit, 6f, ~0, QueryTriggerInteraction.Ignore);
        }

        void Update()
        {
            float dt = Time.deltaTime;
            var p = transform.position;
            if (hero != null && Vector3.Distance(p, hero.position) < 2.2f)
            {
                var away = p - hero.position;
                away.y = 0f;
                _to = p + away.normalized * 3f;
                _wait = 0f;
            }
            float go = 0f;
            if (_wait > 0f) _wait -= dt;
            else
            {
                var to = _to - p;
                to.y = 0f;
                if (to.magnitude < 0.3f || Physics.Raycast(p + Vector3.up * 0.25f, to.normalized, 0.5f, ~0, QueryTriggerInteraction.Ignore))
                {
                    var r = Random.insideUnitCircle * radius;
                    _to = _home + new Vector3(r.x, 0f, r.y);
                    _wait = Random.Range(1f, 3.5f);
                }
                else
                {
                    go = speed;
                    p += to.normalized * speed * dt;
                    RaycastHit h;
                    if (Floor(p, out h)) p.y = Mathf.Lerp(p.y, h.point.y + _lift, 10f * dt);
                    transform.position = p;
                    transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(to), 8f * dt);
                }
            }
            if (rig != null) rig.speed = go;
        }
    }
}
