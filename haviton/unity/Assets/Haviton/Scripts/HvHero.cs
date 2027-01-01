using UnityEngine;

namespace Haviton
{
    /// Герой: W/S — вперед і назад, A/D — поворот, пробіл — стрибок, права кнопка миші — оглянутися.
    [RequireComponent(typeof(CharacterController))]
    public class HvHero : MonoBehaviour
    {
        public float speed = 5.5f, jump = 5f, gravity = 9.8f;
        public float yaw;                                   // куди дивиться камера, градуси
        public HvRig rig;
        public bool roll;                                   // Колобок: котиться

        CharacterController _body;
        float _fall;
        Vector3 _start;

        void Start()
        {
            _body = GetComponent<CharacterController>();
            _start = transform.position;
            transform.rotation = Quaternion.Euler(0f, yaw, 0f);
        }

        static float Keys(KeyCode plus, KeyCode plus2, KeyCode minus, KeyCode minus2)
        {
            return (Input.GetKey(plus) || Input.GetKey(plus2) ? 1f : 0f) - (Input.GetKey(minus) || Input.GetKey(minus2) ? 1f : 0f);
        }

        void Update()
        {
            float dt = Time.deltaTime;
            yaw += Keys(KeyCode.D, KeyCode.RightArrow, KeyCode.A, KeyCode.LeftArrow) * 2.4f * Mathf.Rad2Deg * dt;
            if (Input.GetMouseButton(1)) yaw += Input.GetAxis("Mouse X") * 4f;
            float go = Keys(KeyCode.W, KeyCode.UpArrow, KeyCode.S, KeyCode.DownArrow);
            var ahead = Quaternion.Euler(0f, yaw, 0f) * Vector3.forward;
            var move = ahead * go * speed;
            if (_body.isGrounded)
            {
                _fall = -1.5f;
                if (Input.GetKeyDown(KeyCode.Space)) _fall = jump;
            }
            else _fall -= gravity * dt;
            _body.Move((move + Vector3.up * _fall) * dt);
            var look = go < 0f ? -ahead : ahead;            // іде назад — обличчям до камери
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(look), Mathf.Min(10f * dt, 1f));
            if (roll && rig != null && rig.torso != null)
            {
                rig.enabled = false;
                float turn = new Vector2(_body.velocity.x, _body.velocity.z).magnitude * dt / 0.3f * Mathf.Rad2Deg;
                rig.torso.RotateAround(rig.torso.parent.position + Vector3.up * 0.3f, transform.right, go < 0f ? -turn : turn);
            }
            else if (rig != null)
            {
                rig.speed = new Vector2(_body.velocity.x, _body.velocity.z).magnitude;
                rig.air = !_body.isGrounded && (_fall > 0f || _fall < -3f);
            }
            if (transform.position.y < -25f)                // упав за край — на початок
            {
                _body.enabled = false;
                transform.position = _start;
                _body.enabled = true;
                _fall = 0f;
            }
        }
    }
}
