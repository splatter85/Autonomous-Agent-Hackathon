using System;
using System.IO;
using System.Linq;
using AgentDeskNative;

internal static class BootstrapChecks
{
    private static void Require(bool check, string why)
    {
        if (!check) throw new Exception(why);
    }

    private static void PythonFlow()
    {
        var current = false;
        var supported = true;
        var existing = false;
        var trusted = true;
        var downloadThrows = false;
        var becomesReady = false;
        var installs = 0;
        var downloads = 0;
        var exit = 0;
        Func<bool, PythonAssistStatus> attempt = consent => PythonAssist.Run(consent,
            () => current ? "pythonw.exe" : null, () => supported, () => existing,
            delegate { downloads++; if (downloadThrows) throw new IOException("offline"); },
            () => trusted, delegate { installs++; current = becomesReady; return exit; });
        current = true;
        Require(attempt(true) == PythonAssistStatus.Ready && downloads == 0 && installs == 0,
                "Reuse a working existing Python, without a download");
        current = false;
        supported = false;
        Require(attempt(true) == PythonAssistStatus.Unsupported && downloads == 0, "Non-x64 is manual");
        supported = true;
        existing = true;
        Require(attempt(true) == PythonAssistStatus.ExistingSetup && downloads == 0, "Do not repair or replace an existing 3.14");
        existing = false;
        Require(attempt(false) == PythonAssistStatus.NeedsReview && downloads == 0 && installs == 0,
                "No or canceled dependency review does nothing");
        downloadThrows = true;
        Require(attempt(true) == PythonAssistStatus.DownloadFailed && downloads == 1 && installs == 0,
                "Download failure can be retried without executing");
        downloadThrows = false;
        trusted = false;
        Require(attempt(true) == PythonAssistStatus.Untrusted && downloads == 2 && installs == 0,
                "Bad digest/signature is never executed");
        trusted = true;
        exit = 1602;
        Require(attempt(true) == PythonAssistStatus.Canceled && installs == 1, "Vendor cancel result");
        exit = unchecked((int)0x80070642);
        Require(attempt(true) == PythonAssistStatus.Canceled && installs == 2, "Wrapped vendor cancel result");
        exit = 3010;
        Require(attempt(true) == PythonAssistStatus.RestartNeeded && installs == 3, "Do not restart machine in bootstrap");
        exit = 1;
        Require(attempt(true) == PythonAssistStatus.SetupFailed && installs == 4, "Installer failure leaves retry/manual path");
        exit = 0;
        Require(attempt(true) == PythonAssistStatus.RecheckNeeded && installs == 5,
                "A successful exit without usable Tk does not pass");
        becomesReady = true;
        Require(attempt(true) == PythonAssistStatus.Ready && installs == 6, "Successful retry rechecks same interpreter probe");
        current = false;
        Require(PythonAssist.Run(true, () => null, () => true, () => existing,
            () => { }, () => { existing = true; return true; },
            () => { throw new Exception("installer ran after shared state changed"); }) == PythonAssistStatus.ExistingSetup,
            "Detect a competing Python install before start");
        Require(PythonAssist.Url == "https://www.python.org/ftp/python/3.14.10/python-3.14.10-amd64.exe" &&
                PythonAssist.Sha256 == "92480239264744fe0386a1bd8275786fefa126e3129e56a68e22b52c73329965",
                "Use one exact official artifact");
        Require(PythonAssist.IsRebootExit(3010) &&
                PythonAssist.IsRebootExit(unchecked((int)0x80070BC2)) &&
                !PythonAssist.IsRebootExit(1602), "Recognize raw and wrapped restart-required exit codes");
        Require(PythonAssist.Run(true, () => null, () => true, () => false,
            () => { throw new UnauthorizedAccessException("fixture"); }, () => true, () => 0)
            == PythonAssistStatus.AccessDenied, "Distinguish access denied from a network failure");
        var target = @"C:\sample user\AgentDeskPrerequisites\Python314";
        var args = PythonAssist.InstallerArgs(target);
        Require(args.Contains("/passive /norestart") && args.Contains("InstallAllUsers=0") &&
                args.Contains("PrependPath=0") && args.Contains("AppendPath=0") &&
                args.Contains("Include_launcher=0") && args.Contains("AssociateFiles=0") &&
                args.Contains("Include_tcltk=1") && args.Contains("TargetDir=\"" + target + "\""),
                "The only changes are the reviewed per-user runtime");
        using (var wrong = new MemoryStream(new byte[] {1,2,3}))
            Require(!PythonAssist.IsPinnedAndTrusted(wrong, "not a real installer", _ => {
                throw new Exception("Unpinned payload must not reach Windows signature probe");
            }), "Mismatched payload bytes refuse verification");
    }


