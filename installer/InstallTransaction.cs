using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;

namespace SoftVietSetup {
 sealed class InstallLayout {
  internal readonly string Root, Versions, Release, App, Data, Id;
  internal InstallLayout(string root) {
   Root=Path.GetFullPath(root); Versions=Path.Combine(Root,"versions");
   GuardDirectory(Versions);
   Id="2.6.4-"+DateTime.UtcNow.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,12);
   Release=Path.Combine(Versions,Id); Directory.CreateDirectory(Release);
   File.WriteAllText(Path.Combine(Release,".setup-candidate"),Id,new UTF8Encoding(false));
   App=Path.Combine(Release,"app"); Data=Path.Combine(Root,"data"); GuardDirectory(Data);
  }
  internal string Venv(string device) { if(device!="cpu"&&device!="gpu")throw new ArgumentException("device");return Path.Combine(Release,"venv-"+device); }
  internal string Runtime { get{return Path.Combine(Release,"runtime");} }
  internal static void GuardDirectory(string path) {
   Directory.CreateDirectory(path);
   if((File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)throw new IOException("Không dùng thư mục liên kết: "+path);
  }
  internal bool OwnsCandidate() {
   return Path.GetDirectoryName(Release).Equals(Versions,StringComparison.OrdinalIgnoreCase)&&File.Exists(Path.Combine(Release,".setup-candidate"))&&File.ReadAllText(Path.Combine(Release,".setup-candidate"))==Id;
  }
  internal void RemoveFailedTree(string path, Action<string> log) {
   try {
    if(!OwnsCandidate())throw new IOException("Candidate marker missing");
    string full=Path.GetFullPath(path);
    if(!full.Equals(Release,StringComparison.OrdinalIgnoreCase)&&!new[]{Venv("gpu"),Venv("cpu")}.Contains(full,StringComparer.OrdinalIgnoreCase))throw new IOException("Not a setup-owned candidate path");
    if(!Directory.Exists(full))return;
    // Never follow links or remove private shared data. Bail out if any tree entry is a link.
    EnsureTreeNoLinks(full);Directory.Delete(full,true);log("Đã dọn phần cài đặt thử bị lỗi: "+full);
   } catch(Exception ex) { log("Giữ lại phần cài thử để kiểm tra: "+path+" ("+ex.Message+")"); }
  }
  static void EnsureTreeNoLinks(string path) {
   if((File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)throw new IOException("Linked path: "+path);
   foreach(string f in Directory.GetFiles(path))if((File.GetAttributes(f)&FileAttributes.ReparsePoint)!=0)throw new IOException("Linked file: "+f);
   foreach(string d in Directory.GetDirectories(path))EnsureTreeNoLinks(d);
  }
 }

 sealed class ActivationRollbackException : IOException {
  internal ActivationRollbackException(string msg,Exception failure):base(msg,failure){}
 }
 sealed class ActivationRecord {
  internal string Target, Stage, OldHash, NewHash;
  internal bool HadOld;
 }
 // The release itself is never renamed: its Python venv stays at its final absolute path.
 // A small durable journal makes activation recoverable if a file replacement or process fails.
 sealed class ActivationTransaction : IDisposable {
  const string PendingName=".setup-activation.pending", JournalName="journal.bin", Marker="SOFTVIET-ACTIVATION-1";
  readonly string root,pending,id; readonly string[] folders; readonly Action<string> log;
  readonly List<ActivationRecord> records=new List<ActivationRecord>();
  bool finalized,prepared;
  internal static string Pending(string root) {return Path.Combine(root,PendingName);}
  internal ActivationTransaction(string root,string[] folders,Action<string> log) {
   this.root=Path.GetFullPath(root); this.folders=folders.Select(Path.GetFullPath).ToArray(); this.log=log;
   pending=Pending(this.root); if(Directory.Exists(pending))throw new IOException("Phải khôi phục giao dịch cũ trước khi cài.");
   id=Guid.NewGuid().ToString("N");Directory.CreateDirectory(pending);WriteDurable(Path.Combine(pending,"transaction.id"),Encoding.ASCII.GetBytes(id));
  }
  static bool Same(string a,string b){return a.Equals(b,StringComparison.OrdinalIgnoreCase);}
  static void NotLink(string path){if(File.Exists(path)||Directory.Exists(path)){if((File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)throw new IOException("Linked activation path: "+path);}}
  static string StageFor(string target,string txid){return Path.Combine(Path.GetDirectoryName(target),".softviet-stage-"+txid+"-"+Path.GetFileName(target));}
  static string Backup(string pending,int i){return Path.Combine(pending,"old-"+i.ToString()+".bin");}
  static bool Hex(string h){return h!=null&&h.Length==64&&h.All(c=>Uri.IsHexDigit(c));}
  static bool TxId(string txid){Guid value;return Guid.TryParseExact(txid,"N",out value);}
  static bool Allowed(string root,string[] folders,string target) {
   target=Path.GetFullPath(target);string parent=Path.GetDirectoryName(target),name=Path.GetFileName(target);
   if(Same(parent,root))return Same(name,"installed.json")||Same(name,"GO-CAI-DAT.txt");
   if(!folders.Any(f=>Same(parent,f)))return false;
   return ShortcutPlanner.KnownNames.Contains(name,StringComparer.OrdinalIgnoreCase);
  }
  static void Validate(string root,string[] folders,string target,string stage,string txid) {
   if(!TxId(txid)||!Allowed(root,folders,target)||!Same(Path.GetFullPath(stage),StageFor(Path.GetFullPath(target),txid)))throw new IOException("Activation journal path not allowed.");
   NotLink(Path.GetDirectoryName(target));NotLink(target);NotLink(stage);
  }
  static void WriteDurable(string path,byte[] bytes){using(var fs=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.None)){fs.Write(bytes,0,bytes.Length);fs.Flush(true);}}
  static void DurableCopy(string from,string to){using(var src=File.OpenRead(from))using(var dst=new FileStream(to,FileMode.CreateNew,FileAccess.Write,FileShare.None)){src.CopyTo(dst);dst.Flush(true);}}
  static string HashOrEmpty(string path){return File.Exists(path)?Program.Hash(path):"";}
  internal void AddText(string target,string text){AddGenerated(target,(stage)=>WriteDurable(stage,new UTF8Encoding(false).GetBytes(text)));}
  internal void AddGenerated(string target,Action<string> generate) {
   if(prepared)throw new InvalidOperationException("Activation already prepared");
   target=Path.GetFullPath(target);if(records.Any(r=>Same(r.Target,target)))throw new IOException("Duplicate activation target");
   if(!Allowed(root,folders,target))throw new IOException("Activation target not allowed");
   Directory.CreateDirectory(Path.GetDirectoryName(target));string stage=StageFor(target,id);
   Validate(root,folders,target,stage,id);if(File.Exists(stage))throw new IOException("Stage collision");
   var rec=new ActivationRecord{Target=target,Stage=stage,HadOld=File.Exists(target),OldHash=HashOrEmpty(target)};
   records.Add(rec);
   if(rec.HadOld){DurableCopy(target,Backup(pending,records.Count-1));if(!Same(Program.Hash(Backup(pending,records.Count-1)),rec.OldHash))throw new IOException("Shortcut/state changed while preparing");}
   generate(stage);if(!File.Exists(stage))throw new IOException("Activation generator produced no file: "+target);
   NotLink(stage);rec.NewHash=Program.Hash(stage);
  }
  internal void Prepare() {
   if(prepared)return;
   if(records.Count==0||records.Count>32||records.Any(r=>!Hex(r.NewHash)))throw new InvalidOperationException("No complete activation records");
   // Journal is durable before any active state/shortcut is replaced.
   string tmp=Path.Combine(pending,"journal.tmp");using(var fs=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None))using(var w=new BinaryWriter(fs,Encoding.UTF8,true)){
    w.Write(Marker);w.Write(id);w.Write(records.Count);
    foreach(var r in records){w.Write(r.Target);w.Write(r.Stage);w.Write(r.HadOld);w.Write(r.OldHash);w.Write(r.NewHash);}w.Flush();fs.Flush(true);
   }
   File.Move(tmp,Path.Combine(pending,JournalName));prepared=true;
  }
  void Apply(int i) {
   var r=records[i];Validate(root,folders,r.Target,r.Stage,id);
   if(!Same(HashOrEmpty(r.Target),r.OldHash)||!Same(HashOrEmpty(r.Stage),r.NewHash))throw new IOException("Activation target changed after preparation: "+r.Target);
   if(r.HadOld)File.Replace(r.Stage,r.Target,null,true);else File.Move(r.Stage,r.Target);
   if(!Same(Program.Hash(r.Target),r.NewHash))throw new IOException("Activation verification failed: "+r.Target);
  }
  internal void Commit(Action checkCancel,Action<int> afterWrite) {
   Prepare();
   try {
    foreach(var r in records){Validate(root,folders,r.Target,r.Stage,id);if(!Same(HashOrEmpty(r.Target),r.OldHash)||!Same(HashOrEmpty(r.Stage),r.NewHash))throw new IOException("Activation target changed before commit: "+r.Target);}
    for(int i=0;i<records.Count;i++){checkCancel();Apply(i);if(afterWrite!=null)afterWrite(i);}
    checkCancel();WriteDurable(Path.Combine(pending,"committed.flag"),Encoding.ASCII.GetBytes(id));finalized=true;
   } catch(Exception original) {
    try{Recover(root,folders,log);finalized=true;}
    catch(Exception rollback){throw new ActivationRollbackException("Không thể hoàn tác đầy đủ. Giữ bản cài cũ và thử khôi phục lại: "+rollback.Message,original);}
    throw;
   }
   // Commit is durable at this point. An archive failure must not undo a valid activation.
   try{Recover(root,folders,log);}catch(Exception ex){log("Đã kích hoạt; nhật ký giao dịch sẽ lưu lại khi cài lần sau: "+ex.Message);}
  }
  internal void ApplyForTest(int i){Prepare();Apply(i);}
  internal void MarkCommittedForTest(){WriteDurable(Path.Combine(pending,"committed.flag"),Encoding.ASCII.GetBytes(id));finalized=true;}
  internal void SimulateCrashForTest(){finalized=true;}
  static List<ActivationRecord> ReadJournal(string root,string[] folders,string p,out string txid){
   var result=new List<ActivationRecord>();string file=Path.Combine(p,JournalName);NotLink(file);
   using(var fs=File.OpenRead(file))using(var r=new BinaryReader(fs,Encoding.UTF8)){
    if(fs.Length>1024*1024||r.ReadString()!=Marker)throw new IOException("Activation journal format invalid");
    txid=r.ReadString();if(!TxId(txid))throw new IOException("Activation transaction id invalid");
    int count=r.ReadInt32();if(count<=0||count>32)throw new IOException("Activation record count invalid");
    for(int i=0;i<count;i++){
     var rec=new ActivationRecord{Target=r.ReadString(),Stage=r.ReadString(),HadOld=r.ReadBoolean(),OldHash=r.ReadString(),NewHash=r.ReadString()};
     Validate(root,folders,rec.Target,rec.Stage,txid);
     if(!Hex(rec.NewHash)||(rec.HadOld?!Hex(rec.OldHash):rec.OldHash!="")||result.Any(x=>Same(x.Target,rec.Target)))throw new IOException("Activation record invalid");
     if(rec.HadOld){string b=Backup(p,i);NotLink(b);if(!File.Exists(b)||!Same(Program.Hash(b),rec.OldHash))throw new IOException("Activation backup invalid: "+rec.Target);}
     result.Add(rec);
    }
    if(fs.Position!=fs.Length)throw new IOException("Activation journal trailing bytes");
   }return result;
  }
  static void Restore(ActivationRecord r,string b,string id) {
   string now=HashOrEmpty(r.Target);
   if(Same(now,r.OldHash))return; // unchanged or already restored
   if(!Same(now,r.NewHash))throw new IOException("Activation target changed externally; refusing to overwrite: "+r.Target);
   if(!r.HadOld){File.Delete(r.Target);return;}
   string tmp=Path.Combine(Path.GetDirectoryName(r.Target),".softviet-rollback-"+id+"-"+Guid.NewGuid().ToString("N")+"-"+Path.GetFileName(r.Target));
   DurableCopy(b,tmp);File.Replace(tmp,r.Target,null,true);
   if(!Same(Program.Hash(r.Target),r.OldHash))throw new IOException("Rollback verification failed: "+r.Target);
  }
  static void RemoveStage(ActivationRecord r,Action<string> log) {
   try{if(File.Exists(r.Stage)&&Same(HashOrEmpty(r.Stage),r.NewHash))File.Delete(r.Stage);}catch(Exception ex){log("Không thể dọn tệp tạm kích hoạt: "+ex.Message);}
  }
  static void Archive(string root,string p,string txid) {
   if(!TxId(txid))throw new IOException("Invalid activation history id");
   string history=Path.Combine(root,".setup-activation-history");InstallLayout.GuardDirectory(history);
   Directory.Move(p,Path.Combine(history,txid+"-"+Guid.NewGuid().ToString("N").Substring(0,8)));
  }
  internal static void Recover(string root,string[] folders,Action<string> log) {
   root=Path.GetFullPath(root);folders=folders.Select(Path.GetFullPath).ToArray();string p=Pending(root);
   if(!Directory.Exists(p))return;NotLink(p);
   string journal=Path.Combine(p,JournalName),idfile=Path.Combine(p,"transaction.id");NotLink(idfile);
   if(!File.Exists(journal)) {
    // No file replacement occurs before durable journal creation.
    // A crash can interrupt creation of transaction.id. Nothing has been applied until
    // journal.bin exists, so preserve the original bytes in history under a new identifier.
    // A committed marker without its journal is suspicious: do not silently archive it.
    string committedWithoutJournal=Path.Combine(p,"committed.flag");
    NotLink(committedWithoutJournal);
    if(File.Exists(committedWithoutJournal)||Directory.Exists(committedWithoutJournal)||Directory.Exists(journal))throw new IOException("Activation journal missing despite commit evidence.");
    string unprepared=File.Exists(idfile)?File.ReadAllText(idfile):"";
    if(!TxId(unprepared)){unprepared=Guid.NewGuid().ToString("N");log("Unprepared transaction ID missing or malformed; preserving original files in activation history.");}
    Archive(root,p,unprepared);log("Đã lưu giao dịch chưa kích hoạt; bản đang dùng không thay đổi.");return;
   }
   string txid;var entries=ReadJournal(root,folders,p,out txid);
   if(!File.Exists(idfile)||!Same(File.ReadAllText(idfile),txid))log("Activation ID metadata differs; recovering using the validated durable journal.");
   string committed=Path.Combine(p,"committed.flag");NotLink(committed);
   bool done=File.Exists(committed)&&File.ReadAllText(committed)==txid;
   if(!done){
    var errors=new List<string>();for(int i=entries.Count-1;i>=0;i--)try{Restore(entries[i],Backup(p,i),txid);}catch(Exception ex){errors.Add(ex.Message);}
    if(errors.Count>0)throw new IOException(String.Join("; ",errors.ToArray()));
    log("Đã hoàn tác giao dịch kích hoạt; bản cài cũ được giữ nguyên.");
   } else log("Đã xác nhận giao dịch kích hoạt trước đó hoàn thành.");
   foreach(var r in entries)RemoveStage(r,log);Archive(root,p,txid);
  }
  internal static string PreviousState(string root,string[] folders) {
   string state=Path.Combine(root,"installed.json"),history=Path.Combine(root,".setup-activation-history");
   if(!File.Exists(state)||!Directory.Exists(history))return null;
   NotLink(state);NotLink(history);string hash=Program.Hash(state);
   foreach(string p in Directory.GetDirectories(history)){
    NotLink(p);string journal=Path.Combine(p,JournalName),commit=Path.Combine(p,"committed.flag");
    NotLink(journal);NotLink(commit);if(!File.Exists(journal)||!File.Exists(commit))continue;
    string id;var records=ReadJournal(root,folders,p,out id);
    if(File.ReadAllText(commit)!=id)throw new IOException("Activation history commit marker invalid.");
    for(int i=0;i<records.Count;i++)if(Same(records[i].Target,state)&&Same(records[i].NewHash,hash))
     return records[i].HadOld?File.ReadAllText(Backup(p,i)):"{}";
   }
   return null;
  }
  public void Dispose(){
   if(finalized)return;
   try{
    if(!prepared)foreach(var r in records)try{if(File.Exists(r.Stage)){NotLink(r.Stage);File.Delete(r.Stage);}}catch{}
    Recover(root,folders,log);finalized=true;
   }catch(Exception ex){log("Giữ nhật ký khôi phục kích hoạt: "+ex.Message);}
  }
 }

