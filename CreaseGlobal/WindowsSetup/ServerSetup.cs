// Native Windows launcher for the sealed 20.23 release. Requires .NET Framework 4.8.
// Does not register a service, call a provider, change execution policy or expose a port.
using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Management;
using System.Net;
using System.Net.NetworkInformation;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;
using System.Security.Principal;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using Microsoft.Win32;

internal static class ServerSetup {
    const string CodePin = "df50b1af1f54a06941d2930e030badeb3e1c6431141de4b2dcbff47ab1c95fa9";
    const string HistPin = "e14689ac85ea1d50a29cae07abc0c3fcf26e77ebbc811b3e4e21dcbdbb4c1adc";
    const string PitchPin = "7444381c4d296fe06c1fe1e06d00191447c0185150dd74573b80bc7bd9a773e3";
    static readonly string Home = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
    static readonly string Local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static readonly WindowsIdentity Identity = WindowsIdentity.GetCurrent();
    static bool Elevated() {
        return new WindowsPrincipal(Identity).IsInRole(WindowsBuiltInRole.Administrator)
          || Identity.Groups.Any(s=>s.Value=="S-1-5-32-544") || Identity.IsSystem || Identity.IsAnonymous;
    }
    static void Require(bool pass,string why) { if(!pass) throw new InvalidDataException(why); }
    static void Normal(string path) {
        Require((File.GetAttributes(path)&FileAttributes.ReparsePoint)==0,"Link or junction in setup path.");
    }
    static void Parent(string path) {
        Require(Path.IsPathRooted(path)&&!path.StartsWith(@"\\")&&new DriveInfo(Path.GetPathRoot(path)).DriveType==DriveType.Fixed,"Use a local fixed drive.");
        for(var folder=new DirectoryInfo(path);folder!=null;folder=folder.Parent)Normal(folder.FullName);
    }
    static string Hash(Stream file) {
        using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(file)).Replace("-","").ToLowerInvariant();
    }
    static Stream Resource(string name) {
        var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
        Require(stream!=null,"Missing resource "+name);return stream;
    }
    static void CopyNew(Stream from,string to) {
        using(var file=new FileStream(to,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
            from.CopyTo(file);file.Flush(true);
        }
    }
    static void Payload(string path) {
        using(var src=Resource("app")) {
            Require(Hash(src)==CodePin,"Unexpected application hash.");src.Position=0;
            var seen=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            using(var zip=new ZipArchive(src,ZipArchiveMode.Read)) {
                long count=0;
                foreach(var e in zip.Entries) {
                    if(e.FullName=="START HERE.md")continue;
                    Require(e.FullName.StartsWith("CreaseGlobal/",StringComparison.Ordinal),"Unexpected application root.");
                    var name=e.FullName.Substring("CreaseGlobal/".Length);
                    Require(seen.Add(name)&&name.Split('/').All(t=>Regex.IsMatch(t,@"\A[A-Za-z0-9_ .()+@-]+\z")&&t.TrimEnd(' ','.')==t&&!t.Equals("private",StringComparison.OrdinalIgnoreCase)),"Unsupported release path.");
                    count=checked(count+e.Length);Require(count<268435456&&seen.Count<5000,"Release exceeds size limits.");
                    string to=Path.GetFullPath(Path.Combine(path,name));
                    Require(to.StartsWith(path+@"\",StringComparison.OrdinalIgnoreCase),"Invalid release path.");
                    Directory.CreateDirectory(Path.GetDirectoryName(to));
                    using(var entry=e.Open())CopyNew(entry,to);
                }
            }
            Require(seen.Contains("runtime/python.exe")&&seen.Contains("Deploy43.cmd"),"Incomplete package.");
        }
    }
    static void Import(string folder,string name,string pin) {
        string path=Path.Combine(Home,name);
        Require(File.Exists(path),"Place "+name+" next to this setup program.");
        Normal(path);
        using(var data=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read)) {
            Require(data.Length<=536870912&&Hash(data)==pin,"Damaged or different release of "+name);
            data.Position=0;CopyNew(data,Path.Combine(folder,name));
        }
    }
    static void SecureDirectory(string path) {
        Require(!Directory.Exists(path)&&!File.Exists(path),"Destination already exists.");
        DirectorySecurity acl=new DirectorySecurity();
        acl.SetAccessRuleProtection(true,false);
        foreach(string sid in new string[]{Identity.User.Value,"S-1-5-18","S-1-5-32-544"})
            acl.AddAccessRule(new FileSystemAccessRule(new SecurityIdentifier(sid),FileSystemRights.FullControl,
                InheritanceFlags.ObjectInherit|InheritanceFlags.ContainerInherit,PropagationFlags.None,AccessControlType.Allow));
        Directory.CreateDirectory(path,acl);Normal(path);
        Require(Directory.GetAccessControl(path).AreAccessRulesProtected,"Private ACL was not applied.");
    }
    static void Check(string path) {
        var info=new ProcessStartInfo(Path.Combine(path,@"runtime\python.exe"),"-I -B ..\\CheckPayload.py "+CodePin);
        info.WorkingDirectory=path;info.UseShellExecute=false;info.CreateNoWindow=true;
        info.RedirectStandardOutput=true;
        info.EnvironmentVariables.Remove("CREASE_DATA");info.EnvironmentVariables["CREASE_OFFLINE"]="1";
        using(var p=Process.Start(info)) {
            if(!p.WaitForExit(240000)) {p.Kill();p.WaitForExit();throw new TimeoutException("Timed out verifying databases.");}
            Console.Write(p.StandardOutput.ReadToEnd());
            Require(p.ExitCode==0,"Release verification failed. Nothing was activated.");
        }
    }
    static void Show(string name,bool ok) { Console.WriteLine((ok?"PASS  ":"HOLD  ")+name); }
    static void Probe() {
        Console.WriteLine("Crease Global 20.23 | Local checks only\n");
        Show("Non-administrator Windows account",!Elevated());
        try {
            using(var query=new ManagementObjectSearcher("SELECT ProductType,BuildNumber,TotalVisibleMemorySize FROM Win32_OperatingSystem"))
                foreach(ManagementObject os in query.Get()) {
                    Show("Windows Server 2025 or newer",Convert.ToInt32(os["ProductType"])==3&&Convert.ToInt32(os["BuildNumber"])>=26100);
                    Console.WriteLine("INFO  Visible memory: {0:N0} MiB",Convert.ToInt64(os["TotalVisibleMemorySize"])/1024);
                }
        } catch { Console.WriteLine("HOLD  Unable to read Windows build."); }
        try {
            const string ts=@"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Terminal Server";
            Show("RDP disabled or NLA configured",Convert.ToInt32(Registry.GetValue(ts,"fDenyTSConnections",0))==1||
                Convert.ToInt32(Registry.GetValue(ts+@"\WinStations\RDP-Tcp","UserAuthentication",0))==1);
            Show("No non-loopback listener on internal application ports",!IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners()
                .Any(e=>(e.Port==8443||e.Port==8765||e.Port==8766)&&!IPAddress.IsLoopback(e.Address)));
            var path=Path.Combine(Environment.SystemDirectory,@"WindowsPowerShell\v1.0\powershell.exe");
            var ps=new ProcessStartInfo(path,"-NoProfile -NonInteractive -Command Get-ExecutionPolicy");
            ps.UseShellExecute=false;ps.RedirectStandardOutput=true;ps.CreateNoWindow=true;
            ps.EnvironmentVariables["PSModulePath"]=Path.Combine(Path.GetDirectoryName(path),"Modules");
            using(var p=Process.Start(ps)){
                if(!p.WaitForExit(10000)) {p.Kill();throw new TimeoutException();}
                string policy=p.StandardOutput.ReadToEnd().Trim();
                Require(p.ExitCode==0 && Regex.IsMatch(policy,@"\A[A-Za-z]+\z"),"Policy unavailable.");
                Console.WriteLine("INFO  Windows PowerShell policy: "+policy);
                if(policy=="Restricted"||policy=="AllSigned")Console.WriteLine("HOLD  Hosting43.ps1 needs an approved script policy or trusted signature.");
            }
        } catch { Console.WriteLine("HOLD  Windows network or policy check unavailable."); }
        Console.WriteLine("HOLD  Public access remains closed. Complete Deploy43.cmd on the target host.");
    }
    static void Stage(bool rehearsal) {
        Parent(Home);Parent(Local);
        string dest=Path.Combine(Local,"CreaseGlobal-20.23-Server");
        if(!rehearsal) {
            Require(!Elevated(),"Run setup under a dedicated standard Windows identity.");
            Require(!Directory.Exists(dest)&&!File.Exists(dest),"Existing installation preserved. Use its Deploy43.cmd.");
        }
        Require(new DriveInfo(Path.GetPathRoot(Local)).AvailableFreeSpace>=2147483648L,"At least 2 GiB free staging space required.");
        string temp=Path.Combine(Local,"CreaseStage-"+Guid.NewGuid().ToString("N"));
        SecureDirectory(temp);
        try {
            string app=Path.Combine(temp,"CreaseGlobal");
            Directory.CreateDirectory(app);
            Import(temp,"CreaseGlobal-Data.zip",HistPin);
            Import(app,"pitch-profiles.sqlite",PitchPin);
            Payload(app);
            foreach(var n in new string[]{"CheckPayload.py","SHA256SUMS.txt","Windows-20.23-signature.json"})
                using(var f=Resource(n)) CopyNew(f,Path.Combine(temp,n));
            Check(app);
            SecureDirectory(Path.Combine(app,"private"));
            using(File.Create(Path.Combine(app,@"private\server35.flag"))) {}
            // Explicitly protect the final root when it leaves its private parent.
            var acl=Directory.GetAccessControl(app);acl.SetAccessRuleProtection(true,true);Directory.SetAccessControl(app,acl);
            Require(Directory.GetAccessControl(app).AreAccessRulesProtected,"Private root protection unavailable.");
            string target=rehearsal?Path.Combine(temp,"Trial"):dest;
            Directory.Move(app,target);
            Console.WriteLine(rehearsal?"PASS  Rehearsal completed. No persistent install.":"PASS  Inference-only staging complete. Open "+Path.Combine(dest,"Deploy43.cmd"));
        } finally {
            // The setup process owns this disposable random directory, never an existing installation.
            Parent(temp);
            if(Path.GetDirectoryName(temp)==Local&&Regex.IsMatch(Path.GetFileName(temp),@"\ACreaseStage-[0-9a-f]{32}\z"))
                Directory.Delete(temp,true);
        }
    }
    public static int Main(string[] args) {
        bool interactive=args.Length==0;int code=0;
        try {
            Probe();
            if(interactive)Stage(false);
            else if(args.Length==1&&args[0]=="--rehearse")Stage(true);
            else Require(args.Length==1&&args[0]=="--check","Use --check or --rehearse.");
        } catch(Exception e) { Console.WriteLine("HELD  "+e.Message);code=1; }
        if(interactive&&!Console.IsInputRedirected){Console.WriteLine("Press Enter to close.");Console.ReadLine();}
        return code;
    }
}
