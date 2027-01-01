// ChemPlant 无控制台启动器源码。
// 重新编译（在项目根目录执行）：
//   %WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe
//   /codepage:65001 /win32icon:assets\icon.ico /r:System.Windows.Forms.dll
//   /r:System.Drawing.dll /out:化工厂模拟器.exe tools\launcher.cs

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("化工厂流程模拟与布置系统")]
[assembly: AssemblyProduct("ChemPlant Simulator")]
[assembly: AssemblyDescription("ChemPlant 化工厂流程模拟与布置系统启动器")]
[assembly: AssemblyFileVersion("1.0.0.0")]

static class Program
{
    class Candidate
    {
        public string Path;
        public string Prefix;
        public Candidate(string path, string prefix) { Path = path; Prefix = prefix; }
    }

    [STAThread]
    static void Main()
    {
        string baseDir = AppDomain.CurrentDomain.BaseDirectory;
        string mainPy = Path.Combine(baseDir, "main.py");
        if (!File.Exists(mainPy))
        {
            MessageBox.Show("未找到 main.py。\n请把本程序放在 ChemPlant 项目根目录后重试。",
                "化工厂模拟器", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }

        Candidate chosen = null;
        foreach (Candidate c in Candidates())
        {
            if (!File.Exists(c.Path)) continue;
            if (CanImportPySide6(c))
            {
                chosen = c;
                break;
            }
        }

        if (chosen == null)
        {
            MessageBox.Show(
                "未找到可用的 Python 3 + PySide6 环境。\n\n" +
                "首次使用请先双击项目中的 run_windows.bat 安装依赖，\n" +
                "安装完成后再双击本程序启动。",
                "化工厂模拟器", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }

        try
        {
            ProcessStartInfo psi = new ProcessStartInfo(
                chosen.Path,
                chosen.Prefix + " \"" + mainPy + "\"");
            psi.WorkingDirectory = baseDir;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            Process.Start(psi);
        }
        catch (Exception ex)
        {
            MessageBox.Show("启动失败：\n" + ex.Message,
                "化工厂模拟器", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    static IEnumerable<Candidate> Candidates()
    {
        List<Candidate> list = new List<Candidate>();
        string win = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);

        list.Add(new Candidate(Path.Combine(win, "pyw.exe"), "-3"));
        string pyw = FindOnPath("pyw.exe");
        if (pyw != null) list.Add(new Candidate(pyw, "-3"));

        list.Add(new Candidate(Path.Combine(win, "py.exe"), "-3"));

        string pythonw = FindOnPath("pythonw.exe");
        if (pythonw != null) list.Add(new Candidate(pythonw, ""));

        list.Add(new Candidate(@"D:\Programs\Python\Python312\pythonw.exe", ""));
        list.Add(new Candidate(@"C:\Python312\pythonw.exe", ""));
        list.Add(new Candidate(Path.Combine(local, @"Programs\Python\Python312\pythonw.exe"), ""));

        try
        {
            foreach (string dir in Directory.GetDirectories(Path.Combine(local, "Programs", "Python"), "Python3*"))
            {
                list.Add(new Candidate(Path.Combine(dir, "pythonw.exe"), ""));
            }
        }
        catch { }

        try
        {
            foreach (string dir in Directory.GetDirectories(@"C:\", "Python3*"))
            {
                list.Add(new Candidate(Path.Combine(dir, "pythonw.exe"), ""));
            }
        }
        catch { }

        // de-duplicate while keeping order
        List<Candidate> unique = new List<Candidate>();
        HashSet<string> seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (Candidate c in list)
        {
            string key = c.Path + "|" + c.Prefix;
            if (seen.Add(key)) unique.Add(c);
        }
        return unique;
    }

    static string FindOnPath(string exe)
    {
        string path = Environment.GetEnvironmentVariable("PATH");
        if (string.IsNullOrEmpty(path)) return null;
        foreach (string dir in path.Split(';'))
        {
            if (string.IsNullOrWhiteSpace(dir)) continue;
            try
            {
                string full = Path.Combine(dir.Trim(), exe);
                if (File.Exists(full)) return full;
            }
            catch { }
        }
        return null;
    }

    static bool CanImportPySide6(Candidate c)
    {
        try
        {
            ProcessStartInfo psi = new ProcessStartInfo(
                c.Path, c.Prefix + " -c \"import PySide6\"");
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            psi.WorkingDirectory = AppDomain.CurrentDomain.BaseDirectory;
            using (Process p = Process.Start(psi))
            {
                if (!p.WaitForExit(10000))
                {
                    try { p.Kill(); } catch { }
                    return false;
                }
                return p.ExitCode == 0;
            }
        }
        catch
        {
            return false;
        }
    }
}
