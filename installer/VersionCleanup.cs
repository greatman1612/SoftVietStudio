using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Management;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace SoftVietSetup {
 sealed class CleanupEntry {
  internal string Path, Reason;
  internal long Bytes;
  internal bool Deletable;
  public override string ToString(){return System.IO.Path.GetFileName(Path)+"  —  "+(Bytes/(double)Program.GiB).ToString("0.00")+" GiB  —  "+Reason;}
 }
 static class VersionCleanup {
  static readonly Regex ReleaseId=new Regex(@"^2\.\d+\.\d+-\d{8}-\d{6}-[a-f0-9]{12}$",RegexOptions.CultureInvariant);
  static readonly StringComparer Comparer=StringComparer.OrdinalIgnoreCase;
  static bool Within(string path,string parent){return Comparer.Equals(path,parent)||path.StartsWith(parent.TrimEnd('\\')+"\\",StringComparison.OrdinalIgnoreCase);}
  static void NoLink(string p){if((File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)throw new IOException("Linked path: "+p);}
  static void SafeAncestors(string p){for(var d=new DirectoryInfo(p);d!=null;d=d.Parent)NoLink(d.FullName);}
  static Dictionary<string,object> Parse(string s){var obj=new JavaScriptSerializer().DeserializeObject(s) as Dictionary<string,object>;if(obj==null)throw new IOException("Invalid installed metadata");return obj;}
  static string Get(Dictionary<string,object> obj,string key){object val;return obj.TryGetValue(key,out val)?val as string:null;}
  static string Full(string p){return Path.GetFullPath(p).TrimEnd('\\');}
  static bool HasReference(string source,string path){
   if(String.IsNullOrWhiteSpace(source))return false;
   // No shell expansion or link resolution here; uncertain short-name references block cleanup.
   var normalized=source.Replace('/','\\');
   return normalized.IndexOf(path,StringComparison.OrdinalIgnoreCase)>=0;
  }
  internal static T WithLock<T>(string root,Func<T> f){
   root=Full(root);SafeAncestors(root);if(!Program.Marked(root))throw new IOException("Not a marked Studio installation.");
   string lockPath=Path.Combine(root,".setup.lock");if(File.Exists(lockPath)||Directory.Exists(lockPath))NoLink(lockPath);
   using(var lk=new FileStream(lockPath,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)){return f();}
  }
  static long InspectTree(string p,bool preflight){
   NoLink(p);long bytes=0;
   foreach(string f in Directory.GetFiles(p)){NoLink(f);bytes=checked(bytes+new FileInfo(f).Length);if(preflight)using(var fs=new FileStream(f,FileMode.Open,FileAccess.Read,FileShare.None)){}}
   foreach(string d in Directory.GetDirectories(p))bytes=checked(bytes+InspectTree(d,preflight));
   return bytes;
  }
  static void DeleteTree(string p){
   // Never use recursive Directory.Delete: inspect each entry immediately before removing it.
   NoLink(p);
   foreach(string f in Directory.GetFiles(p)){NoLink(p);File.Delete(f);}
   foreach(string d in Directory.GetDirectories(p)){NoLink(d);DeleteTree(d);}
   NoLink(p);Directory.Delete(p,false);
  }
  static bool ValidCandidate(string p){
   string id=Path.GetFileName(p),marker=Path.Combine(p,".setup-candidate");
   if(!ReleaseId.IsMatch(id)||!File.Exists(marker))return false;NoLink(marker);return File.ReadAllText(marker)==id;
  }
  static bool ProgramOnly(string p){
   // Runtime/model trees or unknown additions are protected in their entirety, even when old.
   foreach(string f in Directory.GetFiles(p))if(!Comparer.Equals(Path.GetFileName(f),".setup-candidate"))return false;
   foreach(string d in Directory.GetDirectories(p))if(!new[]{"app","venv-cpu","venv-gpu"}.Contains(Path.GetFileName(d),Comparer))return false;
   string app=Path.Combine(p,"app");
   if(Directory.Exists(app)){
    foreach(string f in Directory.GetFiles(app,"*",SearchOption.AllDirectories)){
     string rel=f.Substring(app.Length+1).Replace('\\','/');
     if(!Program.Files.Contains(rel,StringComparer.OrdinalIgnoreCase)&&
       !(rel.StartsWith("__pycache__/",StringComparison.OrdinalIgnoreCase)&&rel.EndsWith(".pyc",StringComparison.OrdinalIgnoreCase)))return false;
    }
   }
   return true;
  }
  static void AddStateRefs(Dictionary<string,object> obj,List<string> refs){foreach(string key in new[]{"release_dir","app","python","python_runtime","kokoro_data_dir","data_dir"}){string val=Get(obj,key);if(!String.IsNullOrWhiteSpace(val))refs.Add(Full(val));}}
  static string ConfigPath(string raw,string source){
   // CPython 3.13 records absolute Windows paths, optionally quoted. Never infer a
   // relative/short path, interpolate environment variables, or resolve a linked alias.
   string v=raw.Trim();
   if(v.Length>1&&v[0]=='"'&&v[v.Length-1]=='"')v=v.Substring(1,v.Length-2);
   if(!Regex.IsMatch(v,@"^[A-Za-z]:[\\/]")||v.IndexOf('"')>=0||v.IndexOf('%')>=0||Regex.IsMatch(v,@"[A-Za-z0-9]{1,6}~[0-9]+",RegexOptions.IgnoreCase))
    throw new IOException("Unknown Python runtime path in "+source);
   string full=Full(v);
   for(string current=full;!String.IsNullOrEmpty(current);current=Path.GetDirectoryName(current))
    if(File.Exists(current)||Directory.Exists(current))NoLink(current);
   return full;
  }
  static void AddVenvRefs(string owner,string env,List<string> refs){
   NoLink(env);string cfg=Path.Combine(env,"pyvenv.cfg");
   if(!File.Exists(cfg))throw new IOException("Missing Python environment metadata: "+cfg);
   NoLink(cfg);if(new FileInfo(cfg).Length>64*1024)throw new IOException("Python environment metadata too large.");
   var values=new Dictionary<string,string>(Comparer);
   foreach(string raw in File.ReadAllLines(cfg)){
    if(String.IsNullOrWhiteSpace(raw))continue;int i=raw.IndexOf('=');
    if(i<=0)throw new IOException("Invalid Python environment metadata: "+cfg);
    string key=raw.Substring(0,i).Trim(),value=raw.Substring(i+1).Trim();
    if(!new[]{"home","include-system-site-packages","version","executable","command","prompt"}.Contains(key,Comparer)||String.IsNullOrWhiteSpace(value)||values.ContainsKey(key))
     throw new IOException("Unknown or duplicate Python environment metadata: "+cfg);
    values.Add(key,value);
   }
   string home,exe,command,version,include;
   if(!values.TryGetValue("home",out home)||!values.TryGetValue("executable",out exe)||!values.TryGetValue("command",out command)||
      !values.TryGetValue("version",out version)||!Regex.IsMatch(version,@"^3\.13\.\d+$")||
      !values.TryGetValue("include-system-site-packages",out include)||!new[]{"false","true"}.Contains(include,Comparer))
    throw new IOException("Incomplete or unsupported Python environment metadata: "+cfg);
   // CPython serializes source executable + " -m venv " + the target path without
   // necessarily quoting paths containing spaces. The target is provenance, not a dependency.
   // Only accept the exact installer shape; preserve everything if any other command is uncertain.
   const string separator=" -m venv ";int split=command.IndexOf(separator,StringComparison.Ordinal);
   if(split<=0||command.IndexOf(separator,split+separator.Length,StringComparison.Ordinal)>=0)
    throw new IOException("Unrecognized venv creation command: "+cfg);
   string source=ConfigPath(command.Substring(0,split),cfg),target=ConfigPath(command.Substring(split+separator.Length),cfg);
   if(!Comparer.Equals(target,Full(env)))throw new IOException("Venv command target differs from its directory: "+cfg);
   // Do not register paths inside this same version: a venv's own location is
   // not a reason to preserve that version. Actual cross-version bases are retained.
   foreach(string d in new[]{ConfigPath(home,cfg),ConfigPath(exe,cfg),source})
    if(!Within(d,Full(owner)))refs.Add(d);
  }
  internal static List<CleanupEntry> Scan(string root,string[] folders,Func<string[]> references){
   root=Full(root);SafeAncestors(root);if(!Program.Marked(root))throw new IOException("Not an installer-owned Studio root.");
   string pending=ActivationTransaction.Pending(root);if(Directory.Exists(pending)||File.Exists(pending))throw new IOException("Pending activation: run setup recovery before disk cleanup.");
   string versions=Path.Combine(root,"versions");if(!Directory.Exists(versions))return new List<CleanupEntry>();NoLink(versions);
   string statePath=Path.Combine(root,"installed.json");NoLink(statePath);var state=Parse(File.ReadAllText(statePath));
   string active=Get(state,"release_dir");if(String.IsNullOrWhiteSpace(active)||!Within(Full(active),versions)||!Directory.Exists(active))throw new IOException("Active release uncertain; cleanup blocked.");
   SafeAncestors(active);if(!ValidCandidate(active))throw new IOException("Active release ownership uncertain; cleanup blocked.");
   string previousRaw=ActivationTransaction.PreviousState(root,folders);
   if(previousRaw==null)throw new IOException("Previous rollback release uncertain; cleanup blocked.");
   var previous=Parse(previousRaw);var refs=new List<string>();AddStateRefs(state,refs);AddStateRefs(previous,refs);
   // Validate the active environment independently, even if an expected venv folder vanished.
   string activePython=Get(state,"python");
   if(String.IsNullOrWhiteSpace(activePython))throw new IOException("Active Python environment uncertain; cleanup blocked.");
   activePython=ConfigPath(activePython,statePath);
   var expected=new[]{"venv-cpu","venv-gpu"}.Select(v=>Path.Combine(Full(active),v,"Scripts","pythonw.exe"));
   if(!expected.Contains(activePython,Comparer)||!File.Exists(activePython))throw new IOException("Active Python environment uncertain; cleanup blocked.");
   // Existing venvs may use a Python runtime in another release; only parsed cross-version
   // dependencies protect the other version, never a venv's own creation destination.
   foreach(string p in Directory.GetDirectories(versions)){
    if((File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)continue;
    foreach(string env in new[]{"venv-cpu","venv-gpu"}){
     string d=Path.Combine(p,env);if(!Directory.Exists(d))continue;
     AddVenvRefs(p,d,refs);
    }
   }
   refs.AddRange(references());
   var list=new List<CleanupEntry>();
   foreach(string p in Directory.GetDirectories(versions).OrderByDescending(x=>x,Comparer)){
    var e=new CleanupEntry{Path=Full(p),Reason="Protected"};list.Add(e);
    try{
     NoLink(p);if(!ValidCandidate(p)){e.Reason="Unknown ownership";continue;}
     e.Bytes=InspectTree(p,false);
     if(Comparer.Equals(e.Path,Full(active))){e.Reason="Active";continue;}
     if(refs.Any(x=>HasReference(x,e.Path))){e.Reason="Referenced / rollback / running";continue;}
     // Newer candidates may be recovery attempts not yet activated.
     if(String.Compare(Path.GetFileName(p).Substring(Path.GetFileName(p).IndexOf('-')+1,15),Path.GetFileName(active).Substring(Path.GetFileName(active).IndexOf('-')+1,15),StringComparison.Ordinal)>=0){e.Reason="Newer or uncertain recovery candidate";continue;}
     if(!ProgramOnly(p)){e.Reason="Contains runtime/model or unknown files";continue;}
     e.Deletable=true;e.Reason="Unused program files";
    }catch(Exception){e.Reason="Unsafe / unreadable path";}
   }
   return list;
  }
  static void ScanLinks(string dir,List<string> refs){
   if(String.IsNullOrWhiteSpace(dir)||!Directory.Exists(dir))return;NoLink(dir);
   foreach(string f in Directory.GetFiles(dir,"*.lnk")){NoLink(f);refs.Add(ShortcutPlanner.ReadReference(f));}
   foreach(string d in Directory.GetDirectories(dir))ScanLinks(d,refs);
  }
  internal static string[] LiveReferences(){
   var refs=new List<string>();
   var folders=new[]{Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory),Environment.GetFolderPath(Environment.SpecialFolder.StartMenu),Environment.GetFolderPath(Environment.SpecialFolder.CommonStartMenu),Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),@"Microsoft\Internet Explorer\Quick Launch\User Pinned")}.Distinct(Comparer);
   foreach(string folder in folders)ScanLinks(folder,refs);
   using(var s=new ManagementObjectSearcher("SELECT Name,ExecutablePath,CommandLine FROM Win32_Process"))foreach(ManagementObject o in s.Get()){
    using(o){string name=Convert.ToString(o["Name"]),exe=Convert.ToString(o["ExecutablePath"]),args=Convert.ToString(o["CommandLine"]);
     if(name.StartsWith("python",StringComparison.OrdinalIgnoreCase)&&(String.IsNullOrEmpty(exe)||String.IsNullOrEmpty(args)))throw new IOException("Python process cannot be inspected; close Studio and retry.");
     if(!String.IsNullOrEmpty(exe))refs.Add(exe);if(!String.IsNullOrEmpty(args))refs.Add(args);}
   }
   // Short DOS aliases may point to an otherwise unrecognized release. Fail closed.
   if(refs.Any(s=>Regex.IsMatch(s,@"[A-Za-z0-9]{1,6}~[0-9]+",RegexOptions.IgnoreCase)))throw new IOException("A path reference uses an ambiguous short DOS name; cleanup blocked.");
   return refs.ToArray();
  }
  internal static string DeleteSelected(string root,string[] folders,Func<string[]> references,string[] selected){
   if(selected==null||selected.Length==0)return "No versions selected.";
   var plan=Scan(root,folders,references);var unique=selected.Select(Full).Distinct(Comparer).ToArray();
   // Validate every selected path BEFORE deleting any. Repeat per candidate after preflight.
   foreach(string p in unique){var e=plan.SingleOrDefault(x=>Comparer.Equals(x.Path,p));if(e==null||!e.Deletable)throw new IOException("Selection no longer safe: "+p);SafeAncestors(p);InspectTree(p,true);}
   long before=Program.Free(root);int count=0;var failures=new List<string>();
   foreach(string p in unique)try{
    var e=Scan(root,folders,references).SingleOrDefault(x=>Comparer.Equals(x.Path,p));if(e==null||!e.Deletable)throw new IOException("Selection changed.");
    SafeAncestors(p);InspectTree(p,true);if(!ValidCandidate(p)||!ProgramOnly(p))throw new IOException("Ownership changed.");DeleteTree(p);count++;
   }catch(Exception ex){failures.Add(Path.GetFileName(p)+": "+ex.Message);}
   long after=Program.Free(root);
   return "Removed "+count+" selected obsolete versions.\nFree space: "+(before/(double)Program.GiB).ToString("0.00")+" → "+(after/(double)Program.GiB).ToString("0.00")+" GiB."+ (failures.Count>0?"\nNot fully removed (protected or locked):\n"+String.Join("\n",failures):"");
  }
 }
 sealed class CleanupDialog:Form {
  readonly CheckedListBox list=new CheckedListBox();readonly List<CleanupEntry> entries=new List<CleanupEntry>();
  internal string[] Selection{get{return list.CheckedIndices.Cast<int>().Select(i=>entries[i].Path).ToArray();}}
  internal CleanupDialog(List<CleanupEntry> plan,string root){
   Text="Soft Viet Studio - Quản lý dung lượng";Size=new Size(865,650);MinimumSize=new Size(760,540);StartPosition=FormStartPosition.CenterParent;Font=new Font("Segoe UI",10);
   var panel=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=5,Padding=new Padding(12)};panel.RowStyles.Add(new RowStyle(SizeType.Absolute,64));panel.RowStyles.Add(new RowStyle(SizeType.Percent,48));panel.RowStyles.Add(new RowStyle(SizeType.Absolute,25));panel.RowStyles.Add(new RowStyle(SizeType.Percent,52));panel.RowStyles.Add(new RowStyle(SizeType.Absolute,50));Controls.Add(panel);
   panel.Controls.Add(new Label{Dock=DockStyle.Fill,Text="Dung lượng trống: "+(Program.Free(root)/(double)Program.GiB).ToString("0.00")+" GiB.\nChọn phiên bản chương trình cũ để xóa. Dữ liệu, model, runtime và bản đang dùng không bị xóa."},0,0);
   entries.AddRange(plan.Where(x=>x.Deletable));list.Dock=DockStyle.Fill;list.CheckOnClick=true;list.HorizontalScrollbar=true;foreach(var e in entries)list.Items.Add(e,false);panel.Controls.Add(list,0,1);
   panel.Controls.Add(new Label{Dock=DockStyle.Fill,Text="Không được xóa (bản đang dùng, khôi phục, liên kết hoặc không rõ):"},0,2);
   var protectedList=new ListBox{Dock=DockStyle.Fill,HorizontalScrollbar=true};foreach(var e in plan.Where(x=>!x.Deletable))protectedList.Items.Add(e);panel.Controls.Add(protectedList,0,3);
   var buttons=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.RightToLeft};var close=new Button{Text="Đóng",Width=112,Height=34,DialogResult=DialogResult.Cancel};var clean=new Button{Text="Xóa mục đã chọn",Width=170,Height=34,Enabled=false};
   list.ItemCheck+=delegate{BeginInvoke(new Action(()=>clean.Enabled=list.CheckedItems.Count>0));};
   clean.Click+=delegate{if(Selection.Length<1)return;long size=entries.Where(x=>Selection.Contains(x.Path)).Sum(x=>x.Bytes);if(MessageBox.Show(this,"Xóa vĩnh viễn "+Selection.Length+" phiên bản đã đánh dấu ("+(size/(double)Program.GiB).ToString("0.00")+" GiB ước tính)?\n\nĐường dẫn:\n"+String.Join("\n",Selection),"Xác nhận xóa",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)==DialogResult.Yes){DialogResult=DialogResult.OK;Close();}};
   buttons.Controls.Add(clean);buttons.Controls.Add(close);panel.Controls.Add(buttons,0,4);CancelButton=close;
  }
 }
}
