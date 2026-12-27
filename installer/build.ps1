$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
& python "$PSScriptRoot\build-payload.py"
if($LASTEXITCODE -ne 0){throw 'payload build failed'}
$out=Join-Path $root 'dist'
New-Item -ItemType Directory -Path $out -Force|Out-Null
$csc="$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$frame=Split-Path $csc
$app=Join-Path $root 'payload\app'
$exe=Join-Path $out 'SoftViet-Studio-Setup-2.5.2.exe'
& $csc /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 /langversion:5 "/out:$exe" "/win32icon:$app\studio-assets\softviet.ico" "/resource:$PSScriptRoot\payload.zip,payload.zip" "/resource:$app\studio-assets\softviet.ico,icon.ico" "/resource:$app\studio-assets\softviet-logo.png,logo.png" /reference:System.Core.dll /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Management.dll /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll /reference:System.Net.Http.dll /reference:Microsoft.CSharp.dll /reference:System.Web.Extensions.dll "$PSScriptRoot\Setup.cs" "$PSScriptRoot\InstallTransaction.cs" "$PSScriptRoot\InstallerTransactionTests.cs" "$PSScriptRoot\VersionCleanup.cs"
if($LASTEXITCODE -ne 0){throw "C# compile error $LASTEXITCODE"}
& python "$PSScriptRoot\build-payload.py" --windows-release
if($LASTEXITCODE -ne 0){throw 'Windows ZIP build failed'}
Get-Item $exe,(Join-Path $out 'SoftViet-Studio-2.5.2.zip')|Select-Object FullName,Length
Get-FileHash -Algorithm SHA256 -LiteralPath $exe,(Join-Path $out 'SoftViet-Studio-2.5.2.zip')
