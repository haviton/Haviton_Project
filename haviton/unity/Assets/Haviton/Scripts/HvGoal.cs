using UnityEngine;

namespace Haviton
{
    /// Ціль рівня: герой дійшов — відкривається наступний рівень.
    public class HvGoal : MonoBehaviour
    {
        public Transform hero;
        public Vector3 half = Vector3.one;
        bool _done;

        void Update()
        {
            if (_done || hero == null) return;
            var d = hero.position - transform.position;
            if (Mathf.Abs(d.x) > half.x + 0.3f || Mathf.Abs(d.y) > half.y + 1f || Mathf.Abs(d.z) > half.z + 0.3f) return;
            _done = true;
            HvShow.Go(1);
        }
    }
}
