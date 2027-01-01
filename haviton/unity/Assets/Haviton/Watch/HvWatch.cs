// Записує помилки збирання C# у Znimky/pomylky_kodu.txt — щоб Haviton міг їх прочитати.
// Окрема збірка: працює, навіть коли решта коду не збирається.
using System;
using System.IO;
using UnityEditor;
using UnityEditor.Compilation;

namespace Haviton
{
    [InitializeOnLoad]
    static class HvWatch
    {
        const string FilePath = "Znimky/pomylky_kodu.txt";

        static HvWatch()
        {
            CompilationPipeline.compilationStarted += Started;
            CompilationPipeline.assemblyCompilationFinished += Finished;
        }

        static void Started(object _)
        {
            Directory.CreateDirectory("Znimky");
            File.WriteAllText(FilePath, "Збирання: " + DateTime.Now + "\n");
        }

        static void Finished(string assembly, CompilerMessage[] messages)
        {
            foreach (var m in messages)
                if (m.type == CompilerMessageType.Error)
                    File.AppendAllText(FilePath, Path.GetFileName(assembly) + " | " + m.file + ":" + m.line + " | " + m.message + "\n");
        }
    }
}
