using UnityEngine;

namespace Haviton
{
    /// Дощ, сніг, порошинки й листя тримаються біля героя.
    public class HvFollow : MonoBehaviour
    {
        public Transform hero;
        public Vector3 offset;
        void LateUpdate() { if (hero != null) transform.position = hero.position + offset; }
    }
}
