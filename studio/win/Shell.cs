using System;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Linq;
using System.Reflection;
using System.Windows.Forms;
using System.Drawing;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Web.Script.Serialization;
using System.Security.Cryptography;
using Microsoft.Win32;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
[assembly:AssemblyProduct("FuzzleClips")]
[assembly:AssemblyTitle("Fuzzle")]
[assembly:AssemblyVersion("2.1.0.7")]
[assembly:AssemblyInformationalVersion("2.1.0")]
sealed class StudioIntro:Panel {
 readonly Image mark;
 readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer{Interval=32};
 float phase=.03f,goal=.23f;
 string status="Checking installed version…";
 public StudioIntro(){
    DoubleBuffered=true;Dock=DockStyle.Fill;
    using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("FuzzleMark"))
    using(var icon=Image.FromStream(input))mark=new Bitmap(icon);
    timer.Tick+=(o,e)=>{if(phase<goal-.001){phase+=(goal-phase)*.108f;Invalidate();}};
    timer.Start();
 }
 public void Stage(float value,string message){goal=value;status=message;Invalidate();}
 protected override void Dispose(bool disposing){if(disposing){timer.Dispose();mark.Dispose();}base.Dispose(disposing);}
 protected override void OnPaint(PaintEventArgs e){
    var g=e.Graphics;g.Clear(Color.FromArgb(246,242,232));
    g.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
    g.InterpolationMode=System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
    float scale=Math.Min(Width/460f,Height/310f);g.TranslateTransform((Width-460*scale)/2,(Height-310*scale)/2);g.ScaleTransform(scale,scale);
    using(var sun=new SolidBrush(Color.FromArgb(237,163,106)))
    using(var front=new SolidBrush(Color.FromArgb(212,222,199)))
    using(var back=new SolidBrush(Color.FromArgb(233,230,207))){
      g.FillEllipse(sun,354,20,43,43);
      g.FillPolygon(back,new Point[]{new Point(0,19),new Point(103,65),new Point(138,53),new Point(276,94),new Point(372,49),new Point(460,68),new Point(460,95),new Point(0,95)});
      g.FillPolygon(front,new Point[]{new Point(0,44),new Point(108,87),new Point(168,76),new Point(214,95),new Point(265,95),new Point(380,75),new Point(460,44),new Point(460,95),new Point(0,95)});
    }
    g.DrawImage(mark,195,45,70,70);
    using(var font=new Font("Segoe UI",24,FontStyle.Bold,GraphicsUnit.Pixel))
    using(var small=new Font("Segoe UI",14,FontStyle.Regular,GraphicsUnit.Pixel))
    using(var fg=new SolidBrush(Color.FromArgb(33,65,55)))
    using(var soft=new SolidBrush(Color.FromArgb(99,106,89)))
    using(var rail=new Pen(Color.FromArgb(219,220,205),5))
    using(var fill=new Pen(Color.FromArgb(54,99,82),5))
    using(var fmt=new StringFormat{Alignment=StringAlignment.Center}){
        g.DrawString("Fuzzle",font,fg,230,122,fmt);
        g.DrawString("2.1",small,soft,230,158,fmt);
        rail.StartCap=rail.EndCap=fill.StartCap=fill.EndCap=System.Drawing.Drawing2D.LineCap.Round;
        g.DrawLine(rail,45,208,415,208);g.DrawLine(fill,45,208,45+370*phase,208);
        g.DrawString(status,small,soft,230,228,fmt);
    }
 }
}
class Shell:Form {
 StudioIntro intro;
 async Task StartStudio(){
   await Task.Run(()=>{
      string path=Path.Combine(app,"components.json");
      if(!File.Exists(path))return;
      var files=new JavaScriptSerializer{MaxJsonLength=16777216}.Deserialize<Dictionary<string,object[]>>(File.ReadAllText(path));
      foreach(string f in new[]{"api/service.py","api/timeline.py","web/index.html","Sounds/index.json"}){
         if(!files.ContainsKey(f)||Hash(Path.Combine(app,f))!=(string)files[f][1])throw new Exception("A studio component has changed. Use Fuzzle Setup to repair it.");
      }
   });
   if(IsDisposed||closing)return;
   intro.Stage(.62f,"Opening your local library…");
   await LaunchService();
   if(!IsDisposed&&!closing)intro.Stage(.91f,"Preparing the editor…");
 }

