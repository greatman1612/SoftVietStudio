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
    report.Add("PASS original foreign shortcut hash retained across all scenarios.");
    File.WriteAllLines(Path.Combine(basePath,"transaction-self-test.txt"),report.ToArray(),new UTF8Encoding(false));return 0;
   }catch(Exception ex){try{File.WriteAllText(Path.Combine(basePath,"transaction-self-test-error.txt"),String.Join(Environment.NewLine,report.ToArray())+Environment.NewLine+ex,new UTF8Encoding(false));}catch{}return 3;}
  }
 }
}
