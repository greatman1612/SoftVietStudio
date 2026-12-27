using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
namespace SoftVietSetup {
 static class InstallerTransactionTests {
  static void Assert(bool value,string message){if(!value)throw new Exception(message);}
  static void NoCancel(){}
  static string Hash(string path){return Program.Hash(path);}
  static readonly Action<string> Silent=s=>{};
  static string Candidate(string root,string id){string p=Path.Combine(root,"versions",id,"venv-cpu","Scripts","pythonw.exe");Directory.CreateDirectory(Path.GetDirectoryName(p));File.WriteAllText(p,"fixture "+id);return p;}
  internal static int Run(string path){
   var report=new List<string>();string basePath=Path.GetFullPath(path);
   try{
    if(Directory.Exists(basePath)&&Directory.EnumerateFileSystemEntries(basePath).Any())return 2;
    Directory.CreateDirectory(basePath);string root=Path.Combine(basePath,"fixture"),folder=Path.Combine(basePath,"links");Directory.CreateDirectory(root);Directory.CreateDirectory(folder);
    string[] folders={folder};string state=Path.Combine(root,"installed.json"),legacy=Path.Combine(folder,"VieNeu Studio 2.lnk"),primary=Path.Combine(folder,"Soft Việt Studio.lnk");
    string foreign=Candidate(Path.Combine(basePath,"foreign"),"old"),old=Candidate(root,"legacy");
    ShortcutPlanner.Create(primary,foreign,"","",folder);string foreignHash=Hash(primary);
    ShortcutPlanner.Create(legacy,old,"","",folder);Assert(ShortcutPlanner.Owned(legacy,root),"legacy link ownership");Assert(!ShortcutPlanner.Owned(primary,root),"foreign link ownership");
    File.WriteAllText(state,"old-version");
    string prevLink=Hash(legacy),prevState=Hash(state);
    for(int i=1;i<=3;i++){
     string target=Candidate(root,"upgrade-"+i.ToString());var plan=ShortcutPlanner.Plan(folder,root,true);Assert(plan.Count==1&&plan[0]==legacy,"upgrade uses same legacy path");
     using(var tx=new ActivationTransaction(root,folders,Silent)){
      tx.AddGenerated(legacy,p=>ShortcutPlanner.Create(p,target,"--fixture","",folder));tx.AddText(state,"version-"+i.ToString());
      Assert(Hash(legacy)==prevLink&&Hash(state)==prevState,"pre-commit changes old shortcut or state");
      tx.Commit(NoCancel,null);
     }
     Assert(ShortcutPlanner.Owned(legacy,root)&&Hash(legacy)!=prevLink&&File.ReadAllText(state)=="version-"+i.ToString(),"activation did not update legacy shortcut and state");
     Assert(Hash(primary)==foreignHash&&!File.Exists(Path.Combine(folder,"Soft Việt Studio (mới).lnk")),"foreign link changed or duplicate created");
     prevLink=Hash(legacy);prevState=Hash(state);
    }
    report.Add("PASS 3 successive upgrades update same owned legacy shortcut; foreign/default untouched; old state untouched before verification.");
    string targetFail=Candidate(root,"failure");
    try{using(var tx=new ActivationTransaction(root,folders,Silent)){tx.AddGenerated(legacy,p=>ShortcutPlanner.Create(p,targetFail,"","",folder));tx.AddText(state,"failure");tx.Commit(NoCancel,i=>{if(i==1)throw new IOException("injected commit error");});}throw new Exception("expected commit failure");}
    catch(IOException ex){Assert(ex.Message=="injected commit error","wrong failure "+ex.Message);}
    Assert(Hash(legacy)==prevLink&&Hash(state)==prevState&&!Directory.Exists(ActivationTransaction.Pending(root)),"failure failed to restore shortcut/state");
    report.Add("PASS injected error after both replacements restores prior shortcut and installed.json byte-for-byte.");
    try{using(var tx=new ActivationTransaction(root,folders,Silent)){tx.AddGenerated(legacy,p=>ShortcutPlanner.Create(p,targetFail,"","",folder));tx.AddText(state,"cancel");int n=0;tx.Commit(()=>{if(++n==2)throw new OperationCanceledException("injected cancellation");},null);}throw new Exception("expected cancellation");}catch(OperationCanceledException){}
    Assert(Hash(legacy)==prevLink&&Hash(state)==prevState&&!Directory.Exists(ActivationTransaction.Pending(root)),"cancellation failed to restore activation");
    report.Add("PASS cancellation between replacements restores prior active state.");
    using(var tx=new ActivationTransaction(root,folders,Silent)){tx.AddGenerated(legacy,p=>ShortcutPlanner.Create(p,targetFail,"","",folder));tx.AddText(state,"crash");tx.ApplyForTest(0);tx.SimulateCrashForTest();}
    Assert(Hash(legacy)!=prevLink&&Hash(state)==prevState,"crash fixture incorrect");ActivationTransaction.Recover(root,folders,Silent);
    Assert(Hash(legacy)==prevLink&&Hash(state)==prevState,"crash recovery failed");report.Add("PASS next-run recovery restores interrupted activation from durable journal.");
    using(var tx=new ActivationTransaction(root,folders,Silent)){tx.AddGenerated(legacy,p=>ShortcutPlanner.Create(p,targetFail,"","",folder));tx.AddText(state,"committed-crash");tx.ApplyForTest(0);tx.ApplyForTest(1);tx.MarkCommittedForTest();}
    string finalLink=Hash(legacy);ActivationTransaction.Recover(root,folders,Silent);
    Assert(Hash(legacy)==finalLink&&File.ReadAllText(state)=="committed-crash","committed crash was rolled back incorrectly");report.Add("PASS commit marker prevents rollback of a successfully activated release after interruption.");
    // New activation artifact absent before commit: rollback must remove only the exact staged file, never other files.
    string absent=Path.Combine(folder,"Soft Việt Studio (mới).lnk");
    try{using(var tx=new ActivationTransaction(root,folders,Silent)){tx.AddGenerated(absent,p=>ShortcutPlanner.Create(p,targetFail,"","",folder));tx.AddText(state,"new-shortcut-failure");tx.Commit(NoCancel,i=>{if(i==0)throw new IOException("new-artifact-error");});}throw new Exception("expected new artifact error");}catch(IOException ex){Assert(ex.Message=="new-artifact-error","wrong new-artifact error");}
    Assert(!File.Exists(absent)&&Hash(primary)==foreignHash&&File.ReadAllText(state)=="committed-crash","rollback of new artifact failed");report.Add("PASS new shortcut rolled back without touching foreign link.");
    var layout=new InstallLayout(root);Directory.CreateDirectory(layout.Venv("gpu"));Directory.CreateDirectory(layout.Venv("cpu"));File.WriteAllText(Path.Combine(layout.Venv("gpu"),"failed.txt"),"failed");
    string privateData=Path.Combine(layout.Data,"user-file-fixture.txt");File.WriteAllText(privateData,"private fixture");
    Assert(layout.Venv("gpu")!=layout.Venv("cpu")&&Directory.Exists(layout.Venv("cpu")),"CPU fallback reused GPU venv");layout.RemoveFailedTree(layout.Venv("gpu"),Silent);
    Assert(!Directory.Exists(layout.Venv("gpu"))&&Directory.Exists(layout.Venv("cpu"))&&File.ReadAllText(privateData)=="private fixture","failed GPU cleanup touched other files");
    layout.RemoveFailedTree(layout.Release,Silent);Assert(!Directory.Exists(layout.Release)&&File.Exists(privateData)&&File.Exists(old),"candidate cleanup touched old release or data");
    report.Add("PASS distinct CPU/GPU paths, setup-owned failed candidate cleanup preserves prior program and private data.");
    // Production optional English policy: failure is nonfatal, cancellation is fatal, verified old engine is retained.
    string freshEnglish=Path.Combine(root,"versions","english-test","kokoro");Directory.CreateDirectory(freshEnglish);File.WriteAllText(Path.Combine(freshEnglish,"fixture-ready.json"),"partial");
    var failedEnglish=EnglishInstallPolicy.Prepare(true,null,freshEnglish,d=>{},d=>{throw new IOException("offline smoke failed");},NoCancel,Silent);
    Assert(failedEnglish.Warning&&!failedEnglish.Verified&&failedEnglish.Status=="unavailable"&&!Directory.Exists(failedEnglish.Root)&&File.Exists(Path.Combine(freshEnglish,"fixture-ready.json")),"optional English failure did not fail closed or deleted diagnostics");
    var retained=EnglishInstallPolicy.Prepare(true,legacy,freshEnglish,d=>{},d=>{throw new Exception("must not install if old runtime verifies");},NoCancel,Silent);
    Assert(retained.Verified&&!retained.Warning&&retained.Status=="existing_verified"&&retained.Root==legacy,"verified old English not retained");
    try{EnglishInstallPolicy.Prepare(true,null,freshEnglish,d=>{},d=>{throw new OperationCanceledException("stop");},NoCancel,Silent);throw new Exception("English cancellation swallowed");}catch(OperationCanceledException){}
    int cancelCheck=0;try{EnglishInstallPolicy.Prepare(true,null,freshEnglish,d=>{},d=>{throw new IOException("network");},()=>{if(++cancelCheck==2)throw new OperationCanceledException("cancelled while network failed");},Silent);throw new Exception("English concurrent cancellation swallowed");}catch(OperationCanceledException){}
    report.Add("PASS optional English failure warning with fail-closed unpopulated engine path; verified old English reused; explicit or concurrent cancellation aborts.");
    // Before durable journal, failed shortcut generation must leave current active files unchanged.
    try{using(var tx=new ActivationTransaction(root,folders,Silent)){tx.AddGenerated(legacy,stage=>{File.WriteAllText(stage,"partial stage");throw new IOException("shortcut-generation-error");});}throw new Exception("expected generator failure");}catch(IOException ex){Assert(ex.Message=="shortcut-generation-error","unexpected generator failure");}
    Assert(Hash(legacy)==finalLink&&File.ReadAllText(state)=="committed-crash"&&!Directory.Exists(ActivationTransaction.Pending(root)),"failed shortcut generation modified active state");
    report.Add("PASS staged shortcut generation failure never touches active shortcut/installed state; retry remains possible.");
    string viCandidate=Candidate(root,"vi-only-after-english-failure");
    using(var tx=new ActivationTransaction(root,folders,Silent)){
     tx.AddGenerated(legacy,stage=>ShortcutPlanner.Create(stage,viCandidate,"--device cpu","",folder));
     tx.AddText(state,"{\"verified\":true,\"english\":false,\"english_status\":\""+failedEnglish.Status+"\"}");tx.Commit(NoCancel,null);
    }
    Assert(ShortcutPlanner.Owned(legacy,root)&&File.ReadAllText(state).Contains("unavailable")&&File.Exists(old),"English optional failure blocked activation of usable verified candidate");
    report.Add("PASS Vietnamese verified candidate still activates after optional English failure; old program remains.");
    // External modification between an interruption and recovery: do not overwrite unknown content.
    string raceFolder=Path.Combine(basePath,"race-links"),raceRoot=Path.Combine(basePath,"race-root");Directory.CreateDirectory(raceFolder);Directory.CreateDirectory(raceRoot);
    string race=Path.Combine(raceFolder,"VieNeu Studio 2.lnk"),raceState=Path.Combine(raceRoot,"installed.json");File.WriteAllText(race,"old link");File.WriteAllText(raceState,"old state");string[] raceFolders={raceFolder};
    using(var tx=new ActivationTransaction(raceRoot,raceFolders,Silent)){tx.AddText(race,"new link");tx.AddText(raceState,"new state");tx.ApplyForTest(0);tx.SimulateCrashForTest();}
    File.WriteAllText(race,"external change");try{ActivationTransaction.Recover(raceRoot,raceFolders,Silent);throw new Exception("expected safe recovery refusal");}catch(IOException){}
    Assert(File.ReadAllText(race)=="external change"&&File.ReadAllText(raceState)=="old state"&&Directory.Exists(ActivationTransaction.Pending(raceRoot)),"recovery overwrote unknown change or discarded recovery journal");
    report.Add("PASS externally modified shortcut is never overwritten during recovery; pending journal preserved.");
    // Crash before transaction.id is complete, and no journal, is recoverable without touching active state.
    string orphanRoot=Path.Combine(basePath,"orphan-root");Directory.CreateDirectory(orphanRoot);
    string orphanState=Path.Combine(orphanRoot,"installed.json");File.WriteAllText(orphanState,"keep");
    foreach(string raw in new[]{null,"","broken-guid"}){
     string pending=ActivationTransaction.Pending(orphanRoot);Directory.CreateDirectory(pending);
     if(raw!=null)File.WriteAllText(Path.Combine(pending,"transaction.id"),raw);
     File.WriteAllText(Path.Combine(pending,"fixture-evidence.txt"),"preserve");
     ActivationTransaction.Recover(orphanRoot,folders,Silent);
     Assert(!Directory.Exists(pending)&&File.ReadAllText(orphanState)=="keep","unprepared ID recovery failed");
    }
    string[] archives=Directory.GetDirectories(Path.Combine(orphanRoot,".setup-activation-history"));
    Assert(archives.Length==3&&archives.All(p=>File.Exists(Path.Combine(p,"fixture-evidence.txt"))),"unprepared journal evidence not archived");
    string badPending=ActivationTransaction.Pending(orphanRoot);Directory.CreateDirectory(badPending);
    File.WriteAllText(Path.Combine(badPending,"transaction.id"),"");
    File.WriteAllText(Path.Combine(badPending,"journal.bin"),"malformed durable journal");
    try{ActivationTransaction.Recover(orphanRoot,folders,Silent);throw new Exception("malformed durable journal silently ignored");}catch(IOException){}
    Assert(Directory.Exists(badPending)&&File.ReadAllText(orphanState)=="keep","malformed journal lost");
    report.Add("PASS missing/empty/malformed unprepared transaction ID archived with evidence; malformed durable journal retained and fails explicitly.");

    string cleanRoot=Path.Combine(basePath,"cleanup-root"),cleanLinks=Path.Combine(basePath,"cleanup-links");Directory.CreateDirectory(cleanRoot);Directory.CreateDirectory(cleanLinks);
    File.WriteAllText(Path.Combine(cleanRoot,".softviet-install"),Program.Marker);
    string cleanState=Path.Combine(cleanRoot,"installed.json");string[] cleanFolders={cleanLinks};
    var names=new[]{"2.5.0-20261201-120000-000000000001","2.5.0-20261202-120000-000000000002","2.5.0-20261203-120000-000000000003","2.5.0-20261204-120000-000000000004","2.5.0-20261205-120000-000000000005","2.5.0-20261206-120000-000000000006","2.5.0-20261207-120000-000000000007","2.5.1-20261208-120000-000000000008","2.5.1-20261209-120000-000000000009","2.5.0-20261201-130000-000000000010"};
    var releases=names.Select(n=>Path.Combine(cleanRoot,"versions",n)).ToArray();
    foreach(string v in releases){Directory.CreateDirectory(Path.Combine(v,"app"));File.WriteAllText(Path.Combine(v,".setup-candidate"),Path.GetFileName(v));File.WriteAllText(Path.Combine(v,"app","vieneu_studio.py"),"fixture");}
    Directory.CreateDirectory(Path.Combine(releases[2],"runtime"));Directory.CreateDirectory(Path.Combine(releases[3],"kokoro-model"));File.WriteAllText(Path.Combine(releases[4],"unknown.txt"),"user data");File.WriteAllText(Path.Combine(releases[9],".setup-candidate"),"foreign");
    string dataRoot=Path.Combine(cleanRoot,"data");Directory.CreateDirectory(dataRoot);File.WriteAllText(Path.Combine(dataRoot,"private.wav"),"private");
    // Real CPython 3.13 pyvenv.cfg shape: the creation command contains the venv's own path;
    // the old implementation incorrectly protected a stale candidate from its own command.
    string externalPython=Path.Combine(cleanRoot,"external python fixture","python.exe");Directory.CreateDirectory(Path.GetDirectoryName(externalPython));File.WriteAllText(externalPython,"python fixture");
    string crossPython=Path.Combine(releases[5],"venv-gpu","Scripts","python.exe");
    Directory.CreateDirectory(Path.GetDirectoryName(crossPython));File.WriteAllText(crossPython,"cross fixture");
    Func<string,string,string> cfgText=(env,py)=>"home = "+Path.GetDirectoryName(py)+"\ninclude-system-site-packages = false\nversion = 3.13.17\nexecutable = "+py+"\ncommand = "+py+" -m venv "+env+"\n";
    Func<string,string,string,string> makeVenv=(r,kind,py)=>{
     string v=Path.Combine(r,kind),scripts=Path.Combine(v,"Scripts");Directory.CreateDirectory(scripts);
     File.WriteAllText(Path.Combine(scripts,"pythonw.exe"),"pythonw fixture");File.WriteAllText(Path.Combine(v,"pyvenv.cfg"),cfgText(v,py));return Path.Combine(scripts,"pythonw.exe");
    };
    makeVenv(releases[0],"venv-cpu",externalPython);
    makeVenv(releases[5],"venv-gpu",externalPython);
    makeVenv(releases[6],"venv-cpu",externalPython);
    makeVenv(releases[7],"venv-cpu",crossPython);
    Func<string,string,string> mkState=(r,k)=>new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(new Dictionary<string,object>{{"release_dir",r},{"app",Path.Combine(r,"app")},{"python",Path.Combine(r,"venv-cpu","Scripts","pythonw.exe")},{"kokoro_data_dir",k},{"data_dir",dataRoot}});
    File.WriteAllText(cleanState,mkState(releases[6],Path.Combine(releases[1],"kokoro")));
    using(var tx=new ActivationTransaction(cleanRoot,cleanFolders,Silent)){tx.AddText(cleanState,mkState(releases[7],Path.Combine(releases[1],"kokoro")));tx.Commit(NoCancel,null);}
    Func<string[]> refs=()=>new[]{Path.Combine(releases[5],"app","vieneu_studio.py")};
    var cleanupPlan=VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.Scan(cleanRoot,cleanFolders,refs));
    Assert(cleanupPlan.Count==10&&cleanupPlan.Count(x=>x.Deletable)==1&&cleanupPlan.Single(x=>x.Deletable).Path==releases[0],"cleanup plan protected incorrect releases");
    var noLive=VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.Scan(cleanRoot,cleanFolders,()=>new string[0]));
    Assert(noLive.Single(x=>x.Path==releases[0]).Deletable&&!noLive.Single(x=>x.Path==releases[5]).Deletable,"self command incorrectly protected old release or cross-runtime dependency lost");
    string activeCfg=Path.Combine(releases[7],"venv-cpu","pyvenv.cfg"),goodCfg=File.ReadAllText(activeCfg);
    foreach(string bad in new[]{null,"","home = relative\ncommand = unknown",goodCfg+"unknown = "+releases[0],goodCfg.Replace(" -m venv "," -m unsupported ")}){
     if(bad==null)File.Delete(activeCfg);else File.WriteAllText(activeCfg,bad);
     try{VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.Scan(cleanRoot,cleanFolders,refs));throw new Exception("missing/malformed active configuration accepted");}catch(IOException){}
    }
    File.WriteAllText(activeCfg,goodCfg);
    report.Add("PASS real pyvenv.cfg self-target ignored; cross-version runtime references protected independently of live links; missing or malformed active config blocks cleanup.");
    // A changed process reference after preview blocks the selected deletion.
    try{VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.DeleteSelected(cleanRoot,cleanFolders,()=>new[]{releases[0]},new[]{releases[0]}));throw new Exception("changed reference not protected");}catch(IOException){}
    try{VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.DeleteSelected(cleanRoot,cleanFolders,refs,new[]{releases[0],releases[7]}));throw new Exception("protected mixed selection accepted");}catch(IOException){}
    Assert(Directory.Exists(releases[0]),"unsafe selection deleted before validating all selected paths");
    // Junctions are detected before any traversal, even when an owned directory points outside.
    string link=Path.Combine(releases[0],"app","linked-user-data");
    using(var proc=System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("cmd.exe","/d /c mklink /J "+Program.Quote(link)+" "+Program.Quote(dataRoot)){UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true})){proc.WaitForExit();Assert(proc.ExitCode==0,"junction fixture creation failed");}
    Assert(!VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.Scan(cleanRoot,cleanFolders,refs)).Single(x=>x.Path==releases[0]).Deletable&&File.Exists(Path.Combine(dataRoot,"private.wav")),"linked path not protected");
    try{VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.DeleteSelected(cleanRoot,cleanFolders,refs,new[]{releases[0]}));throw new Exception("junction selection accepted");}catch(IOException){}
    Directory.Delete(link,false); // remove the fixture junction itself, never the target
    using(var locked=new FileStream(Path.Combine(releases[0],"app","vieneu_studio.py"),FileMode.Open,FileAccess.Read,FileShare.None)){
     try{VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.DeleteSelected(cleanRoot,cleanFolders,refs,new[]{releases[0]}));throw new Exception("locked release removal accepted");}catch(IOException){}
    }
    report.Add("PASS reparse junction and locked program file block deletion; external target/private audio untouched.");
    string deletion=VersionCleanup.WithLock(cleanRoot,()=>VersionCleanup.DeleteSelected(cleanRoot,cleanFolders,refs,new[]{releases[0]}));
    Assert(!Directory.Exists(releases[0])&&releases.Skip(1).All(Directory.Exists)&&File.ReadAllText(Path.Combine(dataRoot,"private.wav"))=="private","cleanup removed protected version or data");
    report.Add("PASS opt-in cleanup lists one unused program release only; protects active/previous/referenced/runtime/model/unknown/newer candidates; rejects changed or mixed selection; removes selected old version only; keeps private data.");
    report.Add("PASS original foreign shortcut hash retained across all scenarios.");
    File.WriteAllLines(Path.Combine(basePath,"transaction-self-test.txt"),report.ToArray(),new UTF8Encoding(false));return 0;
   }catch(Exception ex){try{File.WriteAllText(Path.Combine(basePath,"transaction-self-test-error.txt"),String.Join(Environment.NewLine,report.ToArray())+Environment.NewLine+ex,new UTF8Encoding(false));}catch{}return 3;}
  }
 }
}
