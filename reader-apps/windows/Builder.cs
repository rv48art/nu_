// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;

[assembly: AssemblyTitle("nu_ File Apps")]
[assembly: AssemblyDescription("Local app builder for nu_ programs")]
[assembly: AssemblyProduct("nu_ File Apps")]
[assembly: AssemblyCompany("Haru Studio")]
[assembly: AssemblyVersion("0.1.0.0")]

internal static class FileApps {
    [STAThread]
    static int Main(string[] args) {
        bool verify=args.Length==1 && args[0]=="--check";
        try {
            string root=AppDomain.CurrentDomain.BaseDirectory;
            string python=Path.Combine(root,@"runtime\pythonw.exe");
            if(args.Length>0&&!verify)throw new ArgumentException("Open a program in the File Apps window.");
            string parameters=verify?@"-IB -X utf8 verify.py":@"-IB -X utf8 builder.py";
            foreach(string item in new[]{@"support\sdk\Files\types.tsv",@"support\sdk\fonts\NuMono-Regular.ttf",
                                         @"builder.py",@"verify.py",@"Modes.nu",@"host\reader-x64.exe",@"runtime\pythonw.exe"}) {
                if(!File.Exists(Path.Combine(root,item)))throw new FileNotFoundException("Reinstall nu_ File Apps. Missing "+item);
            }
            var info=new ProcessStartInfo(python,parameters) {WorkingDirectory=root,UseShellExecute=false};
            foreach(string key in new[]{"QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","QT_QPA_PLATFORMTHEME",
                "QML_IMPORT_PATH","QML2_IMPORT_PATH","QT_QPA_PLATFORM","PYTHONPATH","PYTHONHOME","QT_MEDIA_BACKEND"})
                info.EnvironmentVariables.Remove(key);
            if(verify)info.EnvironmentVariables["QT_QPA_PLATFORM"]="offscreen";
            info.EnvironmentVariables["PATH"]=Path.Combine(root,"runtime")+";"+
                Path.Combine(root,@"runtime\PySide6")+";"+Environment.SystemDirectory;
            using(var desktop=Process.Start(info)) {
                desktop.WaitForExit();
                if(desktop.ExitCode!=0)throw new InvalidOperationException("nu_ File Apps stopped. Check the installation.");
            }
            return 0;
        }catch(Exception e){
            if(!verify)MessageBox.Show(e.Message,"nu_ File Apps",MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return 1;
        }
    }
}
