// SPDX-License-Identifier: GPL-3.0-or-later
// Opens the bundled Windows app without installing Python, fonts or a service.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("nu_ OS for Windows")]
[assembly: AssemblyProduct("nu_ OS")]
[assembly: AssemblyVersion("2.0.0.4")]
[assembly: AssemblyInformationalVersion("2.0 RC4")]

internal static class Start {
    [STAThread] static int Main(string[] args) {
        try {
            string root=AppDomain.CurrentDomain.BaseDirectory;
            string mode="";
            if(args.Length==1) {
                switch(args[0]) {
                    case "--auku":
                        mode=" --assistant";
                        break;
                    case "--studio": case "--symbols": case "--library": case "--appearance":
                    case "--games": case "--yolk": case "--globe": case "--create": case "--files":
                    case "--system": case "--guard": case "--assistant": case "--oidar":
                        mode=" "+args[0];
                        break;
                }
            }
            foreach(string item in new[]{@"runtime\pythonw.exe",@"studio\desktop.py",@"sdk\fonts\NuMono-Regular.ttf"}) {
                if(!File.Exists(Path.Combine(root,item)))
                    throw new FileNotFoundException("Keep the full Windows folder together. Missing " + item);
            }
            var info=new ProcessStartInfo(Path.Combine(root,@"runtime\pythonw.exe"),
                @"-IB -X utf8 studio\desktop.py"+mode) {WorkingDirectory=root,UseShellExecute=false};
            // Keep the Qt plugin search inside this application.
            info.EnvironmentVariables.Remove("QT_PLUGIN_PATH");
            info.EnvironmentVariables.Remove("QT_QPA_PLATFORM_PLUGIN_PATH");
            using(var desktop=Process.Start(info)) {
                desktop.WaitForExit();
                if(desktop.ExitCode!=0)
                    throw new ApplicationException("The desktop closed unexpectedly. Check the files in the Windows folder.");
            }
            return 0;
        } catch(Exception e) {
            MessageBox.Show(e.Message,"nu_ OS",MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return 1;
        }
    }
}
