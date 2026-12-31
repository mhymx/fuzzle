using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
[assembly:AssemblyTitle("Fuzzle Setup")]
[assembly:AssemblyVersion("2.1.0.6")]
[assembly:AssemblyProduct("FuzzleClips")]
static class Boot {
 [STAThread] static int Main(string[] args) {
   string d=Path.Combine(Path.GetTempPath(),"FuzzleSetup-"+Guid.NewGuid().ToString("N"));
   try {
    Directory.CreateDirectory(d);
    var self=Assembly.GetExecutingAssembly();
    foreach(var name in self.GetManifestResourceNames()){
     using(var s=self.GetManifestResourceStream(name)) using(var f=File.Create(Path.Combine(d,name)))s.CopyTo(f);
    }
    string flags="--setup \""+self.Location+"\"";
    foreach(string arg in args) flags+=" \""+arg.TrimEnd('\\').Replace("\"","")+"\"";
    using(var proc=Process.Start(new ProcessStartInfo(Path.Combine(d,"FuzzleClips.exe"),flags){UseShellExecute=false,WorkingDirectory=d})){
      proc.WaitForExit();return proc.ExitCode;
    }
   }catch(Exception e){MessageBox.Show(e.Message,"Fuzzle Setup");return 1;}
   finally{try{Directory.Delete(d,true);}catch{}}
 }
}
