// Agent Desk post-submission first window. Uses .NET Framework inbox on Windows 11.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Security;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: System.Reflection.AssemblyTitle("Agent Desk Setup")]
[assembly: System.Reflection.AssemblyProduct("Agent Desk")]
[assembly: System.Reflection.AssemblyVersion("1.0.0.0")]

namespace AgentDeskNative
{
    internal static class Bootstrap
    {
        internal const string PythonPage = "https://www.python.org/downloads/windows/";
        private const string Help =
            "Help me continue Agent Desk setup from the extracted Agent Desk folder. " +
            "The first window checks for 64-bit Python 3.12 or newer with Tcl/Tk and pythonw. " +
            "Read README.md. Reuse an installed runtime if it passes the check. " +
            "If it is missing or damaged, guide me to the official python.org Windows installer " +
            "and ask before installing software, approving Windows elevation or starting live work. " +
            "Then reopen Agent Desk Setup and choose Check again. Never request or read keys or passwords. " +
            "Do not touch other desks or bypass an existing STOP.";

        [STAThread]
        private static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new FirstWindow(AppDomain.CurrentDomain.BaseDirectory));
        }

        internal static string HelpFor(string code)
        {
            // Whitelist states, not paths or error payloads.
            var status = code == "package" ? "The extracted Agent Desk package is incomplete."
                : code == "ready" ? "The Python/Tk check passed."
                : code == "launch" ? "The Python/Tk check passed but the setup wizard could not start."
                : "The Python/Tk check has not passed.";
            return status + "\r\n\r\n" + Help;
        }

        internal static string CheckedFile(string file)
        {
            if (String.IsNullOrWhiteSpace(file) || !Path.IsPathRooted(file)) return null;
            try
            {
                file = Path.GetFullPath(file);
                // Do not run server/UNC files, Windows Store stubs or reparse-point files.
                if (file.Length < 4 || file[1] != ':' || file[2] != '\\' ||
                    file.IndexOf("\\Microsoft\\WindowsApps\\", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    (File.GetAttributes(file) & (FileAttributes.Directory | FileAttributes.ReparsePoint)) != 0)
                    return null;
                return file;
            }
            catch (Exception error)
            {
                if (!(error is IOException || error is UnauthorizedAccessException || error is ArgumentException || error is NotSupportedException)) throw;
                return null;
            }
        }

        private static IEnumerable<string> RegisteredRuntimes(RegistryHive hive, RegistryView view)
        {
            var found = new List<string>();
            try
            {
                using (var root = RegistryKey.OpenBaseKey(hive, view))
                using (var versions = root.OpenSubKey(@"Software\Python\PythonCore"))
                {
                    if (versions == null) return found;
                    foreach (var name in versions.GetSubKeyNames().OrderByDescending(n => n, StringComparer.Ordinal).Take(16))
                    {
                        using (var row = versions.OpenSubKey(name + "\\InstallPath"))
                        {
                            if (row == null) continue;
                            var path = row.GetValue("ExecutablePath") as string;
                            var parent = row.GetValue(null) as string;
                            if (String.IsNullOrWhiteSpace(path) && !String.IsNullOrWhiteSpace(parent))
                                path = Path.Combine(parent, "python.exe");
                            if (!String.IsNullOrWhiteSpace(path)) found.Add(path);
                        }
                    }
                }
            }
            catch (Exception error)
            {
                if (!(error is IOException || error is UnauthorizedAccessException || error is ArgumentException || error is SecurityException)) throw;
                }
            return found;
        }

        internal static IEnumerable<string> KnownRuntimes()
        {
            foreach (var hive in new[] { RegistryHive.CurrentUser, RegistryHive.LocalMachine })
                foreach (var path in RegisteredRuntimes(hive, RegistryView.Registry64))
                    yield return path;

            var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            var programFiles = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
            foreach (var minor in new[] { "315", "314", "313", "312" })
            {
                if (!String.IsNullOrEmpty(local))
                    yield return Path.Combine(local, "Programs", "Python", "Python" + minor, "python.exe");
                if (!String.IsNullOrEmpty(programFiles))
                    yield return Path.Combine(programFiles, "Python" + minor, "python.exe");
            }
        }

        internal static ProcessStartInfo LocalProcess(string executable, string arguments, string root)
        {
            return new ProcessStartInfo(executable, arguments)
            {
                WorkingDirectory = root, UseShellExecute = false,
                CreateNoWindow = true, WindowStyle = ProcessWindowStyle.Hidden
            };
        }

        private static bool TestPython(string python, string probe, string root, int milliseconds)
        {
            var start = LocalProcess(python, "-I -S -B \"" + probe + "\"", root);
            start.RedirectStandardOutput = true;
            start.RedirectStandardError = true;
            using (var child = Process.Start(start))
            {
                if (child == null) return false;
                child.BeginOutputReadLine();
                child.BeginErrorReadLine();
                if (child.WaitForExit(milliseconds)) return child.ExitCode == 0;
                try { child.Kill(); } catch (InvalidOperationException) { }
                return false;
            }
        }

        internal static string ResolvePython(string root, IEnumerable<string> candidates,
                                             Func<string, string, string, int, bool> probe)
        {
            var check = CheckedFile(Path.Combine(root, "setup", "guided_runtime.py"));
            if (check == null) return null;
            var examined = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var clock = Stopwatch.StartNew();
            foreach (var raw in candidates)
            {
                var exe = CheckedFile(raw);
                if (exe == null || !examined.Add(exe)) continue;
                var folder = Path.GetDirectoryName(exe);
                var gui = CheckedFile(Path.Combine(folder, "pythonw.exe"));
                if (!String.Equals(Path.GetFileName(exe), "python.exe", StringComparison.OrdinalIgnoreCase) ||
                    gui == null || CheckedFile(Path.Combine(folder, "python3.dll")) == null) continue;
                var remaining = 12000 - (int)clock.ElapsedMilliseconds;
                if (remaining <= 0 || examined.Count > 16) break;
                try
                {
                    if (probe(exe, check, root, Math.Min(3000, remaining))) return gui;
                }
                catch (Exception error)
                {
                    if (!(error is IOException || error is UnauthorizedAccessException || error is InvalidOperationException || error is System.ComponentModel.Win32Exception)) throw;
                    }
            }
            return null;
        }

        internal static string ResolvePython(string root)
        {
            return ResolvePython(root, KnownRuntimes(), TestPython);
        }

        internal static ProcessStartInfo GuidedWizard(string gui, string script, string root)
        {
            var options = LocalProcess(gui, "-E -B \"" + script + "\"", root);
            options.WindowStyle = ProcessWindowStyle.Normal;
            options.EnvironmentVariables["AGENT_DESK_SETUP_MODE"] = "choose";
            return options;
        }
    }

    internal sealed class FirstWindow : Form
    {
        private readonly string root;
        private readonly Label status;
        private readonly Button retry, next, get;
        private string gui, state = "waiting";

        internal FirstWindow(string root)
        {
            this.root = root;
            Text = "Agent Desk Setup";
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            StartPosition = FormStartPosition.CenterScreen;
            AutoScaleMode = AutoScaleMode.Font;
            Font = new Font("Segoe UI", 10);
            MinimumSize = new Size(515, 345);
            ClientSize = new Size(575, 345);

            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(22), ColumnCount = 1 };
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            Controls.Add(layout);
            layout.Controls.Add(new Label { Text = "Set up Agent Desk", Font = new Font("Segoe UI Semibold", 21),
                                           AutoSize = true, Margin = new Padding(4, 4, 4, 14) });
            status = new Label { Text = "Checking your installed Python and window components...",
                                 AutoSize = false, Dock = DockStyle.Fill, Margin = new Padding(6, 0, 4, 10) };
            layout.Controls.Add(status);
            var actions = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoSize = true };
            layout.Controls.Add(actions);
            retry = ButtonOf("Check again", async delegate { await Inspect(); });
            next = ButtonOf("Continue", async delegate { await OpenWizard(); });
            next.Enabled = false;
            AcceptButton = next;
            get = ButtonOf("Get Python", delegate {
                try { Process.Start(new ProcessStartInfo(Bootstrap.PythonPage) { UseShellExecute = true }); }
                catch (Exception error)
                {
                    if (!(error is System.ComponentModel.Win32Exception || error is InvalidOperationException)) throw;
                    MessageBox.Show(this, "Open this official page in your browser:\r\n" + Bootstrap.PythonPage,
                                    "Could not open the download page");
                }
            });
            get.Enabled = false;
            actions.Controls.AddRange(new Control[] { next, retry, get });
            var help = ButtonOf("Ask my agent", delegate { OpenHelp(); });
            help.Anchor = AnchorStyles.Left;
            layout.Controls.Add(help);
            Shown += async delegate { await Inspect(); };
        }

        private static Button ButtonOf(string caption, EventHandler click)
        {
            var button = new Button { Text = caption, AutoSize = true, Margin = new Padding(4), Padding = new Padding(8, 3, 8, 3) };
            button.Click += click;
            return button;
        }

        private async Task Inspect()
        {
            retry.Enabled = false;
            next.Enabled = false;
            get.Enabled = false;
            state = "waiting";
            status.Text = "Checking your installed Python and window components...";
            gui = null;
            if (Bootstrap.CheckedFile(Path.Combine(root, "setup", "guided_setup.py")) == null ||
                Bootstrap.CheckedFile(Path.Combine(root, "setup", "guided_runtime.py")) == null)
            {
                state = "package";
                status.Text = "Agent Desk needs the full extracted folder. Use Extract All on the download, " +
                              "then reopen this app beside the setup folder.";
            }
            else
            {
                var resolved = await Task.Run(() => Bootstrap.ResolvePython(root));
                if (IsDisposed) return;
                gui = resolved;
                state = gui == null ? "missing" : "ready";
                status.Text = gui == null
                    ? "Install or repair 64-bit Python 3.12 or newer from python.org. Choose an install with " +
                      "Tcl/Tk and the windowed launcher. Come back here and click Check again. " +
                      "Agent Desk won't install it or request elevation for you."
                    : "Python and Tcl/Tk are ready. Continue to pick Hermes, Codex, or both. " +
                      "You can also open Sim without signing into either harness.";
            }
            get.Enabled = state == "missing";
            retry.Enabled = true;
            next.Enabled = state == "ready";
        }

        private async Task OpenWizard()
        {
            var script = Bootstrap.CheckedFile(Path.Combine(root, "setup", "guided_setup.py"));
            var exe = Bootstrap.CheckedFile(gui);
            if (exe == null || script == null)
            {
                state = script == null ? "package" : "launch";
                next.Enabled = false;
                status.Text = "Something changed after the check. Click Check again before continuing.";
                return;
            }
            next.Enabled = retry.Enabled = false;
            status.Text = "Opening the Agent Desk setup wizard...";
            try
            {
                using (var child = Process.Start(Bootstrap.GuidedWizard(exe, script, root)))
                {
                    if (child == null) throw new InvalidOperationException("No wizard process");
                    var shown = await Task.Run(() => ObserveWindow(child));
                    if (IsDisposed) return;
                    if (shown)
                    {
                        Close();
                        return;
                    }
                    state = "launch";
                    status.Text = child.HasExited
                        ? "The setup wizard exited before opening. Recheck Python or choose Ask my agent."
                        : "Setup was launched, but its window was not confirmed. Look for Agent Desk before reopening it.";
                }
            }
            catch (Exception error)
            {
                if (!(error is System.ComponentModel.Win32Exception || error is InvalidOperationException)) throw;
                state = "launch";
                status.Text = "Could not open the setup wizard. Recheck Python, or choose Ask my agent.";
            }
            retry.Enabled = true;
        }

        private static bool ObserveWindow(Process child)
        {
            var clock = Stopwatch.StartNew();
            while (clock.ElapsedMilliseconds < 10000)
            {
                if (child.HasExited) return false;
                child.Refresh();
                if (child.MainWindowHandle != IntPtr.Zero) return true;
                System.Threading.Thread.Sleep(100);
            }
            return false;
        }

        private void OpenHelp()
        {
            var prompt = Bootstrap.HelpFor(state);
            using (var help = new Form { Text = "Ask my agent", StartPosition = FormStartPosition.CenterParent,
                                         ClientSize = new Size(560, 290), MinimizeBox = false, MaximizeBox = false })
            {
                var copy = new TextBox { Multiline = true, ReadOnly = true, Text = prompt, Dock = DockStyle.Fill,
                                         ScrollBars = ScrollBars.Vertical, Font = Font };
                var actions = new FlowLayoutPanel { Dock = DockStyle.Bottom, AutoSize = true, Padding = new Padding(10) };
                actions.Controls.Add(ButtonOf("Copy prompt", delegate {
                    try { Clipboard.SetText(prompt); } catch (System.Runtime.InteropServices.ExternalException) {
                        MessageBox.Show(help, "Copy the text manually or save a help file.", "Clipboard unavailable");
                    }
                }));
                actions.Controls.Add(ButtonOf("Save help file", delegate {
                    using (var dialog = new SaveFileDialog { FileName = "Agent Desk setup help.txt",
                                                            Filter = "Text documents|*.txt", OverwritePrompt = true })
                    {
                        if (dialog.ShowDialog(help) != DialogResult.OK) return;
                        try { File.WriteAllText(dialog.FileName, prompt); }
                        catch (Exception error)
                        {
                            if (!(error is IOException || error is UnauthorizedAccessException)) throw;
                            MessageBox.Show(help, "Choose another folder or copy the prompt.", "Could not save help"); }
                    }
                }));
                actions.Controls.Add(ButtonOf("Close", delegate { help.Close(); }));
                var intro = new Label { Text = "Copy or save the prompt. Nothing is sent automatically.",
                                        Dock = DockStyle.Top, Padding = new Padding(6), Height = 37 };
                help.Controls.Add(copy);
                help.Controls.Add(actions);
                help.Controls.Add(intro);
                help.ShowDialog(this);
            }
        }
    }
}