    [STAThread]
    private static int Main(string[] args)
    {
        // The owning Python test creates and deletes an exclusive temporary directory.
        PythonFlow();
        var root = args[0];
        // Optional verification-only check of the independently acquired upstream installer.
        // No network, execution, or install occurs in the test.
        var signedArtifact = Environment.GetEnvironmentVariable("AGENT_DESK_VERIFY_OFFICIAL_PYTHON_ONLY");
        if (!String.IsNullOrEmpty(signedArtifact))
        {
            using (var input = new FileStream(signedArtifact, FileMode.Open, FileAccess.Read, FileShare.Read))
                Require(PythonAssist.IsPinnedAndTrusted(input, signedArtifact, PythonAssist.WindowsTrust),
                        "Exact upstream Python installer must verify while opened read-only");
            Console.WriteLine("Official Python runtime artifact validated; not executed.");
        }
        var partial = Path.Combine(root, "Partial private prerequisite");
        Directory.CreateDirectory(partial);
        Require(!PythonAssist.RemoveEmptyOwnFailedTarget(partial, () => true) && Directory.Exists(partial),
                "Even an empty target with a registration is retained");
        var file = Path.Combine(partial, "preserve.txt");
        File.WriteAllText(file, "preserve");
        Require(!PythonAssist.RemoveEmptyOwnFailedTarget(partial, () => false) && File.Exists(file),
                "Never delete a populated target");
        File.Delete(file);
        Require(PythonAssist.RemoveEmptyOwnFailedTarget(partial, () => false) && !Directory.Exists(partial),
                "Only remove the owned, failed, empty and unregistered target to make retry work");
        var help = Bootstrap.HelpFor(root);
        Require(!help.Contains(root) && help.Contains("Never request or read keys"),
                "Help must expose only allowlisted diagnostics");
        Require(Bootstrap.HelpFor("package").Contains("incomplete"), "Incomplete extraction help");
        Require(help.Contains("this same extracted Agent Desk Setup.exe") && help.Contains("dependency review"), "Agent help must use the same approval flow");
        Require(Bootstrap.CheckedFile(@"\\not-a-local-host\python.exe") == null, "UNC path must not be probed");
        Require(Bootstrap.CheckedFile("not rooted") == null, "Relative path must not be probed");
        var testProbes = 0;
        Func<string, string, string, int, bool> tryPython = delegate(string exe, string probe, string target, int timeout) {
            testProbes++;
            Require(target == root && timeout > 0 && timeout <= 3000, "Probe must be local and bounded");
            Require(probe == Path.Combine(root, "setup", "guided_runtime.py"), "Probe uses the same extracted payload");
            return target == root && exe.Contains("Valid Python");
        };
        var valid = Path.Combine(root, "Valid Python", "python.exe");
        var broken = Path.Combine(root, "Broken Python", "python.exe");
        Require(Bootstrap.ResolvePython(root, new[] { valid }, tryPython) == null && testProbes == 0,
                "Incomplete bundle does not start Python");
        Directory.CreateDirectory(Path.Combine(root, "setup"));
        File.WriteAllText(Path.Combine(root, "setup", "guided_runtime.py"), "fixture");
        Require(Bootstrap.ResolvePython(root, new string[0], tryPython) == null && testProbes == 0,
                "Missing Python is a normal result");
        foreach (var exe in new[] { broken, valid })
        {
            var dir = Path.GetDirectoryName(exe);
            Directory.CreateDirectory(dir);
            foreach (var name in new[] { "python.exe", "pythonw.exe", "python3.dll" })
                File.WriteAllText(Path.Combine(dir, name), "injected fake, never executed");
        }
        var gui = Bootstrap.ResolvePython(root, new[] { broken, broken, valid }, tryPython);
        Require(gui == Path.Combine(root, "Valid Python", "pythonw.exe") && testProbes == 2,
                "Reject broken Tcl probe, deduplicate, and use the matching pythonw");
        var script = Path.Combine(root, "setup", "guided_setup.py");
        var launch = Bootstrap.GuidedWizard(gui, script, root);
        Require(launch.FileName == gui && launch.Arguments.EndsWith("\"" + script + "\"") &&
                !launch.UseShellExecute && launch.CreateNoWindow &&
                launch.EnvironmentVariables["AGENT_DESK_SETUP_MODE"] == "choose",
                "Guide launches exact local windowed interpreter with no terminal or shell");
        Require(Bootstrap.GuidedWizard(gui, script, root, true).EnvironmentVariables["AGENT_DESK_SETUP_MODE"] == "hermes",
                "Preserve the explicit Hermes setup route");
        using (var form = new FirstWindow(root))
        {
            Require(form.Handle != IntPtr.Zero && form.Text == "Agent Desk Setup" && !form.Visible,
                    "Windows can create the first form handle without Python or showing a window");
        }
        Console.WriteLine("Native runtime, redaction, launch and hidden first-form checks passed.");
        return 0;
    }
}
