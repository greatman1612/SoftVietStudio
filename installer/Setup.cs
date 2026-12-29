using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Management;
using System.Net;
using System.Net.Http;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;
using System.Web.Script.Serialization;
[assembly: AssemblyTitle("Soft Việt Studio 2.6.4 Setup")]
[assembly: AssemblyDescription("Soft Viet Digital - Vietnamese and English offline TTS installer")]
[assembly: AssemblyCompany("Soft Việt Digital")]
[assembly: AssemblyProduct("Soft Việt Studio 2.6.4 Multilingual - Soft Việt Digital")]
[assembly: AssemblyCopyright("Giao diện Soft Việt Digital; VieNeu-TTS: Phạm Nguyễn Ngọc Bảo; Kokoro-82M: hexgrad; sherpa-onnx (Apache-2.0)")]
[assembly: AssemblyFileVersion("2.6.4.0")]
[assembly: AssemblyVersion("2.6.4.0")]
namespace SoftVietSetup{
static class Program{
 internal const string Marker="SoftVietDigital.VieNeuStudio";
 internal const long GiB=1073741824L;
 internal const string PyUrl="https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.zip";
 internal const string PyHash="b26ca4b4ee51e157836049934d2b8eabd55939be296f3130254251b6df96ec2f";
 internal const string PipUrl="pip @ https://files.pythonhosted.org/packages/3f/06/3e4420302363fbb71be3c7f35ce042f54bfca330e3e66b3a2e3c4cca579f/pip-26.2.2-py3-none-any.whl#sha256=fd7f4dfa8190e014013b9f08f3e973f4e4c26ffd179a204895533a7254813a70";
 internal static readonly string[] Files={"HUONG-DAN.txt","vieneu_studio.py","vieneu_studio_core.py","vieneu_long_file.py","vieneu_update.py","vieneu_voice_library.py","vieneu_studio_backend.py","vieneu_studio_ui_common.py","vieneu_studio_ui_layout.py","vieneu_studio_ui_catalog.py","vieneu_studio_ui_history.py","vieneu_studio_ui_synthesis.py","requirements-cpu.lock.txt","requirements-gpu.lock.txt","vieneu-model-lock.json","kokoro_engine.py","licenses/Kokoro-LICENSE.txt","licenses/Sherpa-ONNX-LICENSE.txt","licenses/Kokoro-NOTICE.txt","licenses/SoftViet-COPYRIGHT.txt","licenses/VieNeu-LICENSE.txt","licenses/VieNeu-NOTICE.txt","studio-assets/softviet-logo.png","studio-assets/donate-qr.jpg","studio-assets/softviet.ico"};
 [STAThread] static int Main(string[] a){
  ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
  if(a.Length==2&&a[0]=="--self-test"){
   try{string p=Path.GetFullPath(a[1]);if(Directory.Exists(p)&&Directory.EnumerateFileSystemEntries(p).Any())return 2;Directory.CreateDirectory(p);Extract(Path.Combine(p,"app"));var h=Hardware.Get();File.WriteAllText(Path.Combine(p,"self-test.txt"),"PASS\nOS: "+h.Os+"\nCPU: "+h.Cpu+"\nRAM GiB: "+h.Ram+"\nGPU: "+h.Gpu+"\nGPU eligible: "+h.GpuOK+"\nPython: "+(FindPython(p)??"not installed")+"\nFiles:\n"+String.Join("\n",Files));return 0;}catch(Exception ex){try{File.WriteAllText(Path.Combine(a[1],"self-test-error.txt"),ex.ToString());}catch{}return 3;}
  }
  if(a.Length==3&&a[0]=="--runtime-self-test")return RuntimeSelfTest(a[1],a[2]);
  if(a.Length==2&&a[0]=="--transaction-self-test")return Task.Run(()=>InstallerTransactionTests.Run(a[1])).GetAwaiter().GetResult();
  bool first;using(var m=new Mutex(true,"Local\\SoftVietVieNeuSetup",out first)){if(!first){MessageBox.Show("Bộ cài đang mở.");return 1;}Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);Application.Run(new Installer());}return 0;
 }
 internal static string Quote(string s){var b=new StringBuilder("\"");int n=0;foreach(char c in s){if(c=='\\'){n++;continue;}if(c=='"'){b.Append('\\',n*2+1);b.Append(c);}else{b.Append('\\',n);b.Append(c);}n=0;}b.Append('\\',n*2);b.Append('"');return b.ToString();}
 internal static string Args(params string[] s){return String.Join(" ",s.Select(Quote).ToArray());}
 internal static ProcessStartInfo PSI(string exe,string args,string cwd){
  var p=new ProcessStartInfo(exe,args){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=cwd,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};
  foreach(string k in new[]{"PYTHONPATH","PYTHONHOME","PYTHONSTARTUP","TCL_LIBRARY","TK_LIBRARY","PIP_INDEX_URL","PIP_EXTRA_INDEX_URL","PIP_TRUSTED_HOST","PIP_FIND_LINKS","PIP_TARGET","PIP_PREFIX","PIP_USER","HF_TOKEN","HUGGING_FACE_HUB_TOKEN","HUGGINGFACEHUB_API_TOKEN","HF_ENDPOINT","HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE"})p.EnvironmentVariables.Remove(k);
  p.EnvironmentVariables["PIP_CONFIG_FILE"]="NUL";p.EnvironmentVariables["PIP_DISABLE_PIP_VERSION_CHECK"]="1";p.EnvironmentVariables["PYTHONUTF8"]="1";p.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";p.EnvironmentVariables["PYTHONNOUSERSITE"]="1";p.EnvironmentVariables["HF_ENDPOINT"]="https://huggingface.co";p.EnvironmentVariables["HF_HUB_DISABLE_TELEMETRY"]="1";p.EnvironmentVariables["HF_HUB_DISABLE_IMPLICIT_TOKEN"]="1";p.EnvironmentVariables["HF_HUB_DISABLE_XET"]="1";return p;
 }
 internal static string Capture(string exe,string args,string cwd,int ms=15000){try{using(var p=Process.Start(PSI(exe,args,cwd))){var o=p.StandardOutput.ReadToEndAsync();var e=p.StandardError.ReadToEndAsync();if(!p.WaitForExit(ms)){try{p.Kill();}catch{}return null;}Task.WaitAll(new Task[]{o,e},1500);return p.ExitCode==0&&o.IsCompleted?o.Result.Trim():null;}}catch{return null;}}
 internal static bool PythonOK(string p,string cwd,Action<string> log=null){
  if(!File.Exists(p)){if(log!=null)log("Python probe: missing executable: "+p);return false;}
  string code="import sys,struct,tkinter,venv,ensurepip,sysconfig; assert sys.version_info[:2] == (3,13); assert struct.calcsize('P')==8; assert not sysconfig.get_config_var('Py_GIL_DISABLED'); assert tkinter.Tcl().eval('info patchlevel'); assert ensurepip.version(); print('SV_PY_OK')";
  try{using(var proc=Process.Start(PSI(p,Args("-I","-B","-X","utf8","-c",code),cwd))){
   var o=proc.StandardOutput.ReadToEndAsync();var e=proc.StandardError.ReadToEndAsync();
   if(!proc.WaitForExit(60000)){try{proc.Kill();proc.WaitForExit(5000);}catch{}if(log!=null)log("Python probe timeout: "+p);return false;}
   Task.WaitAll(new Task[]{o,e},5000);string stdout=o.IsCompleted?o.Result.Trim():"",stderr=e.IsCompleted?e.Result.Trim():"";
   bool ok=proc.ExitCode==0&&stdout=="SV_PY_OK";
   if(log!=null)log("Python probe: "+p+" exit="+proc.ExitCode+" stdout="+stdout+" stderr="+stderr);return ok;
  }}catch(Exception ex){if(log!=null)log("Python probe could not start: "+p+" ("+ex.Message+")");return false;}
 }
 internal static string ExtractPythonRuntime(string archive,string dest,Action checkCancel,Action<string> log){
  // Full official Python Install Manager ZIP; not the limited embeddable distribution.
  // No Windows installer, registry modifications, PATH changes, or reuse of a broken installation.
  if(Hash(archive)!=PyHash)throw new IOException("Python ZIP hash mismatch; installation stopped.");
  string full=Path.GetFullPath(dest),prefix=full.TrimEnd('\\')+"\\";
  if(Directory.Exists(full)||File.Exists(full))throw new IOException("Runtime folder already exists; no overwrite.");
  for(string p=Path.GetDirectoryName(full);!String.IsNullOrEmpty(p);p=Path.GetDirectoryName(p))if(Directory.Exists(p)&&(File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)throw new IOException("Linked runtime parent: "+p);
  Directory.CreateDirectory(full);var seen=new HashSet<string>(StringComparer.OrdinalIgnoreCase);long bytes=0;int count=0;
  using(var z=ZipFile.OpenRead(archive))foreach(var item in z.Entries){
   checkCancel();string rel=item.FullName.Replace('\\','/');
   if(String.IsNullOrEmpty(rel)||rel.StartsWith("/")||rel.Contains(":")||rel.Split('/').Any(x=>x==".."||x=="."))throw new IOException("Unsafe Python ZIP entry: "+rel);
   string target=Path.GetFullPath(Path.Combine(full,rel.Replace('/','\\')));
   if(!target.StartsWith(prefix,StringComparison.OrdinalIgnoreCase)||!seen.Add(target))throw new IOException("Invalid duplicate Python ZIP entry: "+rel);
   if(++count>10000||item.Length>64L*1024*1024||(bytes+=item.Length)>250L*1024*1024)throw new IOException("Python ZIP exceeds approved size limits.");
   if(rel.EndsWith("/")){Directory.CreateDirectory(target);continue;}
   Directory.CreateDirectory(Path.GetDirectoryName(target));
   for(string p=Path.GetDirectoryName(target);p.StartsWith(prefix,StringComparison.OrdinalIgnoreCase);p=Path.GetDirectoryName(p))if((File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)throw new IOException("Linked Python ZIP destination.");
   using(var src=item.Open())using(var dst=new FileStream(target,FileMode.CreateNew,FileAccess.Write,FileShare.None)){src.CopyTo(dst);if(dst.Length!=item.Length)throw new IOException("Incomplete Python ZIP entry.");}
  }
  string exe=Path.Combine(full,"python.exe");
  if(!File.Exists(Path.Combine(full,"pythonw.exe"))||!PythonOK(exe,full,log))throw new IOException("Python riêng của Studio không khởi chạy được. Xem mã lỗi Python trong nhật ký; đổi CPU/GPU không khắc phục bước này.");
  if(Capture(exe,Args("-I","-B","-X","utf8","-c","import sys; print('.'.join(map(str,sys.version_info[:3])))"),full,60000)!="3.13.17")throw new IOException("Unexpected Python runtime version.");
  if(log!=null)log("Python ZIP verified: "+count+" entries, "+bytes+" bytes; no MSI/registry install.");return exe;
 }
 internal static bool VenvUsesBasis(string py,string basis,string cwd){
  string b=Capture(py,Args("-I","-B","-X","utf8","-c","import sys; print(sys.base_prefix)"),cwd,60000);
  return !String.IsNullOrWhiteSpace(b)&&Path.GetFullPath(b).TrimEnd('\\').Equals(Path.GetDirectoryName(Path.GetFullPath(basis)).TrimEnd('\\'),StringComparison.OrdinalIgnoreCase);
 }
 internal static int RuntimeSelfTest(string archive,string root){
  root=Path.GetFullPath(root);if(Directory.Exists(root)||File.Exists(root))return 2;Directory.CreateDirectory(root);string log=Path.Combine(root,"runtime-self-test.txt");Action<string> report=x=>File.AppendAllText(log,x+Environment.NewLine,Encoding.UTF8);
  try{string basis=ExtractPythonRuntime(Path.GetFullPath(archive),Path.Combine(root,"runtime"),()=>{},report);string venv=Path.Combine(root,"venv-cpu");
   if(Capture(basis,Args("-I","-X","utf8","-m","venv",venv),root,120000)==null)throw new IOException("venv creation failed");
   string py=Path.Combine(venv,"Scripts","python.exe");if(!PythonOK(py,root,report)||!VenvUsesBasis(py,basis,root))throw new IOException("venv probe failed");
   string pip=Capture(py,Args("-I","-X","utf8","-m","pip","--version"),root,60000);if(String.IsNullOrEmpty(pip))throw new IOException("pip probe failed");report(pip);report("PASS isolated runtime and venv");return 0;
  }catch(Exception ex){report(ex.ToString());return 3;}
 }
 internal static string FindPython(string root){
  var l=new List<string>{Path.Combine(root,"runtime","python.exe")};
  foreach(string v in new[]{"313"})l.Add(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Python","Python"+v,"python.exe"));
  foreach(var hive in new[]{RegistryHive.CurrentUser,RegistryHive.LocalMachine})foreach(string v in new[]{"3.13"})try{using(var b=RegistryKey.OpenBaseKey(hive,RegistryView.Registry64))using(var k=b.OpenSubKey(@"SOFTWARE\Python\PythonCore\"+v+@"\InstallPath"))if(k!=null){var e=k.GetValue("ExecutablePath") as string;if(e!=null)l.Add(e);var d=k.GetValue("") as string;if(d!=null)l.Add(Path.Combine(d,"python.exe"));}}catch{}
  return l.Distinct(StringComparer.OrdinalIgnoreCase).FirstOrDefault(x=>PythonOK(x,root));
 }
 internal static string PathOK(string s){if(String.IsNullOrWhiteSpace(s))throw new Exception("Chọn thư mục cài đặt.");string p=Path.GetFullPath(s.Trim()).TrimEnd('\\');string d=Path.GetPathRoot(p);if(String.IsNullOrEmpty(d)||d.StartsWith("\\\\")||p.Length<d.Length+3||p.Length>180||p.Contains("\"")||p.IndexOf(':',2)>=0)throw new Exception("Chọn thư mục con ngắn trên ổ đĩa cục bộ.");if(Directory.Exists(p)&&(File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)throw new Exception("Không cài trực tiếp vào liên kết thư mục.");return p;}
 internal static bool Marked(string p){try{string marker=Path.Combine(p,".softviet-install");return (File.GetAttributes(marker)&FileAttributes.ReparsePoint)==0&&File.ReadAllText(marker,Encoding.UTF8)==Marker;}catch{return false;}}
 internal static void SafeDest(string p){if(Directory.Exists(p)&&Directory.EnumerateFileSystemEntries(p).Any()&&!Marked(p))throw new Exception("Thư mục chứa dữ liệu khác. Chọn thư mục trống hoặc bản Studio đã được cài bằng bộ cài này.");}
 internal static long Free(string p){try{return new DriveInfo(Path.GetPathRoot(p)).AvailableFreeSpace;}catch{return 0;}}
 internal static void Extract(string dest){
  Directory.CreateDirectory(dest);var seen=new HashSet<string>(StringComparer.Ordinal);
  using(var st=Assembly.GetExecutingAssembly().GetManifestResourceStream("payload.zip"))using(var zip=new ZipArchive(st,ZipArchiveMode.Read))foreach(var z in zip.Entries){
   var rel=z.FullName.Replace('\\','/');if(!Files.Contains(rel)||!seen.Add(rel)||z.Length>1024*1024)throw new Exception("Gói cài không hợp lệ: "+rel);
   string p=Path.GetFullPath(Path.Combine(dest,rel.Replace('/','\\')));if(!p.StartsWith(Path.GetFullPath(dest).TrimEnd('\\')+"\\",StringComparison.OrdinalIgnoreCase))throw new Exception("Unsafe ZIP entry.");
   Directory.CreateDirectory(Path.GetDirectoryName(p));
   if((File.GetAttributes(dest)&FileAttributes.ReparsePoint)!=0||(File.GetAttributes(Path.GetDirectoryName(p))&FileAttributes.ReparsePoint)!=0||(File.Exists(p)&&(File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0))throw new Exception("Unsafe linked file.");
   using(var i=z.Open())using(var o=new FileStream(p,FileMode.Create,FileAccess.Write,FileShare.None))i.CopyTo(o);
  }
  if(seen.Count!=Files.Length)throw new Exception("Gói cài thiếu thành phần.");
 }
 internal static string Hash(string p){using(var h=SHA256.Create())using(var f=File.OpenRead(p))return BitConverter.ToString(h.ComputeHash(f)).Replace("-","").ToLowerInvariant();}
}

sealed class Hardware{
 internal bool X64,GpuOK;internal int Build;internal string Os="Windows",Cpu="Không xác định",Gpu="Không có NVIDIA phù hợp";internal double Ram;
 [DllImport("kernel32.dll")] static extern bool GetPhysicallyInstalledSystemMemory(out ulong kb);
 internal static Hardware Get(){
  var h=new Hardware();h.X64=Environment.Is64BitOperatingSystem&&String.Equals(Environment.GetEnvironmentVariable("PROCESSOR_ARCHITECTURE"),"AMD64",StringComparison.OrdinalIgnoreCase);
  try{using(var k=Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows NT\CurrentVersion")){int.TryParse(Convert.ToString(k.GetValue("CurrentBuildNumber")),out h.Build);h.Os=(h.Build>=22000?"Windows 11":Convert.ToString(k.GetValue("ProductName")))+" build "+h.Build;}}catch{}
  try{using(var s=new ManagementObjectSearcher("SELECT Name FROM Win32_Processor"))foreach(ManagementObject o in s.Get())h.Cpu=Convert.ToString(o["Name"]);}catch{}
  try{ulong kb;if(GetPhysicallyInstalledSystemMemory(out kb))h.Ram=Math.Round(kb/1048576.0,1);}catch{}
  var paths=new[]{Path.Combine(Environment.SystemDirectory,"nvidia-smi.exe"),Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"NVIDIA Corporation","NVSMI","nvidia-smi.exe")};
  string r=null;foreach(string nv in paths)if(File.Exists(nv)){r=Program.Capture(nv,"--query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits",Environment.SystemDirectory,12000);if(r!=null)break;}
  if(r!=null){var l=new List<string>();foreach(string row in r.Split(new[] {'\r','\n'},StringSplitOptions.RemoveEmptyEntries)){var a=row.Split(',');if(a.Length<3)continue;double mib;Version ver;bool ok=double.TryParse(a[1].Trim(),NumberStyles.Any,CultureInfo.InvariantCulture,out mib)&&Version.TryParse(a[2].Trim(),out ver)&&ver.CompareTo(new Version(570,65))>=0&&mib>=6144;h.GpuOK|=ok;l.Add(a[0].Trim()+" / "+a[1].Trim()+" MiB / driver "+a[2].Trim()+(ok?" (đủ điều kiện)":" (chọn CPU)"));}if(l.Count>0)h.Gpu=String.Join("; ",l.ToArray());}
  return h;
 }
}
sealed class Installer:Form{
 readonly Color Blue=Color.FromArgb(18,38,70),Teal=Color.FromArgb(12,127,137);
 readonly TextBox path=new TextBox(),logs=new TextBox();readonly ComboBox mode=new ComboBox();
 readonly Label hwLabel=new Label(),hint=new Label(),status=new Label();readonly ProgressBar bar=new ProgressBar();
 readonly Button install=new Button(),browse=new Button(),close=new Button(),manageDisk=new Button();readonly CheckBox desktop=new CheckBox(),launch=new CheckBox(),english=new CheckBox();
 Hardware hw;bool busy,done;volatile bool cancel;string root,logFile,temp,app,data,device,activePython,activeKokoro; EnglishInstallResult englishResult;readonly object sync=new object();
 internal Installer(){
  Text="Soft Việt Studio 2.6.4 • Cài đặt – Soft Việt Digital";StartPosition=FormStartPosition.CenterScreen;Size=new Size(825,790);MinimumSize=new Size(760,725);Font=new Font("Segoe UI",10);BackColor=Color.White;AutoScaleMode=AutoScaleMode.Dpi;
  try{using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("icon.ico"))Icon=new Icon(s);}catch{}
  var layout=new TableLayoutPanel{Dock=DockStyle.Fill,RowCount=4,ColumnCount=1};layout.RowStyles.Add(new RowStyle(SizeType.Absolute,116));layout.RowStyles.Add(new RowStyle(SizeType.Absolute,352));layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));layout.RowStyles.Add(new RowStyle(SizeType.Absolute,62));Controls.Add(layout);
  var head=new Panel{Dock=DockStyle.Fill,BackColor=Blue,Margin=new Padding(0)};var logo=new PictureBox{Size=new Size(70,70),Location=new Point(23,17),BackColor=Color.Transparent,SizeMode=PictureBoxSizeMode.Zoom};try{using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("logo.png"))using(var im=Image.FromStream(s))logo.Image=new Bitmap(im);}catch{}head.Controls.Add(logo);
  head.Controls.Add(new Label{Text="Soft Việt Studio 2.6.4",Font=new Font("Segoe UI",24,FontStyle.Bold),ForeColor=Color.White,Location=new Point(112,9),AutoSize=true});head.Controls.Add(new Label{Text="Soft Việt Digital · Chuyên cung cấp giải pháp số và chuyển đổi số cho doanh nghiệp.",Font=new Font("Segoe UI",9,FontStyle.Bold),ForeColor=Color.FromArgb(188,236,236),Location=new Point(116,52),AutoSize=true});
  var website=new LinkLabel{Text="Website: softviet.vn",ForeColor=Color.White,LinkColor=Color.White,ActiveLinkColor=Color.FromArgb(188,236,236),Location=new Point(116,79),AutoSize=true,Font=new Font("Segoe UI",10,FontStyle.Bold)};
  website.LinkClicked+=delegate{try{Process.Start(new ProcessStartInfo("https://softviet.vn"){UseShellExecute=true});}catch{}};head.Controls.Add(website);
  var zalo=new LinkLabel{Text="Zalo: 0972.555.414",ForeColor=Color.White,LinkColor=Color.White,ActiveLinkColor=Color.FromArgb(188,236,236),Location=new Point(325,79),AutoSize=true,Font=new Font("Segoe UI",10,FontStyle.Bold)};
  zalo.LinkClicked+=delegate{try{Process.Start(new ProcessStartInfo("https://zalo.me/0972555414"){UseShellExecute=true});}catch{}};head.Controls.Add(zalo);layout.Controls.Add(head,0,0);
  var p=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(20,7,20,0),ColumnCount=3,RowCount=10};p.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,128));p.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));p.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,100));foreach(int s in new[]{38,72,22,32,34,38,25,25,25,26})p.RowStyles.Add(new RowStyle(SizeType.Absolute,s));
  var intro=new Label{Text="VieNeu-TTS của Phạm Nguyễn Ngọc Bảo + Kokoro-82M của hexgrad. Cài lần đầu cần Internet; sau đó tạo giọng tiếng Việt và tiếng Anh offline.",Dock=DockStyle.Fill,Font=new Font("Segoe UI",10,FontStyle.Bold),ForeColor=Blue};p.Controls.Add(intro,0,0);p.SetColumnSpan(intro,3);
  hwLabel.Text="Đang kiểm tra cấu hình máy...";hwLabel.Dock=DockStyle.Fill;hwLabel.ForeColor=Teal;p.Controls.Add(hwLabel,0,1);p.SetColumnSpan(hwLabel,3);
  var l=new Label{Text="Thư mục cài đặt",Dock=DockStyle.Fill};p.Controls.Add(l,0,2);p.SetColumnSpan(l,3);
  path.Text=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SoftVietDigital","VieNeuStudio");path.Dock=DockStyle.Fill;p.Controls.Add(path,0,3);p.SetColumnSpan(path,2);browse.Text="Chọn...";browse.Dock=DockStyle.Fill;p.Controls.Add(browse,2,3);browse.Click+=delegate{using(var d=new FolderBrowserDialog{Description="Chọn thư mục trống hoặc thư mục của Soft Việt Studio đã cài",ShowNewFolderButton=true})if(d.ShowDialog(this)==DialogResult.OK)path.Text=d.SelectedPath;};
  p.Controls.Add(new Label{Text="Chế độ xử lý",Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleLeft},0,4);mode.DropDownStyle=ComboBoxStyle.DropDownList;mode.Items.AddRange(new[]{"Tự động (ưu tiên NVIDIA phù hợp)","CPU – ONNX (không cần card rời)","GPU – NVIDIA CUDA 12.8, từ 6GB"});mode.SelectedIndex=0;mode.Dock=DockStyle.Fill;p.Controls.Add(mode,1,4);p.SetColumnSpan(mode,2);
  hint.Dock=DockStyle.Fill;hint.Font=new Font("Segoe UI",9);hint.ForeColor=Color.DimGray;p.Controls.Add(hint,0,5);p.SetColumnSpan(hint,3);
  desktop.Text="Tạo shortcut trên Desktop";desktop.Checked=true;desktop.Dock=DockStyle.Fill;p.Controls.Add(desktop,0,6);p.SetColumnSpan(desktop,3);launch.Text="Mở Studio sau khi cài và kiểm tra âm thanh thành công";launch.Checked=true;launch.Dock=DockStyle.Fill;p.Controls.Add(launch,0,7);p.SetColumnSpan(launch,3);
  english.Text="Cài giọng tiếng Anh US/UK (Kokoro, chạy CPU)";english.Checked=true;english.Dock=DockStyle.Fill;p.Controls.Add(english,0,8);p.SetColumnSpan(english,3);
  var note=new Label{Text="Không cần quyền quản trị, không cài driver hoặc thay đổi PATH. Vui lòng đóng Studio trước khi cài lại.",Dock=DockStyle.Fill,Font=new Font("Segoe UI",9),ForeColor=Color.DimGray};p.Controls.Add(note,0,9);p.SetColumnSpan(note,3);layout.Controls.Add(p,0,1);
  var mid=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(20,2,20,2),RowCount=3,ColumnCount=1};mid.RowStyles.Add(new RowStyle(SizeType.Absolute,29));mid.RowStyles.Add(new RowStyle(SizeType.Absolute,20));mid.RowStyles.Add(new RowStyle(SizeType.Percent,100));status.Text="Chưa bắt đầu";status.Font=new Font("Segoe UI",10,FontStyle.Bold);status.Dock=DockStyle.Fill;mid.Controls.Add(status,0,0);bar.Dock=DockStyle.Fill;mid.Controls.Add(bar,0,1);logs.ReadOnly=true;logs.Multiline=true;logs.ScrollBars=ScrollBars.Vertical;logs.Dock=DockStyle.Fill;logs.BackColor=Color.FromArgb(248,250,252);logs.Font=new Font("Consolas",9);mid.Controls.Add(logs,0,2);layout.Controls.Add(mid,0,2);
  var buttons=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.RightToLeft,Padding=new Padding(20,5,20,7)};install.Text="Cài đặt";install.Size=new Size(142,40);install.BackColor=Teal;install.ForeColor=Color.White;install.FlatStyle=FlatStyle.Flat;install.Enabled=false;install.Click+=InstallClick;close.Text="Đóng";close.Size=new Size(100,40);close.Click+=delegate{if(busy){if(MessageBox.Show("Dừng sau bước đang chạy? Sau đó có thể chạy lại cùng thư mục.","Soft Việt Studio",MessageBoxButtons.YesNo)==DialogResult.Yes){cancel=true;close.Enabled=false;status.Text="Đang chờ bước hiện tại kết thúc...";}}else Close();};buttons.Controls.Add(install);buttons.Controls.Add(close);manageDisk.Text="Dung lượng...";manageDisk.Size=new Size(155,40);manageDisk.Click+=ManageDiskClick;buttons.Controls.Add(manageDisk);layout.Controls.Add(buttons,0,3);
  path.TextChanged+=delegate{UpdateHint();};mode.SelectedIndexChanged+=delegate{UpdateHint();};english.CheckedChanged+=delegate{UpdateHint();};FormClosing+=delegate(object sender,FormClosingEventArgs e){if(busy){e.Cancel=true;MessageBox.Show("Bộ cài đang chạy, hãy bấm Dừng và chờ.");}};
  Shown+=async delegate{hw=await Task.Run(()=>Hardware.Get());hwLabel.Text=hw.Os+"\n"+hw.Cpu+" • RAM "+hw.Ram+" GB\n"+hw.Gpu;UpdateHint();};
 }
 void UI(Action a){if(IsDisposed)return;if(InvokeRequired){try{BeginInvoke(a);}catch{}}else a();}
 void Log(string message){string l=DateTime.Now.ToString("HH:mm:ss")+"  "+message;lock(sync){try{if(logFile!=null)File.AppendAllText(logFile,l+Environment.NewLine,new UTF8Encoding(false));}catch{}}UI(()=>{if(logs.TextLength>140000)logs.Text=logs.Text.Substring(logs.TextLength-70000);logs.AppendText(l+Environment.NewLine);});}
 void Stage(int value,string text){Log(text);UI(()=>{bar.Value=value;status.Text=text;});}
 void CheckCancel(){if(cancel)throw new OperationCanceledException("Đã dừng theo yêu cầu. Bản đang dùng được giữ nguyên; chạy lại bộ cài để tiếp tục.");}
 void UpdateHint(){if(hw==null)return;double f=0;try{f=Program.Free(Program.PathOK(path.Text))/(double)Program.GiB;}catch{}double extra=english.Checked?2:0;bool gpu=mode.SelectedIndex==2||mode.SelectedIndex==0&&hw.GpuOK&&f>=20+extra;hint.Text="Còn "+f.ToString("0.0")+" GiB trống. CPU cần "+(8+extra)+" GiB, GPU cần "+(20+extra)+" GiB. Dự kiến: "+(gpu?"GPU":"CPU")+". RAM khuyến nghị 16 GB.";install.Enabled=!done&&!busy&&hw.X64&&hw.Build>=10240&&(hw.Ram==0||hw.Ram>=7);}

 async void ManageDiskClick(object sender,EventArgs e){
  if(busy)return;string dest;
  try{dest=Program.PathOK(path.Text);Program.SafeDest(dest);if(!Program.Marked(dest))throw new IOException("Chưa có bản Studio cũ tại thư mục này.");}
  catch(Exception ex){MessageBox.Show(ex.Message,"Soft Viet Studio");return;}
  busy=true;manageDisk.Enabled=false;install.Enabled=false;path.Enabled=false;browse.Enabled=false;
  try{
   var plan=await Task.Run(()=>VersionCleanup.WithLock(dest,()=>VersionCleanup.Scan(dest,ShortcutPlanner.UserFolders(),VersionCleanup.LiveReferences)));
   using(var dlg=new CleanupDialog(plan,dest)){
    if(dlg.ShowDialog(this)!=DialogResult.OK)return;
    var selected=dlg.Selection;
    if(selected.Length==0)return;
    var result=await Task.Run(()=>VersionCleanup.WithLock(dest,()=>VersionCleanup.DeleteSelected(dest,ShortcutPlanner.UserFolders(),VersionCleanup.LiveReferences,selected)));
    MessageBox.Show(result,"Soft Viet Studio",MessageBoxButtons.OK,MessageBoxIcon.Information);
   }
  }catch(Exception ex){MessageBox.Show(ex.Message,"Soft Viet Studio",MessageBoxButtons.OK,MessageBoxIcon.Warning);}
  finally{busy=false;manageDisk.Enabled=true;path.Enabled=true;browse.Enabled=true;UpdateHint();}
 }
 async void InstallClick(object sender,EventArgs e){
  if(busy||hw==null)return;string dest,dev;bool auto=mode.SelectedIndex==0,desk=desktop.Checked,open=launch.Checked,en=english.Checked;
  try{dest=Program.PathOK(path.Text);Program.SafeDest(dest);long free=Program.Free(dest);if(!hw.X64||hw.Build<10240)throw new Exception("Cần Windows 10/11 x64 AMD64.");if(hw.Ram>0&&hw.Ram<7)throw new Exception("RAM cần tối thiểu khoảng 8 GB, khuyến nghị 16 GB.");dev=mode.SelectedIndex==2||auto&&hw.GpuOK&&free>=(20+(en?2:0))*Program.GiB?"gpu":"cpu";if(dev=="gpu"&&!hw.GpuOK)throw new Exception("GPU không đạt: cần NVIDIA 6 GB VRAM, driver >=570.65. Chọn CPU.");if(free<((dev=="gpu"?20:8)+(en?2:0))*Program.GiB)throw new Exception("Không đủ dung lượng trống. Chọn ổ khác.");if(MessageBox.Show("Cài bằng "+dev.ToUpperInvariant()+" vào:\n"+dest+"\n\nTải Python (nếu cần), thư viện và model từ nguồn chính thức. "+(en?"Cài thêm Kokoro tiếng Anh CPU (Anh-Mỹ và Anh-Anh). ":"")+"Có thể mất nhiều phút và vài GB dữ liệu. Tiếp tục?","Soft Việt Studio",MessageBoxButtons.YesNo,MessageBoxIcon.Information)!=DialogResult.Yes)return;}catch(Exception ex){MessageBox.Show(ex.Message,"Kiểm tra cấu hình",MessageBoxButtons.OK,MessageBoxIcon.Warning);return;}
  busy=true;done=false;cancel=false;install.Enabled=false;manageDisk.Enabled=false;path.Enabled=false;mode.Enabled=false;browse.Enabled=false;desktop.Enabled=false;launch.Enabled=false;english.Enabled=false;close.Text="Dừng";logs.Clear();bar.Value=0;
  try {
   await Task.Run(()=>RunInstall(dest,dev,auto,desk,en));done=true;
   bool warning=englishResult.Warning;
   Stage(100,warning?"Đã kích hoạt; tiếng Anh chưa sẵn sàng (xem nhật ký).":"Đã cài đặt và kích hoạt thành công ("+device.ToUpperInvariant()+").");
   if(open)try{
    Process.Start(new ProcessStartInfo(activePython,LaunchArgs(device,activeKokoro)){
     UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Path.GetDirectoryName(app)});
   }catch(Exception ex){Log("Mở tự động không thành công: "+ex.Message);}
   string message="Cài đặt thành công. Chế độ VieNeu: "+device.ToUpperInvariant()+"\nTiếng Anh: "+englishResult.Message+
     "\n\nMở Soft Việt Studio từ Start Menu.\nDữ liệu lưu tại "+data+"\nNhật ký: "+logFile;
   MessageBox.Show(message,"Soft Việt Digital",MessageBoxButtons.OK,warning?MessageBoxIcon.Warning:MessageBoxIcon.Information);
  }
  catch(OperationCanceledException ex){Log(ex.Message);status.Text="Đã dừng – chạy lại để tiếp tục";}
  catch(Exception ex){Log("LỖI: "+ex.Message);try{if(logFile!=null)File.AppendAllText(logFile,ex+Environment.NewLine);}catch{}status.Text="Chưa kích hoạt – bản cài cũ được giữ nếu có";MessageBox.Show(ex.Message+"\n\nXem nhật ký để biết bước lỗi. Chỉ đổi CPU/GPU nếu lỗi ở bước cài mô hình; đổi ổ nếu thiếu dung lượng.\nNhật ký: "+logFile,"Soft Việt Studio",MessageBoxButtons.OK,MessageBoxIcon.Error);}
  finally{busy=false;manageDisk.Enabled=!done;path.Enabled=!done;mode.Enabled=!done;browse.Enabled=!done;desktop.Enabled=!done;launch.Enabled=!done;english.Enabled=!done;close.Enabled=true;close.Text="Đóng";install.Text=done?"Hoàn tất":"Thử lại";UpdateHint();}
 }
 string LaunchArgs(string dev,string kokoro){return Program.Args(app,"--device",dev,"--data-dir",data,"--kokoro-data-dir",kokoro);}
 void RunInstall(string dest,string dev,bool auto,bool desk,bool en) {
  root=dest;Directory.CreateDirectory(root);Program.SafeDest(root);
  if(!Program.Marked(root))File.WriteAllText(Path.Combine(root,".softviet-install"),Program.Marker,new UTF8Encoding(false));
  string lockPath=Path.Combine(root,".setup.lock");
  if(File.Exists(lockPath)&&(File.GetAttributes(lockPath)&FileAttributes.ReparsePoint)!=0)throw new IOException("Không sử dụng lock liên kết.");
  using(var lk=new FileStream(lockPath,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)) {
   logFile=Path.Combine(root,"setup-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,8)+".log");
   var shortcutFolders=ShortcutPlanner.UserFolders();
   ActivationTransaction.Recover(root,shortcutFolders,Log);
   var oldKokoro=PreviousKokoroRoot();
   temp=Path.Combine(root,"setup-temp-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(temp);
   InstallLayout layout=null;bool committed=false;
   try {
    CheckCancel();Stage(3,"Chuẩn bị bản cài mới độc lập, giữ nguyên bản đang dùng...");
    layout=new InstallLayout(root);app=Path.Combine(layout.App,"vieneu_studio.py");data=layout.Data;
    activeKokoro=Path.Combine(layout.Release,"kokoro");
    Program.Extract(layout.App);
    // Never invoke the CPython MSI installer: an existing 3.13 registration can silently ignore TargetDir.
    Stage(12,"Tải Python 3.13.17 ZIP chính thức (đầy đủ Tcl/Tk, pip và venv)...");string dl=Path.Combine(temp,"python-3.13.17-amd64.zip");Download(dl);
    Stage(20,"Giải nén runtime độc lập, không thay đổi Python hệ thống hoặc PATH...");
    string basis=Program.ExtractPythonRuntime(dl,layout.Runtime,CheckCancel,Log);
    string py;
    try{py=CreateEnvironment(layout,basis,dev);Engine(py,dev);}
    catch(OperationCanceledException){throw;}
    catch(Exception ex){
     CheckCancel();if(!auto||dev!="gpu"||ex is SetupProcessTimeoutException)throw;
     Log("GPU chưa hoàn tất: "+ex.Message+". Tạo venv CPU mới độc lập, không dùng lại venv GPU.");
     layout.RemoveFailedTree(layout.Venv("gpu"),Log);dev="cpu";
     if(Program.Free(root)<8*Program.GiB)throw new IOException("Không đủ dung lượng để thử lại CPU.");
     py=CreateEnvironment(layout,basis,dev);Engine(py,dev);
    }
    // English is optional; retry existing verified cache first. Never modify the previous engine root.
    englishResult=PrepareEnglish(py,en,oldKokoro,activeKokoro);activeKokoro=englishResult.Root;
    CheckCancel();device=dev;activePython=Path.Combine(layout.Venv(dev),"Scripts","pythonw.exe");
    string icon=Path.Combine(layout.App,"studio-assets","softviet.ico");
    if(!File.Exists(activePython))throw new IOException("Không tìm thấy pythonw của bản mới.");
    Stage(94,"Kiểm tra xong, chuẩn bị kích hoạt và cập nhật shortcut...");
    using(var tx=new ActivationTransaction(root,shortcutFolders,Log)){
     var links=ShortcutPlanner.Plan(shortcutFolders[0],root,true);
     links.AddRange(ShortcutPlanner.Plan(shortcutFolders[1],root,desk));
     foreach(string link in links)tx.AddGenerated(link,stage=>ShortcutPlanner.Create(stage,activePython,LaunchArgs(dev,activeKokoro),icon,layout.App));
     var state=new Dictionary<string,object>{{"version","2.6.4"},{"release_id",layout.Id},{"release_dir",layout.Release},{"app",app},{"python",activePython},{"python_runtime",basis},{"device",dev},{"data_dir",data},{"kokoro_data_dir",activeKokoro},{"english_requested",en},{"english",englishResult.Verified},{"english_status",englishResult.Status},{"english_message",englishResult.Message},{"verified",true},{"activated_utc",DateTime.UtcNow.ToString("o")}};
     tx.AddText(Path.Combine(root,"installed.json"),new JavaScriptSerializer().Serialize(state));
     tx.AddText(Path.Combine(root,"GO-CAI-DAT.txt"),"Đóng Studio và sao lưu toàn bộ thư mục data trước khi gỡ. Các phiên bản chương trình ở versions, không xóa venv/runtime còn bản cài đang dùng. Xóa shortcut Soft Việt Studio trong Start Menu/Desktop nếu muốn; chỉ xóa thư mục cài sau khi đã kiểm tra bản sao lưu. Không tự xóa dữ liệu người dùng.\nBộ cài giữ các phiên bản cũ và nhật ký giao dịch để hỗ trợ khôi phục.");
     tx.Commit(CheckCancel,null);committed=true;
    }
    Log("Đã kích hoạt bản mới "+layout.Id+"; giữ nguyên bản trước và dữ liệu người dùng. English: "+englishResult.Status);
   }catch(Exception failure) {
    // If rollback failed or a journal remains, leave the candidate for recovery. Never remove shared data.
    if(!committed&&layout!=null&&!(failure is SetupProcessTimeoutException)&&!Directory.Exists(ActivationTransaction.Pending(root)))layout.RemoveFailedTree(layout.Release,Log);
    throw;
   }finally{
    try{if(Directory.Exists(temp)&&Path.GetDirectoryName(Path.GetFullPath(temp)).Equals(root,StringComparison.OrdinalIgnoreCase)&&Path.GetFileName(temp).StartsWith("setup-temp-",StringComparison.Ordinal)&&(File.GetAttributes(temp)&FileAttributes.ReparsePoint)==0)Directory.Delete(temp,true);}catch(Exception ex){Log("Thư mục tạm bộ cài chưa dọn: "+ex.Message);}
   }
  }
 }
 string CreateEnvironment(InstallLayout layout,string basis,string dev){
  string env=layout.Venv(dev),py=Path.Combine(env,"Scripts","python.exe");
  if(Directory.Exists(env))throw new IOException("Venv thử đã tồn tại; không ghi đè.");
  Log("Runtime: "+basis);Stage(27,"Tạo môi trường Python mới ("+dev.ToUpperInvariant()+")...");
  Run(basis,Program.Args("-I","-X","utf8","-m","venv",env),null,false,false);
  if(!Program.PythonOK(py,root,Log)||!Program.VenvUsesBasis(py,basis,root))throw new IOException("Không tạo được môi trường Python riêng đúng runtime của Studio. Xem nhật ký.");
  Stage(30,"Cập nhật pip đã ghim SHA-256...");Pip(py,"https://pypi.org/simple",Program.PipUrl);return py;
 }
 string PreviousKokoroRoot(){
  string shared=Path.Combine(root,"data");string candidate=shared;
  try{
   string state=Path.Combine(root,"installed.json");if(File.Exists(state)&&(File.GetAttributes(state)&FileAttributes.ReparsePoint)==0){
    var obj=new JavaScriptSerializer().DeserializeObject(File.ReadAllText(state)) as Dictionary<string,object>;
    object value;if(obj!=null&&obj.TryGetValue("kokoro_data_dir",out value)&&value is string){
     string p=Path.GetFullPath((string)value),safeRoot=Path.GetFullPath(root).TrimEnd('\\')+"\\";
     if(p.StartsWith(safeRoot,StringComparison.OrdinalIgnoreCase)&&Directory.Exists(p)&&(File.GetAttributes(p)&FileAttributes.ReparsePoint)==0)candidate=p;
    }
   }
  }catch(Exception ex){Log("Không đọc được đường dẫn tiếng Anh bản trước: "+ex.Message);}
  return Directory.Exists(Path.Combine(candidate,"kokoro-runtime"))?candidate:null;
 }
 EnglishInstallResult PrepareEnglish(string py,bool requested,string existing,string fresh){
  return EnglishInstallPolicy.Prepare(requested,existing,fresh,
   dir=>{activeKokoro=dir;Stage(88,"Kiểm thử tiếng Anh đã cài, không ghi đè runtime cũ...");EnglishSmoke(py);},
   dir=>{activeKokoro=dir;English(py);},CheckCancel,Log);
 }
 void Pip(string py,string index,params string[] packages){var a=new List<string>{"-m","pip","install","--no-cache-dir","--disable-pip-version-check","--index-url",index};a.AddRange(packages);Run(py,Program.Args(a.ToArray()),null,false,false);}
 void Engine(string py,string dev){
  string lockFile=Path.Combine(Path.GetDirectoryName(app),dev=="gpu"?"requirements-gpu.lock.txt":"requirements-cpu.lock.txt");
  if(!File.Exists(lockFile))throw new IOException("Thiếu khóa phụ thuộc: "+lockFile);
  Stage(52,"Cài VieNeu-TTS "+dev.ToUpperInvariant()+" theo khóa SHA-256...");
  Run(py,Program.Args("-m","pip","install","--no-cache-dir","--disable-pip-version-check","--index-url","https://pypi.org/simple","--only-binary=:all:","--require-hashes","-r",lockFile),null,false,false);
  if(dev=="gpu")Run(py,Program.Args("-I","-c","import torch; assert torch.cuda.is_available(); assert torch.version.cuda=='12.8'; print(torch.cuda.get_device_name(0), torch.version.cuda)"),null,false,false);
  Run(py,Program.Args("-m","pip","check"),null,false,false);
  Stage(68,"Tải model chính thức, kiểm thử tạo giọng/clone mẫu...");Run(py,Program.Args("-u",app,"--prepare","--device",dev,"--data-dir",data,"--kokoro-data-dir",activeKokoro),dev,true,false);
  Stage(86,"Kiểm thử lại toàn bộ âm thanh ở chế độ offline...");Run(py,Program.Args("-u",app,"--smoke","--device",dev,"--data-dir",data,"--kokoro-data-dir",activeKokoro),dev,false,false);
 }
 void English(string py){
  Stage(88,"Cài và tải Kokoro US/UK vào bản cài riêng...");Run(py,Program.Args("-u",app,"--prepare-english","--data-dir",data,"--kokoro-data-dir",activeKokoro),null,true,false);
  EnglishSmoke(py);
 }
 void EnglishSmoke(string py){
  Stage(92,"Kiểm thử giọng Anh-Mỹ và Anh-Anh hoàn toàn offline...");Run(py,Program.Args("-u",app,"--smoke-english","--data-dir",data,"--kokoro-data-dir",activeKokoro),null,false,false);
 }
 void Run(string exe,string args,string dev,bool online,bool pyinstaller){
  CheckCancel();Log("Chạy "+Path.GetFileName(exe)+" "+args);var si=Program.PSI(exe,args,root);si.EnvironmentVariables["TEMP"]=temp;si.EnvironmentVariables["TMP"]=temp;si.EnvironmentVariables["VIENEU_DATA_DIR"]=data;si.EnvironmentVariables["VIENEU_CACHE_DIR"]=Path.Combine(data,"model-cache");if(!String.IsNullOrEmpty(activeKokoro))si.EnvironmentVariables["KOKORO_DATA_DIR"]=activeKokoro; if(dev!=null)si.EnvironmentVariables["VIENEU_DEVICE"]=dev;else si.EnvironmentVariables.Remove("VIENEU_DEVICE");if(!online){si.EnvironmentVariables["HF_HUB_OFFLINE"]="1";si.EnvironmentVariables["TRANSFORMERS_OFFLINE"]="1";}
  using(var p=new Process()){p.StartInfo=si;p.OutputDataReceived+=delegate(object x,DataReceivedEventArgs e){if(e.Data!=null)Log(e.Data);};p.ErrorDataReceived+=delegate(object x,DataReceivedEventArgs e){if(e.Data!=null)Log(e.Data);};if(!p.Start())throw new Exception("Không chạy được "+exe);p.BeginOutputReadLine();p.BeginErrorReadLine();if(!p.WaitForExit(90*60*1000)){try{p.Kill();p.WaitForExit(5000);}catch{}throw new SetupProcessTimeoutException("Quá thời gian cài đặt. Giữ bản cài thử để tránh xóa tệp còn đang được tiến trình con sử dụng.");}p.WaitForExit();CheckCancel();if(p.ExitCode!=0&&!(pyinstaller&&p.ExitCode==3010))throw new Exception(Path.GetFileName(exe)+" trả mã lỗi "+p.ExitCode+". Xem nhật ký.");}CheckCancel();
 }
 void Download(string file){
  using(var http=new HttpClient()){http.Timeout=TimeSpan.FromMinutes(20);using(var r=http.GetAsync(Program.PyUrl,HttpCompletionOption.ResponseHeadersRead).GetAwaiter().GetResult()){r.EnsureSuccessStatusCode();long total=r.Content.Headers.ContentLength??0,got=0;int old=-10;using(var i=r.Content.ReadAsStreamAsync().GetAwaiter().GetResult())using(var o=new FileStream(file,FileMode.CreateNew)){byte[] b=new byte[65536];int n;while((n=i.Read(b,0,b.Length))>0){CheckCancel();got+=n;if(got>31162518L)throw new IOException("Python ZIP lớn hơn kích thước chính thức.");o.Write(b,0,n);if(total>0){int v=(int)(got*100/total);if(v>=old+10){old=v;Log("Python tải "+v+"%");}}}}}}
  if(new FileInfo(file).Length!=31162518L||Program.Hash(file)!=Program.PyHash)throw new Exception("Python tải về không đúng SHA-256 chính thức; dừng cài đặt.");Log("SHA-256 Python khớp giá trị python.org.");
 }
 }
 sealed class EnglishInstallResult {
  internal readonly string Root,Status,Message;internal readonly bool Verified,Warning;
  internal EnglishInstallResult(string root,string status,bool verified,bool warning,string message){Root=root;Status=status;Verified=verified;Warning=warning;Message=message;}
 }
 static class EnglishInstallPolicy {
  internal static EnglishInstallResult Prepare(bool requested,string existing,string fresh,Action<string> verifyExisting,Action<string> install,Action checkCancel,Action<string> log){
   if(existing!=null){
    try{checkCancel();verifyExisting(existing);checkCancel();return new EnglishInstallResult(existing,"existing_verified",true,false,"Đã kiểm thử offline (dùng bộ tiếng Anh đã có)");}
    catch(OperationCanceledException){throw;}catch(Exception ex){checkCancel();log("English cũ không kiểm thử được: "+ex.Message);}
   }
   if(!requested)return new EnglishInstallResult(fresh,"not_requested",false,false,"Không chọn cài; dữ liệu cũ giữ nguyên");
   try{checkCancel();install(fresh);checkCancel();return new EnglishInstallResult(fresh,"verified",true,false,"Đã cài và kiểm thử Anh-Mỹ/Anh-Anh offline");}
   catch(OperationCanceledException){throw;}
   catch(Exception ex){
    checkCancel();log("CẢNH BÁO: English tùy chọn chưa hoàn tất: "+ex.Message+"; tiếp tục kích hoạt tiếng Việt đã kiểm thử.");
    return new EnglishInstallResult(Path.Combine(Path.GetDirectoryName(fresh),"kokoro-unavailable"),"unavailable",false,true,"Chưa sẵn sàng; có thể chạy lại bộ cài để bổ sung");
   }
  }
 }

 sealed class SetupProcessTimeoutException : IOException { internal SetupProcessTimeoutException(string message):base(message){} }

}
