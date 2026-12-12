using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
internal static class UgiaLauncher {
    [STAThread]
    private static void Main() {
        string home = AppDomain.CurrentDomain.BaseDirectory;
        string script = Path.Combine(home, ".runtime", "App", "installer", "launch-poly.ps1");
        if (!File.Exists(script)) {
            MessageBox.Show("No encuentro la instalación de UG.IA Studio en .runtime.", "UG.IA Studio", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }
        var psi = new ProcessStartInfo {
            FileName = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System), "WindowsPowerShell", "v1.0", "powershell.exe"),
            Arguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"" + script + "\"",
            WorkingDirectory = Path.GetDirectoryName(script),
            UseShellExecute = false,
            CreateNoWindow = true,
            WindowStyle = ProcessWindowStyle.Hidden
        };
        try { Process.Start(psi); }
        catch (Exception ex) { MessageBox.Show(ex.Message, "UG.IA Studio", MessageBoxButtons.OK, MessageBoxIcon.Error); }
    }
}