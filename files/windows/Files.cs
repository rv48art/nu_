// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;

[assembly: AssemblyTitle("nu_ Files")]
[assembly: AssemblyDescription("Local file reader and media encoder")]
[assembly: AssemblyProduct("nu_ Files")]
[assembly: AssemblyCompany("Haru Studio")]
[assembly: AssemblyVersion("0.1.1.0")]

internal static class Files {
    [STAThread]
    static int Main(string[] args) {
        bool verify=args.Length==1 && args[0]=="--check";
        try {
            string root=AppDomain.CurrentDomain.BaseDirectory;
            string python=Path.Combine(root,@"runtime\pythonw.exe");
            string parameters=@"-IB -X utf8 studio\file_panel.py";
            if(args.Length>1)throw new ArgumentException("Choose one file at a time.");
            if(verify)parameters=@"-IB -X utf8 studio\file_verify.py";
            else if(args.Length==1) {
                string name=args[0];
                if(String.IsNullOrEmpty(name)||name.StartsWith(@"\\")||name.Contains("\"")||
                   name.Contains("\n")||name.Contains("\r"))throw new ArgumentException("Choose a local file.");
                string absolute=Path.GetFullPath(name);
                if(absolute.StartsWith(@"\\")||absolute.Substring(2).Contains(":")||!File.Exists(absolute))
                    throw new FileNotFoundException("Choose a regular file on this computer.");
                parameters+=" \""+absolute+"\"";
            }
            foreach(string item in new[]{@"sdk\Files\Export.nu",@"sdk\Files\types.tsv",@"sdk\fonts\NuMono-Regular.ttf",
                                         @"studio\file_panel.py",@"studio\file_reader.py",@"runtime\pythonw.exe"}) {
                if(!File.Exists(Path.Combine(root,item)))throw new FileNotFoundException("Reinstall nu_ Files. Missing "+item);
            }
            var info=new ProcessStartInfo(python,parameters) {WorkingDirectory=root,UseShellExecute=false};
            foreach(string key in new[]{"QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","QT_QPA_PLATFORMTHEME",
                "QML_IMPORT_PATH","QML2_IMPORT_PATH","QT_QPA_PLATFORM","PYTHONPATH","PYTHONHOME","QT_MEDIA_BACKEND"})
                info.EnvironmentVariables.Remove(key);
            info.EnvironmentVariables["QT_FFMPEG_PROTOCOL_WHITELIST"]="file";
            info.EnvironmentVariables["PATH"]=Path.Combine(root,"runtime")+";"+
                Path.Combine(root,@"runtime\PySide6")+";"+Environment.SystemDirectory;
            using(var desktop=Process.Start(info)) {
                desktop.WaitForExit();
                if(desktop.ExitCode!=0)throw new InvalidOperationException("nu_ Files stopped. Check the installation.");
            }
            return 0;
        }catch(Exception e){
            if(!verify)MessageBox.Show(e.Message,"nu_ Files",MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return 1;
        }
    }
}
