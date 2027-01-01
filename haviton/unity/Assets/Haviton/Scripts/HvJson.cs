using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace Haviton
{
    /// Маленький читач JSON: словники, списки, числа (double), рядки, так/ні.
    public static class HvJson
    {
        public static object Parse(string text)
        {
            int i = 0;
            return Value(text, ref i);
        }

        static void Skip(string s, ref int i)
        {
            while (i < s.Length && (char.IsWhiteSpace(s[i]) || s[i] == '\uFEFF')) i++;
        }

        static object Value(string s, ref int i)
        {
            Skip(s, ref i);
            char c = s[i];
            if (c == '{')
            {
                var d = new Dictionary<string, object>();
                i++;
                Skip(s, ref i);
                while (s[i] != '}')
                {
                    Skip(s, ref i);
                    string k = Str(s, ref i);
                    Skip(s, ref i);
                    i++;                                   // двокрапка
                    d[k] = Value(s, ref i);
                    Skip(s, ref i);
                    if (s[i] == ',') { i++; Skip(s, ref i); }
                }
                i++;
                return d;
            }
            if (c == '[')
            {
                var l = new List<object>();
                i++;
                Skip(s, ref i);
                while (s[i] != ']')
                {
                    l.Add(Value(s, ref i));
                    Skip(s, ref i);
                    if (s[i] == ',') { i++; Skip(s, ref i); }
                }
                i++;
                return l;
            }
            if (c == '"') return Str(s, ref i);
            if (c == 't') { i += 4; return true; }
            if (c == 'f') { i += 5; return false; }
            if (c == 'n') { i += 4; return null; }
            int a = i;
            while (i < s.Length && "+-.0123456789eE".IndexOf(s[i]) >= 0) i++;
            return double.Parse(s.Substring(a, i - a), CultureInfo.InvariantCulture);
        }

        static string Str(string s, ref int i)
        {
            var b = new StringBuilder();
            i++;
            while (s[i] != '"')
            {
                if (s[i] == '\\')
                {
                    i++;
                    switch (s[i])
                    {
                        case 'n': b.Append('\n'); break;
                        case 't': b.Append('\t'); break;
                        case 'r': b.Append('\r'); break;
                        case 'b': b.Append('\b'); break;
                        case 'f': b.Append('\f'); break;
                        case 'u':
                            b.Append((char)int.Parse(s.Substring(i + 1, 4), NumberStyles.HexNumber));
                            i += 4;
                            break;
                        default: b.Append(s[i]); break;
                    }
                }
                else b.Append(s[i]);
                i++;
            }
            i++;
            return b.ToString();
        }

        // ---- зручні доступи
        public static Dictionary<string, object> Dict(object o) { return o as Dictionary<string, object> ?? new Dictionary<string, object>(); }

        public static List<object> List(Dictionary<string, object> d, string k)
        {
            object o;
            return d.TryGetValue(k, out o) && o is List<object> ? (List<object>)o : new List<object>();
        }

        public static float Num(Dictionary<string, object> d, string k, float def = 0f)
        {
            object o;
            return d.TryGetValue(k, out o) && o is double ? (float)(double)o : def;
        }

        public static string Text(Dictionary<string, object> d, string k, string def = "")
        {
            object o;
            return d.TryGetValue(k, out o) && o is string ? (string)o : def;
        }

        public static bool Flag(Dictionary<string, object> d, string k)
        {
            object o;
            return d.TryGetValue(k, out o) && o is bool && (bool)o;
        }

        public static float[] Floats(Dictionary<string, object> d, string k)
        {
            var l = List(d, k);
            var r = new float[l.Count];
            for (int i = 0; i < r.Length; i++) r[i] = l[i] is double ? (float)(double)l[i] : 0f;
            return r;
        }
    }
}
