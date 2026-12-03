// Agent Desk post-submission first window. Uses .NET Framework inbox on Windows 11.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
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
            "If Python is missing, open this same extracted Agent Desk Setup.exe and use its Install Python button. " +
            "Stop at dependency review for my approval; do not substitute scripts, exercise elevated privileges, or start live work. Use Official download page for manual repair if setup detects an existing copy. " +
            "After the installer exits, Check again in this same window and continue. Never request or read keys or passwords. " +
            "Do not touch other desks or bypass an existing STOP.";

        [STAThread]
        private static int Main(string[] args)
        {
            var root = AppDomain.CurrentDomain.BaseDirectory;
            if (args.Length == 1 && args[0] == "--check-guided-runtime")
                return ResolvePython(root) != null ? 0 : 1;
            if (args.Length > 1 || (args.Length == 1 && args[0] != "--open-desk" && args[0] != "--hermes"))
                return 2;
            var desk = args.Length == 1 && args[0] == "--open-desk";
            var hermes = args.Length == 1 && args[0] == "--hermes";
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new FirstWindow(root, desk, hermes));
            return 0;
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
            var owned = PythonAssist.Home();
            if (owned != null) yield return Path.Combine(PythonAssist.Target(owned), "python.exe");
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

        internal static ProcessStartInfo GuidedWizard(string gui, string script, string root, bool hermes = false)
        {
            var options = LocalProcess(gui, "-E -B \"" + script + "\"", root);
            options.WindowStyle = ProcessWindowStyle.Normal;
            options.EnvironmentVariables["AGENT_DESK_SETUP_MODE"] = hermes ? "hermes" : "choose";
            return options;
        }
    }

    internal enum PythonAssistStatus { Ready, NeedsReview, Canceled, Unsupported, ExistingSetup, Busy, AccessDenied, DownloadFailed, Untrusted, SetupFailed, RestartNeeded, RecheckNeeded }

    internal static class PythonAssist
    {
        // Exact x64 full installer from https://www.python.org/downloads/release/python-31410/.
        internal const string Version = "3.14.10";
        internal const string Url = "https://www.python.org/ftp/python/3.14.10/python-3.14.10-amd64.exe";
        internal const string Sha256 = "92480239264744fe0386a1bd8275786fefa126e3129e56a68e22b52c73329965";
        internal const string Publisher = "Python Software Foundation";
        internal const string FileName = "python-3.14.10-amd64.exe";
        private const long MaxBytes = 36000000;

        internal static string Home()
        {
            var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            return String.IsNullOrEmpty(local) ? null : Path.Combine(local, "Agentware", "AgentDeskPrerequisites");
        }

        internal static string Target(string home) { return Path.Combine(home, "Python314"); }

        private static bool OwnedDirectory(string folder)
        {
            // Don't install into a redirected tree or use a shared/remote location.
            if (String.IsNullOrEmpty(folder) || !Path.IsPathRooted(folder)) return false;
            var full = Path.GetFullPath(folder);
            if (full.Length < 4 || full[1] != ':' || full[2] != '\\') return false;
            for (var current = new DirectoryInfo(full); current.Parent != null; current = current.Parent)
            {
                if (current.Exists && (current.Attributes & FileAttributes.ReparsePoint) != 0) return false;
            }
            return true;
        }

        private static bool Supported()
        {
            // Use the host architecture (not the executing process if it is emulated).
            var architecture = Environment.GetEnvironmentVariable("PROCESSOR_ARCHITEW6432");
            if (String.IsNullOrEmpty(architecture)) architecture = Environment.GetEnvironmentVariable("PROCESSOR_ARCHITECTURE");
            return String.Equals(architecture, "AMD64", StringComparison.OrdinalIgnoreCase);
        }

        private static bool Existing314(string home)
        {
            var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (Directory.Exists(Target(home)) ||
                Directory.Exists(Path.Combine(local, "Programs", "Python", "Python314"))) return true;
            return Registered314();
        }

        private static bool Registered314()
        {
            // Python's installer upgrades an already-installed Python of the same series.
            // Do not let this path repair/upgrade any existing install as a side effect.
            foreach (var hive in new[] { RegistryHive.CurrentUser, RegistryHive.LocalMachine })
                foreach (var view in new[] { RegistryView.Registry32, RegistryView.Registry64 })
                    using (var key = RegistryKey.OpenBaseKey(hive, view))
                    {
                        foreach (var tag in new[] { "3.14", "3.14-32", "3.14-arm64", "3.14t" })
                            using (var installed = key.OpenSubKey(@"Software\Python\PythonCore\" + tag + @"\InstallPath"))
                                if (installed != null) return true;
                    }
            return false;
        }

        internal static bool RemoveEmptyOwnFailedTarget(string target, Func<bool> registered)
        {
            // Called only after a just-started vendor install failed, when its target
            // did not exist before launch. Never recurse or alter a registration.
            try
            {
                if (!OwnedDirectory(target) || !Directory.Exists(target) || registered() ||
                    Directory.EnumerateFileSystemEntries(target).Any()) return false;
                Directory.Delete(target, false);
                return true;
            }
            catch (IOException) { return false; }
            catch (UnauthorizedAccessException) { return false; }
            catch (SecurityException) { return false; }
        }

        internal static bool IsRebootExit(int code)
        {
            return code == 3010 || code == 1641 ||
                   unchecked((uint)code) == 0x80070BC2 || unchecked((uint)code) == 0x80070669;
        }

        internal static string InstallerArgs(string target)
        {
            return "/passive /norestart InstallAllUsers=0 Include_launcher=0 InstallLauncherAllUsers=0 " +
                   "PrependPath=0 AppendPath=0 AssociateFiles=0 Shortcuts=0 Include_tcltk=1 Include_exe=1 " +
                   "Include_pip=1 Include_test=0 Include_doc=0 TargetDir=\"" + target + "\"";
        }

        private static void Fetch(string file, Action<string> progress)
        {
            var clock = Stopwatch.StartNew();
            var request = (HttpWebRequest)WebRequest.Create(Url);
            request.AllowAutoRedirect = false;
            request.Timeout = 30000;
            request.ReadWriteTimeout = 15000;
            // This setting is local to this bootstrap process; do not alter machine TLS configuration.
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
            using (var response = (HttpWebResponse)request.GetResponse())
            {
                if (response.StatusCode != HttpStatusCode.OK || response.ContentLength > MaxBytes)
                    throw new IOException("Unexpected Python download response.");
                using (var input = response.GetResponseStream())
                using (var output = new FileStream(file, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    byte[] buffer = new byte[65536];
                    long done = 0;
                    int count, shown = -1;
                    while ((count = input.Read(buffer, 0, buffer.Length)) != 0)
                    {
                        done += count;
                        if (done > MaxBytes || clock.Elapsed.TotalMinutes > 2) throw new IOException("Python download exceeded its bound.");
                        output.Write(buffer, 0, count);
                        int mb = (int)(done / 1000000);
                        if (mb != shown && mb % 2 == 0) { progress("Downloading Python (" + mb + " MB)…"); shown = mb; }
                    }
                    output.Flush(true);
                    if (done == 0 || (response.ContentLength >= 0 && response.ContentLength != done))
                        throw new IOException("Incomplete Python download.");
                }
            }
        }

        internal static string Hash(Stream stream)
        {
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
        }

        internal static bool WindowsTrust(string path)
        {
            var command = @"$ErrorActionPreference='Stop';" +
                @"$s=Microsoft.PowerShell.Security\Get-AuthenticodeSignature -LiteralPath $env:AGENT_DESK_PREREQ_FILE;" +
                @"if($s.Status -eq 'Valid' -and $s.SignerCertificate -and " +
                @"$s.SignerCertificate.GetNameInfo([Security.Cryptography.X509Certificates.X509NameType]::SimpleName,$false) -ceq 'Python Software Foundation'){exit 0};exit 1";
            var system = Environment.SystemDirectory;
            var ps = Bootstrap.CheckedFile(Path.Combine(system, "WindowsPowerShell", "v1.0", "powershell.exe"));
            if (ps == null) return false;
            var info = Bootstrap.LocalProcess(ps, "-NoLogo -NoProfile -NonInteractive -EncodedCommand " +
                Convert.ToBase64String(Encoding.Unicode.GetBytes(command)), Path.GetDirectoryName(ps));
            // LiteralPath comes only through a private environment variable, not command construction.
            info.EnvironmentVariables["AGENT_DESK_PREREQ_FILE"] = path;
            info.EnvironmentVariables["PSModulePath"] = Path.Combine(Path.GetDirectoryName(ps), "Modules");
            using (var proc = Process.Start(info))
            {
                if (proc == null) return false;
                if (proc.WaitForExit(30000)) return proc.ExitCode == 0;
                try { proc.Kill(); } catch (InvalidOperationException) { }
                return false;
            }
        }

        internal static bool IsPinnedAndTrusted(Stream locked, string path, Func<string, bool> verify)
        {
            return Hash(locked) == Sha256 && verify(path);
        }

        private static int RunInstaller(string file, string target)
        {
            var opts = new ProcessStartInfo(file, InstallerArgs(target)) {
                WorkingDirectory = Path.GetDirectoryName(file), UseShellExecute = false
            };
            using (var proc = Process.Start(opts))
            {
                if (proc == null) return 1;
                // Preserve vendor progress/cancel; don't terminate an in-flight MSI transaction.
                proc.WaitForExit();
                return proc.ExitCode;
            }
        }

        internal static PythonAssistStatus Run(bool consent, Func<string> resolve, Func<bool> supported,
            Func<bool> existing, Action download, Func<bool> verified, Func<int> install)
        {
            if (resolve() != null) return PythonAssistStatus.Ready;  // No changes if working.
            if (!supported()) return PythonAssistStatus.Unsupported;
            if (existing()) return PythonAssistStatus.ExistingSetup;
            if (!consent) return PythonAssistStatus.NeedsReview;
            try { download(); }
            catch (Exception err)
            {
                if (err is UnauthorizedAccessException) return PythonAssistStatus.AccessDenied;
                if (!(err is IOException || err is WebException)) throw;
                return PythonAssistStatus.DownloadFailed;
            }
            if (!verified()) return PythonAssistStatus.Untrusted;
            if (resolve() != null) return PythonAssistStatus.Ready;
            if (existing()) return PythonAssistStatus.ExistingSetup;
            var exit = install();
            if (exit == 1223 || exit == 1602 || unchecked((uint)exit) == 0x80070642 ||
                unchecked((uint)exit) == 0x800704C7) return PythonAssistStatus.Canceled;
            if (IsRebootExit(exit)) return PythonAssistStatus.RestartNeeded;
            if (exit != 0) return PythonAssistStatus.SetupFailed;
            return resolve() != null ? PythonAssistStatus.Ready : PythonAssistStatus.RecheckNeeded;
        }

        internal static PythonAssistStatus Start(string bundle, Action<string> progress)
        {
            var home = Home();
            if (!Supported()) return PythonAssistStatus.Unsupported;
            if (!OwnedDirectory(home)) return PythonAssistStatus.AccessDenied;
            var target = Target(home);
            if (!OwnedDirectory(target)) return PythonAssistStatus.ExistingSetup;
            Directory.CreateDirectory(home);
            using (var lockFile = TryLock(home))
            {
                if (lockFile == null) return PythonAssistStatus.Busy;
                var scratch = Path.Combine(home, "download-" + Guid.NewGuid().ToString("n"));
                var file = Path.Combine(scratch, FileName);
                FileStream locked = null;
                try
                {
                    return Run(true, () => Bootstrap.ResolvePython(bundle), Supported, () => Existing314(home),
                        delegate { Directory.CreateDirectory(scratch); Fetch(file, progress); },
                        delegate {
                            progress("Verifying Python's exact release and Windows signature…");
                            if (Bootstrap.CheckedFile(file) == null) return false;
                            locked = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read);
                            // Deny writes/deletes between verification and running these exact bytes.
                            return IsPinnedAndTrusted(locked, file, WindowsTrust);
                        },
                        delegate {
                            progress("Installing Python for this Windows user…");
                            var result = RunInstaller(file, target);
                            if (result != 0 && !IsRebootExit(result))
                                RemoveEmptyOwnFailedTarget(target, Registered314);
                            return result;
                        });
                }
                finally
                {
                    if (locked != null) locked.Dispose();
                    try { if (File.Exists(file)) File.Delete(file); if (Directory.Exists(scratch)) Directory.Delete(scratch); }
                    catch (IOException) { } catch (UnauthorizedAccessException) { }
                }
            }
        }

        private static FileStream TryLock(string home)
        {
            var file = Path.Combine(home, "python-setup.lock");
            if (File.Exists(file) && (File.GetAttributes(file) & FileAttributes.ReparsePoint) != 0)
                return null;
            try { return new FileStream(file, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None); }
            catch (IOException) { return null; }
        }
    }

    internal sealed class FirstWindow : Form
    {
        private readonly string root;
        private readonly Label status;
        private readonly Button retry, next, get;
        private readonly bool desk, hermes;
        private string gui, state = "waiting";
        private Process pendingWizard;
        private bool installing, opening;

        internal FirstWindow(string root, bool desk = false, bool hermes = false)
        {
            this.root = root;
            this.desk = desk;
            this.hermes = hermes;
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
            next = ButtonOf(desk ? "Open Agent Desk" : "Continue", async delegate { await OpenWizard(); });
            next.Enabled = false;
            AcceptButton = next;
            get = ButtonOf("Install Python", async delegate { await ReviewAndInstall(); });
            get.Enabled = false;
            var manual = ButtonOf("Official download page", delegate { OfficialDownload(); });
            actions.Controls.AddRange(new Control[] { next, retry, get, manual });
            FormClosing += delegate(object sender, FormClosingEventArgs args) {
                if ((installing || opening) && args.CloseReason == CloseReason.UserClosing) args.Cancel = true;
            };
            var help = ButtonOf("Ask my agent", delegate { OpenHelp(); });
            help.Anchor = AnchorStyles.Left;
            layout.Controls.Add(help);
            FormClosed += delegate {
                if (!opening) ReleaseWizard();
            };
            Shown += async delegate {
                await Inspect();
                if (desk && state == "ready" && !IsDisposed) await OpenWizard();
            };
        }

        private static Button ButtonOf(string caption, EventHandler click)
        {
            var button = new Button { Text = caption, AutoSize = true, Margin = new Padding(4), Padding = new Padding(8, 3, 8, 3) };
            button.Click += click;
            return button;
        }

        private void OfficialDownload()
        {
            if (installing) return;
            try { Process.Start(new ProcessStartInfo(Bootstrap.PythonPage) { UseShellExecute = true }); }
            catch (Exception error)
            {
                if (!(error is System.ComponentModel.Win32Exception || error is InvalidOperationException)) throw;
                MessageBox.Show(this, "Open this official page in your browser:\r\n" + Bootstrap.PythonPage,
                                "Could not open the download page");
            }
        }

        private async Task ReviewAndInstall()
        {
            if (state != "missing" || installing) return;
            var choice = MessageBox.Show(this,
                "Agent Desk needs Python and Tcl/Tk to open its windows.\r\n\r\n" +
                "Download and install Python " + PythonAssist.Version + " (32 MB) for this Windows user only? " +
                "Agent Desk verifies the publisher and exact download before running it. " +
                "It won't ask for administrator access, change PATH, or replace an existing Python.\r\n\r\n" +
                "Choose No if you prefer to install or repair Python yourself.",
                "Review Python installation", MessageBoxButtons.YesNo, MessageBoxIcon.Question,
                MessageBoxDefaultButton.Button2);
            if (choice != DialogResult.Yes)
            {
                status.Text = "No changes made. Choose Install Python whenever you're ready, or use the official download page.";
                return;
            }
            installing = true;
            next.Enabled = retry.Enabled = get.Enabled = false;
            var progress = new Progress<string>(text => { if (!IsDisposed && installing) status.Text = text; });
            status.Text = "Checking that the Python install won't overlap anything already installed…";
            var result = PythonAssistStatus.SetupFailed;
            try
            {
                result = await Task.Run(() => PythonAssist.Start(root, ((IProgress<string>)progress).Report));
            }
            catch (UnauthorizedAccessException) { result = PythonAssistStatus.AccessDenied; }
            catch (SecurityException) { result = PythonAssistStatus.AccessDenied; }
            catch (System.ComponentModel.Win32Exception error)
            {
                result = error.NativeErrorCode == 5 || error.NativeErrorCode == 740
                    ? PythonAssistStatus.AccessDenied : PythonAssistStatus.SetupFailed;
            }
            catch (Exception error)
            {
                if (!(error is IOException || error is InvalidOperationException)) throw;
            }
            finally { installing = false; }
            if (IsDisposed) return;
            if (result == PythonAssistStatus.Ready) { await Inspect(); return; }
            state = "missing";
            retry.Enabled = get.Enabled = true;
            switch (result)
            {
                case PythonAssistStatus.ExistingSetup:
                    status.Text = "Another Python 3.14 install may be incomplete. Agent Desk left it alone. Repair Python with the official installer (include Tcl/Tk), then Check again.";
                    break;
                case PythonAssistStatus.Canceled:
                    status.Text = "Python installation was canceled. You can choose Install Python again, or repair any partial install through the official download page.";
                    break;
                case PythonAssistStatus.Unsupported:
                    status.Text = "Automatic setup is available on standard 64-bit (x64) Windows only. Use the official download page to get the right Python, then Check again.";
                    break;
                case PythonAssistStatus.Busy:
                    status.Text = "Another Agent Desk window is setting up Python. Finish there, then Check again here.";
                    break;
                case PythonAssistStatus.AccessDenied:
                    status.Text = "Windows did not allow setup in this user profile. Agent Desk will not ask for administrator access. Try a permitted profile or use the official download page, then Check again.";
                    break;
                case PythonAssistStatus.DownloadFailed:
                    status.Text = "Python could not be downloaded. No installer ran. Check your connection and try again, or use the official download page.";
                    break;
                case PythonAssistStatus.Untrusted:
                    status.Text = "The Python download did not match the expected hash or Windows signature. Nothing was run. Try again or use the official download page.";
                    break;
                case PythonAssistStatus.RestartNeeded:
                    status.Text = "Windows says Python needs a restart. Agent Desk will not restart your PC. Once ready, reopen Setup and choose Check again.";
                    break;
                case PythonAssistStatus.RecheckNeeded:
                    status.Text = "Python reported success, but Agent Desk couldn't verify Tcl/Tk yet. Check again. If it still fails, use Ask my agent or the official download page.";
                    break;
                default:
                    status.Text = "Python setup didn't complete. Check again or open Ask my agent for the next step. Existing Python installations were not intentionally modified.";
                    break;
            }
        }


        private string WizardScript()
        {
            return Path.Combine(root, "setup", desk ? "desk_modes.py" : "guided_setup.py");
        }

        private async Task Inspect()
        {
            if (pendingWizard != null)
            {
                if (pendingWizard.HasExited) ReleaseWizard();
                else
                {
                    pendingWizard.Refresh();
                    if (pendingWizard.MainWindowHandle != IntPtr.Zero)
                    {
                        ReleaseWizard();
                        Close();
                    }
                    else
                        status.Text = "Agent Desk is still opening. Look for the existing window before trying again.";
                    return;
                }
            }
            retry.Enabled = false;
            next.Enabled = false;
            get.Enabled = false;
            state = "waiting";
            status.Text = "Checking your installed Python and window components...";
            gui = null;
            if (Bootstrap.CheckedFile(WizardScript()) == null ||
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
                      "Choose Install Python for a guided install that won't ask for administrator access."
                    : desk ? "Python and Tcl/Tk are ready. Open Agent Desk to choose Real Desk, Sim or Studio."
                           : "Python and Tcl/Tk are ready. Continue to pick Hermes, Codex, or both. " +
                             "You can also open Sim or Studio without signing into either harness.";
            }
            get.Enabled = state == "missing";
            retry.Enabled = true;
            next.Enabled = state == "ready";
        }

        private async Task OpenWizard()
        {
            if (pendingWizard != null || opening) return;
            var script = Bootstrap.CheckedFile(WizardScript());
            var exe = Bootstrap.CheckedFile(gui);
            if (exe == null || script == null)
            {
                state = script == null ? "package" : "launch";
                next.Enabled = false;
                status.Text = "Something changed after the check. Click Check again before continuing.";
                return;
            }
            next.Enabled = retry.Enabled = false;
            opening = true;
            status.Text = desk ? "Opening Agent Desk..." : "Opening the Agent Desk setup wizard...";
            try
            {
                pendingWizard = Process.Start(Bootstrap.GuidedWizard(exe, script, root, hermes));
                if (pendingWizard == null) throw new InvalidOperationException("No wizard process");
                var child = pendingWizard;
                var shown = await Task.Run(() => ObserveWindow(child));
                if (IsDisposed) return;
                if (shown)
                {
                    ReleaseWizard();
                    opening = false;
                    Close();
                    return;
                }
                state = "launch";
                if (child.HasExited)
                {
                    ReleaseWizard();
                    status.Text = "Agent Desk exited before opening. Recheck Python or choose Ask my agent.";
                }
                else
                    status.Text = "Agent Desk is still opening. Check again will look for the same window, not launch another copy.";
            }
            catch (Exception error)
            {
                if (!(error is System.ComponentModel.Win32Exception || error is InvalidOperationException)) throw;
                ReleaseWizard();
                state = "launch";
                status.Text = "Could not open Agent Desk. Recheck Python, or choose Ask my agent.";
            }
            finally
            {
                opening = false;
                if (IsDisposed) ReleaseWizard();
            }
            if (!IsDisposed) retry.Enabled = true;
        }

        private void ReleaseWizard()
        {
            // Disposing the process handle does not terminate the user's wizard.
            if (pendingWizard == null) return;
            pendingWizard.Dispose();
            pendingWizard = null;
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