 static string app=Path.GetDirectoryName(Application.ExecutablePath);
 string home=Directory.GetParent(app).FullName;
 string[] flags;
 string package,baseUrl,token,evidence;
 bool setup,running,cancel,closing,paused;
 Process service;
 WebView2 web=new WebView2();
 JavaScriptSerializer json=new JavaScriptSerializer(){MaxJsonLength=16777216};
 Stopwatch clock=new Stopwatch();
 string arg(string name){int n=Array.IndexOf(flags,name);return n>=0&&n+1<flags.Length?flags[n+1]:null;}
 const string uninstall=@"Software\Microsoft\Windows\CurrentVersion\Uninstall\FuzzleClips";
 [DllImport("user32.dll")]static extern bool SetProcessDpiAwarenessContext(IntPtr value);
 [DllImport("shell32.dll")]static extern int SetCurrentProcessExplicitAppUserModelID([MarshalAs(UnmanagedType.LPWStr)]string id);
 [STAThread]static int Main(string[] args){
    SetProcessDpiAwarenessContext(new IntPtr(-4));Application.EnableVisualStyles();
    SetCurrentProcessExplicitAppUserModelID(args.Contains("--setup")?"FuzzleClips.Setup":"FuzzleClips.Studio");
    try{
        if(args.Contains("--remove")){RemoveCopy();return 0;}
        if(args.Contains("--finish-remove")){RemoveFiles(args[Array.IndexOf(args,"--finish-remove")+1]);return 0;}
        bool got;
        using(var m=new Mutex(true,"Local\\FuzzleClips"+(args.Contains("--setup")?"Setup":"Studio"+BitConverter.ToString(SHA256.Create().ComputeHash(Encoding.UTF8.GetBytes(app.ToUpperInvariant()))).Substring(0,23)),out got)){
            if(!got){MessageBox.Show("An instance is already running. Check your taskbar.","FuzzleClips");return 0;}
            Application.Run(new Shell(args));
        }
        return Environment.ExitCode;
    }catch(Exception ex){MessageBox.Show(ex.Message,"FuzzleClips");return 1;}
 }
 static string[] dependencies={"FuzzleClips.exe","WebView2Loader.dll","Microsoft.Web.WebView2.Core.dll","Microsoft.Web.WebView2.WinForms.dll"};
 static void RemoveCopy(){
    if(MessageBox.Show("Remove FuzzleClips? Your projects, settings, backups and exports will be kept.","FuzzleClips",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
    string temp=Path.Combine(Path.GetTempPath(),"FuzzleRemove-"+Guid.NewGuid().ToString("N"));
    Directory.CreateDirectory(temp);
    foreach(string f in dependencies)File.Copy(Path.Combine(app,f),Path.Combine(temp,f));
    Process.Start(Path.Combine(temp,"FuzzleClips.exe"),"--finish-remove \""+app+"\"");
 }
 static void RemoveFiles(string dir){
    Thread.Sleep(1100);
    var reg=Registry.CurrentUser.OpenSubKey(uninstall);
    if(reg==null || (string)reg.GetValue("InstallLocation")!=Path.GetDirectoryName(dir)||Path.GetFileName(dir)!="App")throw new Exception("Choose the registered installation.");
    reg.Close();
    var manifest=Path.Combine(dir,"components.json");
    var files=new JavaScriptSerializer(){MaxJsonLength=16777216}.Deserialize<Dictionary<string,object[]>>(File.ReadAllText(manifest));
    foreach(var kv in files){
      string target=Inside(dir,kv.Key);
      if(File.Exists(target)&&Hash(target)==(string)kv.Value[1])File.Delete(target);
    }
    File.Delete(manifest);
    foreach(string d in Directory.EnumerateDirectories(dir,"*",SearchOption.AllDirectories).OrderByDescending(x=>x.Length)){
       if(!Directory.EnumerateFileSystemEntries(d).Any())Directory.Delete(d);
    }
    if(!Directory.EnumerateFileSystemEntries(dir).Any())Directory.Delete(dir);
    foreach(var x in new[]{Environment.SpecialFolder.DesktopDirectory,Environment.SpecialFolder.Programs}){
      var link=Path.Combine(Environment.GetFolderPath(x),"Fuzzle.lnk");
      if(File.Exists(link)){
        dynamic w=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        if(w.CreateShortcut(link).TargetPath==Path.Combine(dir,"FuzzleClips.exe"))File.Delete(link);
      }
    }
    Registry.CurrentUser.DeleteSubKey(uninstall,false);
    MessageBox.Show("FuzzleClips was removed. Local projects and backups are still in your library.","FuzzleClips");
 }
 static string Inside(string dir,string relative){
    string f=Path.GetFullPath(Path.Combine(dir,relative));
    if(!f.StartsWith(Path.GetFullPath(dir)+"\\",StringComparison.OrdinalIgnoreCase))throw new Exception("Unexpected component path.");
    for(string x=f;x!=null;x=Path.GetDirectoryName(x)){
        if((File.Exists(x)||Directory.Exists(x))&&(File.GetAttributes(x)&FileAttributes.ReparsePoint)!=0)throw new Exception("Choose a folder without links or junctions.");
    }
    return f;
 }
 void ResizePanel(string page){
   var rect=(Visible?Screen.FromControl(this):Screen.FromPoint(Cursor.Position)).WorkingArea;
   float dpi=DeviceDpi/96f;
   if(!Visible)using(var g=CreateGraphics())dpi=g.DpiX/96;
   int w=page=="studio"?1280:page=="expand"?652:page=="choose"?500:460;
   int h=page=="studio"?838:page=="expand"?515:page=="choose"?370:310;
   ClientSize=new Size((int)(w*dpi),(int)(h*dpi));
   Size=new Size(Math.Min(Width,rect.Width),Math.Min(Height,rect.Height));
   Location=new Point(rect.Left+(rect.Width-Width)/2,rect.Top+(rect.Height-Height)/2);
 }
 public Shell(string[] args){
   flags=args;package=arg("--setup");setup=package!=null;evidence=arg("--capture");
   if(setup)home=arg("--destination")??(string)Registry.GetValue(@"HKEY_CURRENT_USER\"+uninstall,"InstallLocation",null)??(Directory.Exists(@"D:\")?@"D:\VideoProduction\FuzzleClips":"");
   if(evidence!=null)Directory.CreateDirectory(evidence);
   if(!setup&&Directory.Exists(home))Directory.CreateDirectory(Path.Combine(home,"Cache"));
   Text=setup?"Fuzzle Setup":"Fuzzle";Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
   BackColor=Color.FromArgb(243,239,229);
   StartPosition=FormStartPosition.Manual;
   MinimumSize=new Size(385,300);
   ResizePanel(setup?"choose":"splash");
   var label=new Label{Text="Fuzzle\r\n\r\nOpening your studio…",Font=new Font("Segoe UI",14),TextAlign=ContentAlignment.MiddleCenter,Dock=DockStyle.Fill};
   Controls.Add(label);web.Dock=DockStyle.Fill;web.Visible=false;web.DefaultBackgroundColor=BackColor;Controls.Add(web);web.BringToFront();if(!setup){intro=new StudioIntro();Controls.Add(intro);intro.BringToFront();}
   Shown+=async delegate{
     try{await Open();}
     catch(Exception ex){Fail(ex);}
   };
   FormClosing+=async (o,e)=>{
     if(running){cancel=true;e.Cancel=true;return;}
     if(service!=null&&!closing){
        e.Cancel=true;
        if(await HasJobs()&&MessageBox.Show("Processing is active. Close and resume unfinished stages on next launch?","FuzzleClips",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
        closing=true;await Shutdown();Close();
     }
   };
 }
 void Fail(Exception ex){Environment.ExitCode=1;if(evidence!=null)File.WriteAllText(Path.Combine(evidence,"failure.txt"),ex.ToString());else MessageBox.Show(ex.Message,"FuzzleClips");Close();}
 WebClient Client(){var c=new WebClient();c.Headers["X-Studio"]=token;c.Headers["Content-Type"]="application/json";c.Proxy=null;return c;}
 async Task<bool> HasJobs(){try{using(var c=Client()){string s=await c.DownloadStringTaskAsync(baseUrl+"/api/state");return s.Contains("\"state\":\"working\"")||s.Contains("\"state\":\"queued\"");}}catch{return false;}}
 async Task Shutdown(){
    try{using(var c=Client())await c.UploadStringTaskAsync(baseUrl+"/api/shutdown","{}");}catch{}
    await Task.Run(()=>{try{if(!service.WaitForExit(7000))service.Kill();}catch{}});
 }
 async Task LaunchService(){
   var tcp=new TcpListener(IPAddress.Loopback,0);tcp.Start();string port=((IPEndPoint)tcp.LocalEndpoint).Port.ToString();tcp.Stop();
   baseUrl="http://127.0.0.1:"+port;token=Guid.NewGuid().ToString("N")+Guid.NewGuid().ToString("N");
   var p=new ProcessStartInfo(Path.Combine(app,@"runtime\python.exe"),@"-B api\service.py"){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=app,RedirectStandardError=true};
   p.EnvironmentVariables["FUZZLE_PORT"]=port;p.EnvironmentVariables["FUZZLE_KEY"]=token;p.EnvironmentVariables["FUZZLE_HOME"]=home;
   Directory.CreateDirectory(Path.Combine(home,"Reports"));
   service=Process.Start(p);service.ErrorDataReceived+=(o,e)=>{try{if(e.Data!=null)File.AppendAllText(Path.Combine(home,"Reports","startup.log"),e.Data+"\r\n");}catch{}};service.BeginErrorReadLine();
   for(int i=0;i<240;i++){
    if(service.HasExited)break;
    try{using(var c=Client()){await c.DownloadStringTaskAsync(baseUrl+"/api/state");return;}}catch{}
    await Task.Delay(300);
   }
   throw new Exception("The local library could not start. Reconnect its drive and check Reports\\startup.log. Rerun Setup to repair components.");
 }
 async Task Open(){
    clock.Start();
    Task ready=setup?Task.FromResult(0):StartStudio();
    string cache=setup?Path.Combine(app,"Browser"):Path.Combine(home,"Cache","WebView");
    var env=await CoreWebView2Environment.CreateAsync(null,cache);
    web.Visible=true;
    if(intro!=null)intro.BringToFront();
    await web.EnsureCoreWebView2Async(env);
    var core=web.CoreWebView2;
    core.Settings.AreDevToolsEnabled=false;core.Settings.AreDefaultContextMenusEnabled=false;core.Settings.IsStatusBarEnabled=false;
    core.NewWindowRequested+=(o,e)=>{e.Handled=true;if(new[]{"https://www.supoclip.com/","https://github.com/FujiwaraChoki/supoclip","https://ai.google.dev/gemini-api/docs/pricing","https://kilo.ai/terms","https://kilo.ai/docs/gateway/usage-and-billing"}.Contains(e.Uri))Process.Start(e.Uri);};
    core.NavigationStarting+=(o,e)=>{
      if(evidence!=null)File.AppendAllText(Path.Combine(evidence,"events.txt"),"Navigation "+e.Uri.Split(':')[0]+"\n");
      if(setup){if(e.Uri!="about:blank"&&!e.Uri.StartsWith("data:text/html"))e.Cancel=true;}
      else if(!e.Uri.StartsWith(baseUrl+"/"))e.Cancel=true;
    };
    core.WebMessageReceived+=Message;
    core.NavigationCompleted+=async(o,e)=>{
       if(evidence!=null)File.AppendAllText(Path.Combine(evidence,"events.txt"),"Navigation completed "+e.WebErrorStatus+"\n");
       if(!e.IsSuccess)return;
       if(intro!=null){
          intro.Stage(1,"Opening Fuzzle…");
          await Task.Delay(175);
          if(IsDisposed||closing)return;
          intro.Dispose();intro=null;
       }
       web.Visible=true;web.Focus();
       if(setup){
          Send(new{op="init",home=home,upgrade=File.Exists(Path.Combine(home,".fuzzleclips")),legacy=Directory.Exists(@"D:\VideoProduction\SupoClip"),automatic=flags.Contains("--install"),night=flags.Contains("--midnight"),name=Environment.UserName});
          await Scan();
       }else {ResizePanel("studio"); if(evidence!=null){
          await Task.Delay(1200);
          await Capture("installed");
          File.WriteAllText(Path.Combine(evidence,"startup-ms.txt"),clock.ElapsedMilliseconds.ToString());}
       }
    };
    if(setup){
      using(var sr=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("setup.html")))core.NavigateToString(sr.ReadToEnd());
    }else{
      if(evidence!=null&&intro!=null&&intro.Width>0&&intro.Height>0){
         using(var screenshot=new Bitmap(intro.Width,intro.Height)){
            intro.DrawToBitmap(screenshot,intro.ClientRectangle);
            screenshot.Save(Path.Combine(evidence,"intro.png"),System.Drawing.Imaging.ImageFormat.Png);
         }
      }
      await ready;if(!closing&&!IsDisposed)core.Navigate(baseUrl+"/#"+token);
    }
 }
 new async Task Capture(string name){
   if(evidence==null||!System.Text.RegularExpressions.Regex.IsMatch(name,@"^[a-z0-9-]+$"))return;
   using(var f=File.Create(Path.Combine(evidence,name+".png")))await web.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,f);
 }
 async Task Scan(){
    var result=await Task.Run(()=>{
      var vols=DriveInfo.GetDrives().Where(v=>v.IsReady&&(v.DriveType==DriveType.Fixed||v.DriveType==DriveType.Removable)).Select(v=>new{drive=v.Name,label=v.VolumeLabel,free=v.AvailableFreeSpace,total=v.TotalSize}).ToArray();
      string gpu="",cpu=Environment.GetEnvironmentVariable("PROCESSOR_IDENTIFIER");
      try{cpu=Registry.LocalMachine.OpenSubKey(@"HARDWARE\DESCRIPTION\System\CentralProcessor\0").GetValue("ProcessorNameString").ToString().Trim();}catch{}
      try{gpu=Exec("nvidia-smi.exe","--query-gpu=name,memory.total,memory.free,temperature.gpu,driver_version --format=csv,noheader,nounits").Trim();}catch{}
      string drives="[]";
      try{drives=Exec("powershell.exe","-NoProfile -NonInteractive -Command \"$all=Get-PhysicalDisk; @(Get-Partition | Where-Object {$_.DriveLetter -match '[A-Z]'} | ForEach-Object {$n=$_.DiskNumber;[pscustomobject]@{drive=[string]$_.DriveLetter;disk=$n;type=[string]($all | Where-Object DeviceId -eq $n).MediaType}})|ConvertTo-Json -Compress\"");}catch{}
      var ram=new Microsoft.VisualBasic.Devices.ComputerInfo();
      bool magnitude=File.Exists(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),@"Programs\Magnitude CLI\magnitude.exe"));
      bool kilo=true;
      return new{op="hardware",kilo=kilo,magnitude=magnitude,cpu=cpu,gpu=gpu,ram=ram.TotalPhysicalMemory,available=ram.AvailablePhysicalMemory,threads=Environment.ProcessorCount,vols=vols,disks=drives};
    });
    Send(result);
 }
 static string Exec(string file,string args){
   using(var p=Process.Start(new ProcessStartInfo(file,args){UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true})){
     if(!p.WaitForExit(90000)){p.Kill();throw new Exception("Component timed out.");}
     if(p.ExitCode!=0)throw new Exception("Component check failed. "+Path.GetFileName(file));
     return p.StandardOutput.ReadToEnd();
   }
 }
 void Send(object x){if(!IsDisposed&&web.CoreWebView2!=null)web.CoreWebView2.PostWebMessageAsJson(json.Serialize(x));}
 async void Message(object sender,CoreWebView2WebMessageReceivedEventArgs e){
   try{
    if(!setup&&!e.Source.StartsWith(baseUrl+"/"))return;
    string msg=e.TryGetWebMessageAsString();
    if(msg=="files"||msg=="sound"||msg=="music"||msg=="layer"||msg=="voice"||msg=="broll"||msg=="relink"){
       using(var d=new OpenFileDialog{Multiselect=msg=="files",CheckFileExists=true,Title=msg=="files"?"Choose video from PC":"Select file",Filter=msg=="layer"?"Video or image|*.jpg;*.jpeg;*.png;*.webp;*.mp4;*.m4v;*.mov;*.mkv;*.avi;*.webm":(msg=="sound"||msg=="music")?"Audio or video with audio|*.mp3;*.wav;*.m4a;*.aac;*.ogg;*.flac;*.mp4;*.m4v;*.mkv;*.mov;*.webm":msg=="voice"?"Audio|*.wav;*.mp3;*.m4a;*.aac;*.ogg;*.flac":"Video files|*.mp4;*.mov;*.mkv;*.webm;*.avi;*.m4v;*.ts;*.mts;*.m2ts;*.flv;*.wmv|All files|*.*"}){
         if(d.ShowDialog(this)==DialogResult.OK)Send(new{op=msg,paths=d.FileNames});
       }
    }else if(msg=="drop"||msg=="drop-sound"||msg=="drop-layer"||msg=="drop-music"){Send(new{op=msg=="drop"?"files":msg.Substring(5),paths=e.AdditionalObjects.OfType<CoreWebView2File>().Select(f=>f.Path).ToArray()});}
    else if(msg=="assistant"||msg=="primary"){
       using(var d=new FolderBrowserDialog{Description=msg=="primary"?"Choose a primary library folder":"Choose a temporary assistant folder",ShowNewFolderButton=true}){
         if(d.ShowDialog(this)==DialogResult.OK)Send(new{op=msg,paths=new[]{d.SelectedPath}});
       }
    }else if(msg=="kilo-desktop"&&!setup){
       string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"KiloDesktop");
       string client=Path.Combine(root,"kilo-desktop.exe");
       if(!File.Exists(client)&&Directory.Exists(root))
          client=Directory.GetDirectories(root,"app-*").OrderByDescending(v=>v).Select(v=>Path.Combine(v,"kilo-desktop.exe")).FirstOrDefault(File.Exists);
       if(!File.Exists(client)){MessageBox.Show("Install Kilo Desktop for the interactive workspace. The bundled CLI works from Models.","Fuzzle");return;}
       Process.Start(new ProcessStartInfo(client){UseShellExecute=true});
    }else if(msg=="kilo-login"&&!setup){
       var cli=Path.Combine(app,@"Kilo\kilo.exe");
       Process.Start(new ProcessStartInfo(cli,"auth login --pure"){UseShellExecute=true,WorkingDirectory=Path.Combine(home,"Cache")});
    }else if(msg=="notices"&&!setup)Process.Start(Path.Combine(app,"Notices.html"));
    else if(setup){
      if(msg.StartsWith("size:"))ResizePanel(msg.Substring(5));
      if(msg=="rescan")await Scan();
      if(msg=="cancel")cancel=true;
      if(msg=="pause")paused=!paused;
      if(msg=="library")Process.Start(Path.Combine(home,"Library"));
      if(msg=="launch"){Process.Start(Path.Combine(home,@"App\FuzzleClips.exe"));Close();}
      if(msg=="close")Close();
      if(msg.StartsWith("snap:")){await Capture(msg.Substring(5));if(msg=="snap:setup-5" && flags.Contains("--exit-on-success"))Close();}
      if(msg.StartsWith("install:")&&!running){
        var choices=json.Deserialize<Dictionary<string,object>>(msg.Substring(8));
        home=(string)choices["home"];cancel=paused=false;running=true;
        try{
          await Task.Run(()=>Install(choices));
          Send(new{op="done"});
        }catch(Exception ex){
          if(evidence!=null)File.WriteAllText(Path.Combine(evidence,"install-error.txt"),ex.ToString());
          Send(new{op="failed",reason=ex.Message});Environment.ExitCode=1;
        }finally{running=false;}
      }
    }
   }catch(Exception ex){Fail(ex);}
 }
 static string Hash(string target){using(var h=SHA256.Create())using(var f=File.OpenRead(target))return BitConverter.ToString(h.ComputeHash(f)).Replace("-","").ToLowerInvariant();}
 static void MoveFolder(string from,string to){
   for(int i=0;;i++){
     try{Directory.Move(from,to);return;}
     catch(IOException){if(i>=32)throw;Thread.Sleep(400);}
     catch(UnauthorizedAccessException){if(i>=32)throw;Thread.Sleep(400);}
   }
 }
 void Install(Dictionary<string,object> s){
   if(!System.Text.RegularExpressions.Regex.IsMatch(home,@"^[A-Za-z]:\\")||home.Length>110)throw new Exception("Choose a shorter absolute local folder.");
   home=Path.GetFullPath(home).TrimEnd('\\');
   if(home.Length<4||home.StartsWith(@"D:\VideoProduction\SupoClip",StringComparison.OrdinalIgnoreCase))throw new Exception("Choose a separate FuzzleClips directory.");
   var drive=new DriveInfo(Path.GetPathRoot(home));
   if(!drive.IsReady||drive.AvailableFreeSpace<2200000000L)throw new Exception("Allow 2.2 GB free before setup.");
   string target=Inside(home,"App");
   string scratch=s["assistant"] as string;
   if(!String.IsNullOrEmpty(scratch)&&(string)s["mode"]!="Off"){
      string path=Inside(scratch,"FuzzleClips-Scratch");
      DriveInfo sd=new DriveInfo(Path.GetPathRoot(path));
      double cap=Convert.ToDouble(s["cap"]),reserve=Convert.ToDouble(s["reserve"]);
      if(!sd.IsReady||cap<=0||reserve<0||sd.AvailableFreeSpace<(cap+reserve)*1073741824)throw new Exception("Assistant budget cannot fit. Lower its cap or select Off.");
   }
   if(Directory.Exists(home)&&Directory.EnumerateFileSystemEntries(home).Any()&&!File.Exists(Path.Combine(home,".fuzzleclips")))throw new Exception("Select an empty folder or an existing FuzzleClips installation.");
   string staging=Inside(home,".install-"+Guid.NewGuid().ToString("N"));
   Directory.CreateDirectory(home);
   if(!File.Exists(Path.Combine(home,".fuzzleclips")))File.WriteAllText(Path.Combine(home,".fuzzleclips"),"Pending FuzzleClips setup");
   Directory.CreateDirectory(staging);
   string backup=Inside(home,@"Backups\App-"+DateTime.Now.ToString("yyyyMMdd-HHmmss"));
   bool previous=false;
   try{
     using(var archive=ZipFile.OpenRead(package)){
      Dictionary<string,object[]> expected;
      using(var sr=new StreamReader(archive.GetEntry("components.json").Open()))expected=json.Deserialize<Dictionary<string,object[]>>(sr.ReadToEnd());
      long total=expected.Values.Sum(v=>Convert.ToInt64(v[0]))+archive.GetEntry("components.json").Length,done=0;var timer=Stopwatch.StartNew();long tick=-500;
      if(archive.GetEntry("reused.json")!=null){
        string[] keys;
        using(var sr=new StreamReader(archive.GetEntry("reused.json").Open()))keys=json.Deserialize<string[]>(sr.ReadToEnd());
        foreach(string name in keys){
          if(cancel)throw new Exception("Installation cancelled.");
          while(paused&&!cancel)Thread.Sleep(120);
          var src=Inside(target,name);var dest=Inside(staging,name);
          if(!File.Exists(src))throw new Exception("Use the full Fuzzle installer. A required RC component is missing.");
          Directory.CreateDirectory(Path.GetDirectoryName(dest));
          using(var input=File.OpenRead(src))using(var output=File.Create(dest))using(var hash=SHA256.Create()){
            byte[] buf=new byte[131072];int n;
            while((n=input.Read(buf,0,buf.Length))>0){
              if(cancel)throw new Exception("Installation cancelled.");
              while(paused&&!cancel)Thread.Sleep(120);
              hash.TransformBlock(buf,0,n,null,0);output.Write(buf,0,n);done+=n;
              if(timer.ElapsedMilliseconds-tick>175){
                tick=timer.ElapsedMilliseconds;
                var progress=new{op="progress",bytes=done,total=total,component="Reusing installed components",speed=(long)(done/(.001+timer.Elapsed.TotalSeconds))};
                BeginInvoke((Action)(()=>Send(progress)));
              }
            }
            hash.TransformFinalBlock(new byte[0],0,0);
            if((string)expected[name][1]!=BitConverter.ToString(hash.Hash).Replace("-","").ToLowerInvariant())throw new Exception("This RC differs. Use the full installer for repair.");
          }
        }
      }
      foreach(var entry in archive.Entries){
        if(entry.FullName=="reused.json")continue;
        while(paused&&!cancel)Thread.Sleep(180);
        if(cancel)throw new Exception("Installation cancelled. Your library is unchanged.");
        var path=Inside(staging,entry.FullName);
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        using(var input=entry.Open())using(var dest=File.Create(path))using(var hash=SHA256.Create()){
           byte[] buf=new byte[entry.Length>65536?131072:16384];int n;
           while((n=input.Read(buf,0,buf.Length))>0){
             while(paused&&!cancel)Thread.Sleep(150);
             if(cancel)throw new Exception("Installation cancelled. Your library is unchanged.");
             dest.Write(buf,0,n);hash.TransformBlock(buf,0,n,null,0);done+=n;
             if(timer.ElapsedMilliseconds-tick>160){
               tick=timer.ElapsedMilliseconds;
               var progress=new{op="progress",bytes=done,total=total,component=entry.FullName.Split('/')[0],speed=(long)(done/(.001+timer.Elapsed.TotalSeconds))};
               BeginInvoke((Action)(()=>Send(progress)));
             }
           }
           hash.TransformFinalBlock(new byte[0],0,0);
           if(entry.FullName!="components.json"&&(string)expected[entry.FullName][1]!=BitConverter.ToString(hash.Hash).Replace("-","").ToLowerInvariant())throw new Exception("Integrity check failed. Download a fresh installer.");
        }
      }
      if(expected.Keys.Any(x=>!File.Exists(Inside(staging,x))))throw new Exception("A required file is missing.");
     }
     BeginInvoke((Action)(()=>Send(new{op="checking"})));
     Exec(Path.Combine(staging,@"runtime\python.exe"),"-B -c \"import cv2,fastapi,uvicorn,psutil,faster_whisper,yt_dlp,sqlite3;assert hasattr(cv2,'CascadeClassifier')\"");
     Exec(Path.Combine(staging,@"Kilo\kilo.exe"),"--version");
     Exec(Path.Combine(staging,@"Inference\llama-server.exe"),"--version");
     Exec(Path.Combine(staging,@"bin\ffmpeg.exe"),"-version");Exec(Path.Combine(staging,@"bin\ffprobe.exe"),"-version");
     if(cancel)throw new Exception("Installation cancelled.");
     Directory.CreateDirectory(Path.Combine(home,"Backups"));
     if(Directory.Exists(target)){
        foreach(var old in Process.GetProcessesByName("FuzzleClips")){
           try{
             if(old.Id==Process.GetCurrentProcess().Id||!String.Equals(old.MainModule.FileName,Path.Combine(target,"FuzzleClips.exe"),StringComparison.OrdinalIgnoreCase))continue;
             if(!old.CloseMainWindow()||!old.WaitForExit(35000))throw new Exception("Close Fuzzle after saving, then retry.");
           }catch(InvalidOperationException){}
        }
        MoveFolder(target,backup);previous=true;
     }
     MoveFolder(staging,target);
     File.WriteAllText(Path.Combine(home,".fuzzleclips"),"FuzzleClips 2.1.0");
     foreach(string d in new[]{"Library","Models","Reports","Exports","Cache"})Directory.CreateDirectory(Path.Combine(home,d));
     if(!File.Exists(Path.Combine(home,"setup.json"))){
          var initial=new Dictionary<string,object>(s);initial["model"]="";initial["engine"]="Signals";
          File.WriteAllText(Path.Combine(home,"setup.json"),json.Serialize(initial));
     }
     if(s.ContainsKey("selected")&&(string)s["selected"]!="Keep")File.WriteAllText(Path.Combine(home,"pending-provider.json"),json.Serialize(s));
     if(!flags.Contains("--isolated")){
       string exe=Path.Combine(target,"FuzzleClips.exe");
       dynamic w=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
       foreach(var folder in new[]{Environment.SpecialFolder.DesktopDirectory,Environment.SpecialFolder.Programs}){
         if(folder==Environment.SpecialFolder.DesktopDirectory&&!(bool)s["desktop"])continue;
         dynamic link=w.CreateShortcut(Path.Combine(Environment.GetFolderPath(folder),"Fuzzle.lnk"));
         link.TargetPath=exe;link.IconLocation=exe+",0";link.WorkingDirectory=target;link.Save();
         string old=Path.Combine(Environment.GetFolderPath(folder),"FuzzleClips.lnk");
         if(File.Exists(old)&&w.CreateShortcut(old).TargetPath==exe)File.Delete(old);
       }
       using(var reg=Registry.CurrentUser.CreateSubKey(uninstall)){
        reg.SetValue("DisplayName","Fuzzle");reg.SetValue("DisplayVersion","2.1.0");reg.SetValue("InstallLocation",home);reg.SetValue("DisplayIcon",exe);reg.SetValue("UninstallString","\""+exe+"\" --remove");
       }
     }
     Environment.ExitCode=0;
   }catch{
     if(previous&&!Directory.Exists(target))MoveFolder(backup,target);
     throw;
   }finally{
     if(Directory.Exists(staging)){
        try{Directory.Delete(staging,true);}catch(IOException){}catch(UnauthorizedAccessException){}
     }
   }
 }
}
