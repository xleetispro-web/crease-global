// One-shot maintenance for the single Crease private instance. No command-line paths.
using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.ServiceProcess;
using System.Windows.Forms;
using System.Reflection;
using System.Diagnostics;
using System.ComponentModel;
using Microsoft.Win32;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Security.Principal;

sealed class Recovery : ServiceBase {
    const string BaseHash="a085660e02b7dc4dc6629d740ce5b1f84e23ae911fa6b3d4b4f5a1445c503de9";
    const string Target="ad95db4dd85c36ebd8c5c8dab3ec1e2f9116f71eb4c4ddcca002839b18c72752";
    static readonly string Parent=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"CreaseGlobal30"),
        Root=Path.Combine(Parent,"CreasePrivate30"), Owner=Path.Combine(Parent,"Owner"),
        Python=Path.Combine(Root,@"runtime\python.exe"), Self=Assembly.GetExecutingAssembly().Location,
        Id="CreaseGlobal43-"+Hash(Encoding.UTF8.GetBytes(Root.ToLowerInvariant())).Substring(0,16),
        Host=Path.Combine(Owner,"CreaseMaintenance51.exe"),
        Result=Path.Combine(Root,"maintenance51.txt"),
        Normal="\""+Python+"\" -B \""+Path.Combine(Root,"service43.py")+"\" --service",
        Special="\""+Host+"\" --maintenance";
    static void Check(bool ok,string message){if(!ok)throw new InvalidOperationException(message);}
    static string Hex(byte[] b){return BitConverter.ToString(b).Replace("-","").ToLowerInvariant();}
    static string Hash(byte[] b){using(var sha=SHA256.Create())return Hex(sha.ComputeHash(b));}
    static string Digest(string path){using(var s=File.OpenRead(path))using(var sha=SHA256.Create())return Hex(sha.ComputeHash(s));}
    static void Regular(string path){
        for(string p=path;p!=null;p=Path.GetDirectoryName(p))
            Check((File.GetAttributes(p)&FileAttributes.ReparsePoint)==0,"Unexpected filesystem link.");
    }
    static byte[] Resource(string key){
        using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream(key))
        using(var stream=new MemoryStream()){input.CopyTo(stream);return stream.ToArray();}
    }
    static void Save(string name,byte[] b){
        string file=Path.Combine(Owner,name);
        if(!File.Exists(file))using(var stream=new FileStream(file,FileMode.CreateNew,FileAccess.Write,FileShare.None)){
            stream.Write(b,0,b.Length);stream.Flush(true);}
        Regular(file);Check(Digest(file)==Hash(b),"Different maintenance package already present.");
    }
    static string Inspect(){
        using(var k=Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\"+Id)){
            Check(k!=null && (int)k.GetValue("Start")==2 && (int)k.GetValue("Type")==16 &&
                String.Equals((string)k.GetValue("ObjectName"),@"NT SERVICE\"+Id,StringComparison.OrdinalIgnoreCase),
                "Service registration or identity mismatch.");
            string p=(string)k.GetValue("ImagePath");
            Check(p==Normal || p==Special,"Unexpected service startup command.");return p;
        }
    }
    static void Manifest(string root,string hash,bool all){
        string file=Path.Combine(root,"FILES.sha256");Regular(file);
        var bytes=File.ReadAllBytes(file);
        Check(Hash(bytes)==hash,"Installation or staging digest mismatch.");
        if(all)foreach(var raw in Encoding.UTF8.GetString(bytes).Split('\n')){
            string line=raw.TrimEnd('\r');if(line.Length==0)continue;
            string f=Path.GetFullPath(Path.Combine(root,line.Substring(66)));
            Check(f.StartsWith(root+"\\",StringComparison.OrdinalIgnoreCase),"Unexpected application path.");
            Regular(f);Check(Digest(f)==line.Substring(0,64),"Application files differ.");
        }
    }
    [DllImport("advapi32.dll",SetLastError=true,CharSet=CharSet.Unicode)] static extern IntPtr OpenSCManager(string pc,string db,uint access);
    [DllImport("advapi32.dll",SetLastError=true,CharSet=CharSet.Unicode)] static extern IntPtr OpenService(IntPtr h,string n,uint access);
    [DllImport("advapi32.dll",SetLastError=true,CharSet=CharSet.Unicode)] static extern bool ChangeServiceConfig(IntPtr h,uint type,uint start,uint err,string path,string group,IntPtr tag,string deps,string account,string password,string display);
    [DllImport("advapi32.dll")] static extern bool CloseServiceHandle(IntPtr h);
    static void Mode(bool repair){
        string desired=repair?Special:Normal;
        if(Inspect()==desired)return;
        IntPtr scm=OpenSCManager(null,null,1),handle=IntPtr.Zero;
        try{
            if(scm==IntPtr.Zero)throw new Win32Exception();
            handle=OpenService(scm,Id,2);if(handle==IntPtr.Zero)throw new Win32Exception();
            if(!ChangeServiceConfig(handle,uint.MaxValue,uint.MaxValue,uint.MaxValue,desired,null,IntPtr.Zero,null,null,null,null))throw new Win32Exception();
            Check(Inspect()==desired,"Could not verify startup command.");
        }finally{if(handle!=IntPtr.Zero)CloseServiceHandle(handle);if(scm!=IntPtr.Zero)CloseServiceHandle(scm);}
    }
    static bool Admin(){return new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator);}
    static void RunService(){
        string result="Stopped before maintenance.";
        try{
            Check(!Admin() && String.Equals(Self,Host,StringComparison.OrdinalIgnoreCase) && String.Equals(WindowsIdentity.GetCurrent().Name,@"NT SERVICE\"+Id,StringComparison.OrdinalIgnoreCase),"Identity mismatch.");
            for(int i=0;i<60 && Inspect()!=Normal;i++)Thread.Sleep(500);
            Check(Inspect()==Normal,"Original registration required.");
            Manifest(Root,BaseHash,true);
            foreach(string name in new[]{"Maintenance51.py","transition51.json"}){
                string path=Path.Combine(Owner,name);Regular(path);
                Check(Digest(path)==Hash(Resource(name)),"Maintenance content mismatch.");
            }
            var info=new ProcessStartInfo(Python,"-I -B \""+Path.Combine(Owner,"Maintenance51.py")+"\"");
            info.WorkingDirectory=Root;info.UseShellExecute=false;info.CreateNoWindow=true;
            info.RedirectStandardOutput=true;info.RedirectStandardError=true;info.EnvironmentVariables.Remove("CREASE_DATA");
            using(var p=Process.Start(info)){
                var output=p.StandardOutput.ReadToEndAsync();var errors=p.StandardError.ReadToEndAsync();
                p.WaitForExit();
                var last=output.Result.Trim().Split('\n').Last().Trim();
                result=(last.StartsWith("Stopped at ")||last.StartsWith("Confirmed 20.31,"))&&last.Length<=170?last:"Maintenance stopped. Check the protected profile.";
            }
        }catch(Exception e){result="Maintenance held. "+Details(e);}
        try{using(var stream=new FileStream(Result,FileMode.CreateNew,FileAccess.Write,FileShare.Read))
            using(var w=new StreamWriter(stream))w.WriteLine(result);}catch{}
    }
    readonly ManualResetEvent done=new ManualResetEvent(false);
    Recovery(){ServiceName=Id;AutoLog=false;CanStop=true;}
    protected override void OnStart(string[] args){
        new Thread(delegate(){RunService();done.Set();Stop();}).Start();
    }
    protected override void OnStop(){while(!done.WaitOne(3000))RequestAdditionalTime(15000);}
    static string Details(Exception ex){
        var w=ex.GetBaseException() as Win32Exception;
        return w!=null?"Windows error "+w.NativeErrorCode:ex.GetType().Name;
    }
    static bool WaitFor(Func<ServiceControllerStatus> read,ServiceControllerStatus expected,int count,Action delay){
        for(int i=0;i<count;i++){
            if(read()==expected)return true;
            delay();
        }
        return read()==expected;
    }
    static ServiceControllerStatus ReadStatus(ServiceController sc){sc.Refresh();return sc.Status;}
    static void Transition(Action action,Func<ServiceControllerStatus> read,ServiceControllerStatus expected,int seconds,Action delay){
        // SCM can finish a fast transition even if the control reply fails.
        Exception problem=null;
        try{action();}catch(InvalidOperationException e){problem=e;}catch(Win32Exception e){problem=e;}
        if(WaitFor(read,expected,seconds*4,delay))return;
        throw new InvalidOperationException("Service did not reach "+expected+" ("+read()+"). "+
            (problem==null?"Timed out.":Details(problem)));
    }
    static void MoveService(ServiceController sc,bool run,int seconds){
        Transition(delegate{if(run)sc.Start();else sc.Stop();},()=>ReadStatus(sc),
            run?ServiceControllerStatus.Running:ServiceControllerStatus.Stopped,seconds,()=>Thread.Sleep(250));
    }
    static void EnsureStarted(ServiceController sc){
        Mode(false);
        if(ReadStatus(sc)==ServiceControllerStatus.StopPending)
            sc.WaitForStatus(ServiceControllerStatus.Stopped,TimeSpan.FromMinutes(3));
        if(ReadStatus(sc)==ServiceControllerStatus.Stopped)MoveService(sc,true,240);
        sc.WaitForStatus(ServiceControllerStatus.Running,TimeSpan.FromMinutes(4));
        Check(Inspect()==Normal,"Verify normal startup.");
    }
    static void Maintain(Action stop,Action work,Action restore){
        try{stop();work();}finally{restore();}
    }
    static void Rehearse(){
        const ServiceControllerStatus up=ServiceControllerStatus.Running,down=ServiceControllerStatus.Stopped;
        int ticks=0;
        Transition(()=>{throw new InvalidOperationException("Stop",new Win32Exception(1062));},
            ()=>ticks<2?ServiceControllerStatus.StopPending:down,down,2,()=>ticks++);
        Check(ticks==2,"Delayed stop not recognized.");
        bool failed=false,restored=false,worked=false;
        try{
            Maintain(()=>Transition(()=>{throw new Win32Exception(5);},()=>up,down,1,()=>{}),
                ()=>worked=true,()=>restored=true);
        }catch(InvalidOperationException ex){failed=ex.Message.Contains("Windows error 5");}
        Check(restored && failed && !worked,"Failed stop changed the service target.");
        restored=false;
        try{Maintain(()=>{},()=>{throw new InvalidOperationException();},()=>restored=true);}
        catch(InvalidOperationException){}
        Check(restored,"Recovery was skipped.");
    }
    static string Apply(){
        Check(Admin(),"Use Run as administrator on the Crease server.");
        Regular(Root);Regular(Owner);
        Check(File.ReadAllText(Path.Combine(Owner,"instance.v1")).Trim()==Id,"Instance mismatch.");
        using(var sc=new ServiceController(Id)){
            Check(sc.DependentServices.Length==0,"Cannot stop dependent services.");
            if(Inspect()==Special){
                Mode(false);
                sc.WaitForStatus(ServiceControllerStatus.Stopped,TimeSpan.FromMinutes(10));
                EnsureStarted(sc);
                return "Original startup target restored. Check service status.";
            }
            Check(ReadStatus(sc)==ServiceControllerStatus.Running || ReadStatus(sc)==ServiceControllerStatus.Stopped,"Wait for the service to settle.");
            Manifest(Root,BaseHash,true);
            Manifest(Path.Combine(Root,"staging31"),Target,false);
            Save("CreaseMaintenance51.exe",File.ReadAllBytes(Self));
            Save("Maintenance51.py",Resource("Maintenance51.py"));Save("transition51.json",Resource("transition51.json"));
            if(File.Exists(Result)){Regular(Result);File.Move(Result,Result+"."+DateTime.UtcNow.Ticks);}
            Maintain(delegate{
                if(ReadStatus(sc)!=ServiceControllerStatus.Stopped)MoveService(sc,false,180);
            },delegate{
                Check(ReadStatus(sc)==ServiceControllerStatus.Stopped && Inspect()==Normal,"Service not offline.");
                Manifest(Root,BaseHash,true);
                Mode(true);
                try{MoveService(sc,true,60);}
                finally{Mode(false);}
                sc.WaitForStatus(ServiceControllerStatus.Stopped,TimeSpan.FromMinutes(10));
            },()=>EnsureStarted(sc));
            Check(File.Exists(Result),"No recovery result. Check the original service.");Regular(Result);
            var text=File.ReadAllText(Result).Trim();
            if(text.StartsWith("Confirmed 20.31,") && Digest(Path.Combine(Root,"FILES.sha256"))==Target){
                Manifest(Root,Target,true);return "Crease 20.31 running. Original service target restored.\n"+text;
            }
            return "Startup restored. Confirm the running version.\n"+text;
        }
    }
    [STAThread]static void Main(string[] args){
        if(args.Length==1 && args[0]=="--maintenance"){ServiceBase.Run(new Recovery());return;}
        if(args.Length==1 && args[0]=="--self-test"){
            Check(Hash(Resource("Maintenance51.py")).Length==64 && Encoding.UTF8.GetString(Resource("transition51.json")).Contains(Target),"Build failed.");
            Rehearse();Environment.ExitCode=0;return;
        }
        if(args.Length!=0)return;
        Application.EnableVisualStyles();
        if(MessageBox.Show("Retry the approved Crease 20.31 update? Only the private Crease service will stop. Its startup command returns to normal before backup. Allow several minutes.","Crease maintenance",MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes)return;
        var f=new Form{Text="Crease Global 20.31",Width=540,Height=205,StartPosition=FormStartPosition.CenterScreen,ControlBox=false};
        var l=new Label{Dock=DockStyle.Fill,Padding=new Padding(20),Text="Checking files, protected backup and service health. Please wait."};f.Controls.Add(l);
        f.Shown+=async delegate{try{l.Text=await System.Threading.Tasks.Task.Run(()=>Apply());}
            catch(Exception e){l.Text="Recovery stopped. "+e.Message+" "+Details(e);}finally{f.ControlBox=true;}};
        Application.Run(f);
    }
}
