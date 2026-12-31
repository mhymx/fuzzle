$ErrorActionPreference='Stop'
Set-Location (Resolve-Path "$PSScriptRoot\..\..")
$studio=(Resolve-Path source/studio).Path
$icon="$studio\assets\FuzzleClips.ico"
$csc="$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$svg=Get-Content "$studio\assets\mark.svg" -Raw
(Get-Content -Raw "$studio\win\setup.html").Replace('LOGO',$svg) | Set-Content setup.html -Encoding utf8
$opts=@('/nologo','/optimize+','/target:winexe','/platform:x64',"/win32icon:$icon",'/r:System.Windows.Forms.dll','/r:System.Drawing.dll','/r:System.dll','/r:System.Core.dll','/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/r:System.Web.Extensions.dll','/r:Microsoft.VisualBasic.dll','/r:Microsoft.CSharp.dll')
$libs=@("Microsoft.Web.WebView2.Core.dll","Microsoft.Web.WebView2.WinForms.dll")
$refs=$libs | ForEach-Object {"/r:kit\$_"}
& $csc @opts @refs /resource:setup.html,setup.html "/resource:$studio\assets\mark128.png,FuzzleMark" /out:kit\FuzzleClips.exe "$studio\win\Shell.cs"
if ($LASTEXITCODE){exit 1}
$res=($libs+@("FuzzleClips.exe","WebView2Loader.dll")) | ForEach-Object {"/resource:kit\$_,$_"}
& $csc @opts @res /out:setup.exe "$studio\win\Boot.cs"
if ($LASTEXITCODE){exit 1}
Get-Item setup.exe,kit\FuzzleClips.exe | Select-Object Name,Length
