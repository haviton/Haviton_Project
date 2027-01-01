using System;
using System.IO;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Haviton
{
    /// Підказка на екрані, знімок гри (P) і журнал — у теку Znimky, щоб Haviton побачив результат.
    public class HvShow : MonoBehaviour
    {
        public string title = "";
        public string hint = "W/S — вперед/назад · A/D — поворот · пробіл — стрибок · права кнопка миші — оглянутися · N — наступний рівень · P — знімок";

        int _shots, _frames, _errors;
        float _time;
        bool _auto;
        GUIStyle _style;

        static string Dir { get { return Path.Combine(Path.GetDirectoryName(Application.dataPath), "Znimky"); } }

        void Awake()
        {
            QualitySettings.shadows = ShadowQuality.All;
            QualitySettings.shadowResolution = ShadowResolution.VeryHigh;
            QualitySettings.shadowDistance = 90f;
            QualitySettings.shadowCascades = 4;
            QualitySettings.antiAliasing = 4;
            QualitySettings.anisotropicFiltering = AnisotropicFiltering.ForceEnable;
            QualitySettings.pixelLightCount = 4;
            QualitySettings.lodBias = 2f;
        }

        void OnEnable()
        {
            try
            {
                Directory.CreateDirectory(Dir);
                File.AppendAllText(Path.Combine(Dir, "gra.txt"), "Play: " + DateTime.Now + " · " + title + " · Unity " + Application.unityVersion + " · " + SystemInfo.graphicsDeviceName + " · " + QualitySettings.activeColorSpace + "\n");
            }
            catch (IOException) { }
            Application.logMessageReceived += Log;
        }

        void OnDisable()
        {
            Write("Кадрів за секунду: " + (_time > 0f ? (_frames / _time).ToString("0") : "?"));
            Application.logMessageReceived -= Log;
        }

        static void Write(string s)
        {
            try { File.AppendAllText(Path.Combine(Dir, "gra.txt"), s + "\n"); } catch (IOException) { }
        }

        void Log(string text, string stack, LogType type)
        {
            if (type == LogType.Log || type == LogType.Warning || _errors++ > 30) return;
            Write(type + ": " + text + "\n" + stack);
        }

        /// Наступний (1) чи попередній (-1) рівень; після останнього — знову перший.
        public static void Go(int step)
        {
            int n = SceneManager.sceneCountInBuildSettings, i = SceneManager.GetActiveScene().buildIndex;
            if (n > 1 && i >= 0) SceneManager.LoadScene((i + step + n) % n);
        }

        void Update()
        {
            if (Input.GetKeyDown(KeyCode.N)) Go(1);
            if (Input.GetKeyDown(KeyCode.Escape) && !Application.isEditor) Application.Quit();
            _frames++;
            _time += Time.unscaledDeltaTime;
            if (!_auto && Time.timeSinceLevelLoad > 3f) { _auto = true; Shot("gra_" + SceneManager.GetActiveScene().name + ".png"); }
            if (Input.GetKeyDown(KeyCode.P)) Shot("gra_znimok_" + ++_shots + ".png");
        }

        void Shot(string name) { ScreenCapture.CaptureScreenshot(Path.Combine(Dir, name)); }

        void OnGUI()
        {
            if (_style == null) _style = new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, fontSize = Mathf.Max(13, Screen.height / 50) };
            Line(new Rect(0, Screen.height - Screen.height / 18f, Screen.width, Screen.height / 22f), hint);
            Line(new Rect(0, 8, Screen.width, Screen.height / 20f), title);
        }

        void Line(Rect r, string t)
        {
            _style.normal.textColor = new Color(0f, 0f, 0f, 0.7f);
            GUI.Label(new Rect(r.x + 1.5f, r.y + 1.5f, r.width, r.height), t, _style);
            _style.normal.textColor = Color.white;
            GUI.Label(r, t, _style);
        }
    }
}
