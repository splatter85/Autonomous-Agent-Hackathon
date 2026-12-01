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

    [STAThread]
    private static int Main(string[] args)
    {
        // The owning Python test creates and deletes an exclusive temporary directory.
        var root = args[0];
        var help = Bootstrap.HelpFor(root);
        Require(!help.Contains(root) && help.Contains("Never request or read keys"),
                "Help must expose only allowlisted diagnostics");
        Require(Bootstrap.HelpFor("package").Contains("incomplete"), "Incomplete extraction help");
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
        using (var form = new FirstWindow(root))
        {
            Require(form.Handle != IntPtr.Zero && form.Text == "Agent Desk Setup" && !form.Visible,
                    "Windows can create the first form handle without Python or showing a window");
        }
        Console.WriteLine("Native runtime, redaction, launch and hidden first-form checks passed.");
        return 0;
    }
}
