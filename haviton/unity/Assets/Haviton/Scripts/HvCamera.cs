using UnityEngine;

namespace Haviton
{
    /// Камера: за плечима, згори, збоку або очима героя — як у паспорті гри. У хаті лишається в хаті.
    public class HvCamera : MonoBehaviour
    {
        public HvHero hero;
        public string mode = "third";          // third, first, top, side, iso
        public bool small;                     // маленький герой (Колобок) — камера нижче й ближче
        public bool indoor;
        public Vector4 room;                   // x від, z від, x до, z до
        public float roomHeight = 3f;

        void LateUpdate()
        {
            if (hero != null) Place(mode == "first" ? 1f : Mathf.Clamp01(6f * Time.deltaTime));
        }

        bool Inside(Vector3 p)
        {
            return indoor && p.x > room.x && p.x < room.z && p.z > room.y && p.z < room.w && p.y < roomHeight;
        }

        Vector3 Keep(Vector3 want, Vector3 at)
        {
            const float gap = 0.44f;
            var r = new Vector3(Mathf.Clamp(want.x, room.x + gap, room.z - gap), Mathf.Min(want.y, roomHeight - 0.3f), Mathf.Clamp(want.z, room.y + gap, room.w - gap));
            if (new Vector2(r.x - at.x, r.z - at.z).magnitude < 0.35f)
            {
                var to = new Vector2((room.x + room.z) * 0.5f - at.x, (room.y + room.w) * 0.5f - at.z);
                to = to.magnitude > 0.1f ? to.normalized * 0.6f : new Vector2(0f, -0.6f);
                r.x = at.x + to.x;
                r.z = at.z + to.y;
            }
            return r;
        }

        public void Place(float k)
        {
            var at = hero.transform.position;
            var rot = Quaternion.Euler(0f, hero.yaw, 0f);
            if (mode == "first")
            {
                transform.position = at + Vector3.up * 0.7f;
                transform.rotation = Quaternion.LookRotation(rot * new Vector3(0f, -0.12f, 1f));
                return;
            }
            var target = at + Vector3.up * (small ? 0.15f : 0.75f);
            var off = small ? new Vector3(0f, 1.45f, -3.9f) : new Vector3(0f, 1.75f, -5f);
            if (mode == "top") off = new Vector3(0f, 11f, -2f);
            if (mode == "side") off = new Vector3(7f, 2.2f, 0f);
            if (mode == "iso") off = Quaternion.Euler(0f, -45f, 0f) * new Vector3(0f, 7.5f, -7.5f);
            var want = target + rot * off;
            bool inside = Inside(at) && mode == "third";
            if (inside) want = Keep(want, at);
            else if (mode == "third" && Blocked(target, want))
            {
                bool found = false;
                foreach (var alt in new[] { new Vector3(0f, 1f, -4.2f), new Vector3(0f, 0.5f, -2.6f), new Vector3(0f, 1.6f, -2f) })
                    if (!Blocked(target, target + rot * alt)) { want = target + rot * alt; found = true; break; }
                if (!found) want = target + rot * new Vector3(0f, 1.4f, -1.2f);
            }
            transform.position = Vector3.Lerp(transform.position, want, k);
            if (inside) transform.position = Keep(transform.position, at);
            transform.rotation = Quaternion.LookRotation(target - transform.position);
        }

        bool Blocked(Vector3 a, Vector3 b)
        {
            foreach (var h in Physics.SphereCastAll(a, 0.15f, (b - a).normalized, Vector3.Distance(a, b), ~0, QueryTriggerInteraction.Ignore))
                if (h.transform != hero.transform && !h.transform.IsChildOf(hero.transform)) return true;
            return false;
        }
    }
}
