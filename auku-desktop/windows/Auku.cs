// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Forms;
[assembly:AssemblyTitle("auku_")]
[assembly:AssemblyDescription("auku_ desktop assistant for nu_ OS")]
[assembly:AssemblyProduct("auku_ Desktop")]
[assembly:AssemblyVersion("1.3.0.0")]
class Auku {
  [STAThread]
  static int Main() {
    try {
      string root=AppDomain.CurrentDomain.BaseDirectory;
      string exe=Path.Combine(root,"runtime","pythonw.exe");
      string app=Path.Combine(root,"app.py");
      if (!File.Exists(exe) || !File.Exists(app)) throw new FileNotFoundException();
      var info = new ProcessStartInfo(exe,"-I -B \""+app+"\"");
      info.WorkingDirectory=root;
      info.UseShellExecute=false;
      info.CreateNoWindow=true;
      var p=Process.Start(info);
      if (p.WaitForExit(3500) && p.ExitCode!=0) throw new InvalidOperationException();
      return 0;
    } catch (Exception) {
      MessageBox.Show("Could not start auku_. Keep the complete application folder together and verify that the runtime is present.","auku_",MessageBoxButtons.OK,MessageBoxIcon.Error);
      return 1;
    }
  }
}