 static class ShortcutPlanner {
  internal static readonly string[] KnownNames={"Soft Việt Studio.lnk","Soft Việt Studio (mới).lnk","Soft Việt Studio 2.5.lnk","VieNeu Studio 2.lnk","VieNeu Studio 2 (mới).lnk"};
  internal static string[] UserFolders(){return new[]{Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"Soft Việt Digital"),Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory)};}
  internal static bool Owned(string path,string root) {
   if(!File.Exists(path))return false;
   try {string target=ReadTarget(path);if(String.IsNullOrWhiteSpace(target))return false;string p=Path.GetFullPath(target),prefix=Path.GetFullPath(root).TrimEnd('\\')+"\\";
    return p.StartsWith(prefix,StringComparison.OrdinalIgnoreCase)&&Path.GetFileName(p).Equals("pythonw.exe",StringComparison.OrdinalIgnoreCase)&&Path.GetFileName(Path.GetDirectoryName(p)).Equals("Scripts",StringComparison.OrdinalIgnoreCase);
   } catch{return false;}
  }
  internal static List<string> Plan(string folder,string root,bool create) {
   var result=new List<string>();if(String.IsNullOrWhiteSpace(folder))throw new IOException("Shortcut folder unavailable");
   foreach(string name in KnownNames){string file=Path.Combine(folder,name);if(Owned(file,root))result.Add(file);}
   // Update all known managed links, including legacy names; never replace a foreign shortcut.
   if(result.Count>0||!create)return result;
   foreach(string name in KnownNames.Take(3)){string file=Path.Combine(folder,name);if(!File.Exists(file)&&!Directory.Exists(file)){result.Add(file);return result;}}
   throw new IOException("Tất cả tên shortcut đều đang dùng bởi bản cài khác: "+folder);
  }
  [ComImport,Guid("00021401-0000-0000-C000-000000000046")]
  class ShellLink { }
  [ComImport,InterfaceType(ComInterfaceType.InterfaceIsIUnknown),Guid("000214F9-0000-0000-C000-000000000046")]
  interface IShellLinkW {
   void GetPath([Out,MarshalAs(UnmanagedType.LPWStr)] StringBuilder path,int maxPath,IntPtr findData,uint flags);
   void GetIDList(out IntPtr pidl);void SetIDList(IntPtr pidl);
   void GetDescription([Out,MarshalAs(UnmanagedType.LPWStr)] StringBuilder name,int maxName);
   void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string name);
   void GetWorkingDirectory([Out,MarshalAs(UnmanagedType.LPWStr)] StringBuilder folder,int maxPath);
   void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string folder);
   void GetArguments([Out,MarshalAs(UnmanagedType.LPWStr)] StringBuilder args,int maxPath);
   void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string args);
   void GetHotkey(out ushort key);void SetHotkey(ushort key);void GetShowCmd(out int cmd);void SetShowCmd(int cmd);
   void GetIconLocation([Out,MarshalAs(UnmanagedType.LPWStr)] StringBuilder icon,int maxPath,out int index);
   void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string icon,int index);
   void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string file,uint reserved);
   void Resolve(IntPtr window,uint flags);
   void SetPath([MarshalAs(UnmanagedType.LPWStr)] string file);
  }
  internal static string ReadTarget(string path){
   object link=new ShellLink();try{
    ((System.Runtime.InteropServices.ComTypes.IPersistFile)link).Load(path,0);
    var buffer=new StringBuilder(4096);((IShellLinkW)link).GetPath(buffer,buffer.Capacity,IntPtr.Zero,4);
    return buffer.ToString();
   }finally{Release(link);}
  }
  internal static string ReadReference(string path){
   object link=new ShellLink();try{
    ((System.Runtime.InteropServices.ComTypes.IPersistFile)link).Load(path,0);
    var sc=(IShellLinkW)link;var target=new StringBuilder(4096);var args=new StringBuilder(8192);var work=new StringBuilder(4096);
    sc.GetPath(target,target.Capacity,IntPtr.Zero,4);sc.GetArguments(args,args.Capacity);sc.GetWorkingDirectory(work,work.Capacity);
    return target.ToString()+"\n"+args.ToString()+"\n"+work.ToString();
   }finally{Release(link);}
  }
  static void Release(object v){try{if(v!=null)Marshal.FinalReleaseComObject(v);}catch{}}
  internal static void Create(string path,string target,string args,string icon,string workingDirectory){
   object link=new ShellLink();try{
    var sc=(IShellLinkW)link;sc.SetPath(target);sc.SetArguments(args);sc.SetWorkingDirectory(workingDirectory);
    if(!String.IsNullOrEmpty(icon))sc.SetIconLocation(icon,0);
    sc.SetDescription("Soft Việt Studio – Soft Việt Digital");
    ((System.Runtime.InteropServices.ComTypes.IPersistFile)link).Save(path,true);
   }finally{Release(link);}
   if(!Path.GetFullPath(ReadTarget(path)).Equals(Path.GetFullPath(target),StringComparison.OrdinalIgnoreCase))throw new IOException("Shortcut target verification failed: "+path);
  }
 }
}
