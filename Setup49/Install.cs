using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Net.NetworkInformation;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Security.Principal;
using System.ServiceProcess;
using System.Text;
using System.Windows.Forms;
using System.Threading;
using System.Threading.Tasks;

internal static partial class Install {
    const string Release="20.30", Url="https://127.0.0.1:9443/admin";
    static string Parent=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"CreaseGlobal30");
    static string Root=Path.Combine(Parent,"CreasePrivate30"), Owner=Path.Combine(Parent,"Owner");
    static string Home=Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
    static string Old=Path.Combine(Path.GetPathRoot(Parent),@"Users\CreaseSvc\AppData\Local\CreaseGlobal-20.23-Server");
    static string Name="CreaseGlobal43-"+Hash(Encoding.UTF8.GetBytes(Root.ToLowerInvariant())).Substring(0,16);
    static string Command="\""+Root+"\\runtime\\python.exe\" -B \""+Root+"\\service43.py\" --service";
    static readonly string[] Pins=Text("pins").Trim().Split('\n').Select(x=>x.Trim()).ToArray();
    static string Hex(byte[] bytes){return BitConverter.ToString(bytes).Replace("-","").ToLowerInvariant();}
    static string Hash(byte[] data){using(var s=SHA256.Create())return Hex(s.ComputeHash(data));}
    static string Hash(Stream data){using(var s=SHA256.Create())return Hex(s.ComputeHash(data));}
    static string FileHash(string p){using(var f=File.OpenRead(p))return Hash(f);}
    static void Check(bool value,string error){if(!value)throw new InvalidOperationException(error);}
    static void Normal(string path){
        for(var p=new DirectoryInfo(path);p!=null;p=p.Parent)
            Check((File.GetAttributes(p.FullName)&FileAttributes.ReparsePoint)==0,"Unexpected link in "+path);
    }
    static Stream Resource(string key){return Assembly.GetExecutingAssembly().GetManifestResourceStream(key);}
    static string Text(string key){using(var sr=new StreamReader(Resource(key)))return sr.ReadToEnd();}
    static void Save(Stream input,string destination){
        using(input)using(var output=new FileStream(destination,FileMode.CreateNew,FileAccess.Write,FileShare.None)){
            input.CopyTo(output);output.Flush(true);
        }
    }
    static void PrivateFolder(string path){
        var acl=new DirectorySecurity();acl.SetAccessRuleProtection(true,false);
        foreach(string id in new[]{"S-1-5-18","S-1-5-32-544"})
            acl.AddAccessRule(new FileSystemAccessRule(new SecurityIdentifier(id),FileSystemRights.FullControl,
                InheritanceFlags.ContainerInherit|InheritanceFlags.ObjectInherit,PropagationFlags.None,AccessControlType.Allow));
        Check(!Directory.Exists(path)&&!File.Exists(path),"Destination exists. Use the installed setup controls.");
        Directory.CreateDirectory(path,acl);Normal(path);
    }
    static void Grant(string path,SecurityIdentifier sid,FileSystemRights access,bool inherit){
        var acl=Directory.GetAccessControl(path);
        acl.AddAccessRule(new FileSystemAccessRule(sid,access,inherit?
            InheritanceFlags.ContainerInherit|InheritanceFlags.ObjectInherit:InheritanceFlags.None,
            PropagationFlags.None,AccessControlType.Allow));
        Directory.SetAccessControl(path,acl);
    }
    static string Pem(string label,byte[] raw){
        return "-----BEGIN "+label+"-----\r\n"+Convert.ToBase64String(raw,Base64FormattingOptions.InsertLineBreaks)+"\r\n-----END "+label+"-----\r\n";
    }
    static void Certificate(string folder){
        using(var key=new RSACng(3072)){
            var csr=new CertificateRequest("CN=Crease Private 30",key,HashAlgorithmName.SHA256,RSASignaturePadding.Pkcs1);
            var san=new SubjectAlternativeNameBuilder();san.AddIpAddress(IPAddress.Loopback);
            csr.CertificateExtensions.Add(san.Build());
            csr.CertificateExtensions.Add(new X509BasicConstraintsExtension(false,false,0,true));
            csr.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.DigitalSignature|X509KeyUsageFlags.KeyEncipherment,true));
            csr.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(new OidCollection{new Oid("1.3.6.1.5.5.7.3.1")},true));
            using(var cert=csr.CreateSelfSigned(DateTimeOffset.UtcNow.AddMinutes(-10),DateTimeOffset.UtcNow.AddDays(365))){
                File.WriteAllBytes(Path.Combine(folder,"server.cer"),cert.RawData);
                File.WriteAllText(Path.Combine(folder,"server.pem"),Pem("CERTIFICATE",cert.RawData),Encoding.ASCII);
                File.WriteAllText(Path.Combine(folder,"server.key"),Pem("PRIVATE KEY",key.Key.Export(CngKeyBlobFormat.Pkcs8PrivateBlob)),Encoding.ASCII);
                File.WriteAllText(Path.Combine(folder,"leaf.sha256"),Hash(cert.RawData));
            }
        }
    }
    static void Trust(){
        var file=Path.Combine(Owner,"server.cer");Normal(file);
        Check(FileHash(file)==File.ReadAllText(Path.Combine(Owner,"leaf.sha256")),"Certificate changed");
        using(var cert=new X509Certificate2(file)){
            Check(!cert.HasPrivateKey && cert.Subject=="CN=Crease Private 30","Unexpected certificate");
            if(MessageBox.Show("Trust this private HTTPS leaf for the signed-in Windows user only?\n127.0.0.1:9443\nSHA256 "+Hash(cert.RawData)+"\nExpiry "+cert.NotAfter.ToShortDateString()+
                "\nNo global CA, firewall, DNS or public site changes.","Crease HTTPS",MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes)return;
            using(var store=new X509Store(StoreName.Root,StoreLocation.CurrentUser)){
                store.Open(OpenFlags.ReadWrite);store.Add(cert);
            }
        }
    }
    [DllImport("advapi32.dll",CharSet=CharSet.Unicode,SetLastError=true)]static extern IntPtr OpenSCManager(string machine,string database,int access);
    [DllImport("advapi32.dll",CharSet=CharSet.Unicode,SetLastError=true)]static extern IntPtr CreateService(IntPtr scm,string name,string display,uint access,uint type,uint start,uint error,string command,string group,IntPtr tag,string deps,string account,string password);
    [DllImport("advapi32.dll",SetLastError=true)]static extern bool CloseServiceHandle(IntPtr handle);
    [DllImport("advapi32.dll",CharSet=CharSet.Unicode,SetLastError=true)]static extern bool ChangeServiceConfig2(IntPtr handle,int level,ref Failure failure);
    [DllImport("advapi32.dll",CharSet=CharSet.Unicode,SetLastError=true)]static extern bool ChangeServiceConfig2(IntPtr handle,int level,ref int flag);
    [StructLayout(LayoutKind.Sequential)]struct Failure { public int reset;public IntPtr reboot,command;public int count;public IntPtr actions; }
    static void RequireWin(bool ok){if(!ok)throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());}
    static void Register(){
        var scm=OpenSCManager(null,null,3);RequireWin(scm!=IntPtr.Zero);
        var h=IntPtr.Zero;
        try{
            h=CreateService(scm,Name,"Crease Global 20.30 Private",0x13,16,2,1,Command,null,IntPtr.Zero,null,@"NT SERVICE\"+Name,null);
            RequireWin(h!=IntPtr.Zero);
            var sid=(SecurityIdentifier)new NTAccount("NT SERVICE",Name).Translate(typeof(SecurityIdentifier));
            Grant(Parent,sid,FileSystemRights.ReadAndExecute,false);
            Grant(Owner,sid,FileSystemRights.ReadAndExecute,true);
            Grant(Root,sid,FileSystemRights.Modify,true);
            var f=new Failure{reset=86400,count=4,actions=Marshal.AllocHGlobal(32)};
            try{
                Marshal.Copy(new int[]{1,5000,1,15000,1,60000,0,0},0,f.actions,8);
                RequireWin(ChangeServiceConfig2(h,2,ref f));int flag=1;
                RequireWin(ChangeServiceConfig2(h,4,ref flag));
            }finally{Marshal.FreeHGlobal(f.actions);}
        }finally{if(h!=IntPtr.Zero)CloseServiceHandle(h);CloseServiceHandle(scm);}
    }
    static void Start(){
        using(var s=new ServiceController(Name)){
            if(s.Status==ServiceControllerStatus.Stopped)s.Start();
            s.WaitForStatus(ServiceControllerStatus.Running,TimeSpan.FromMinutes(4));
        }
    }
    static string Target(string name){
        Check(!Path.IsPathRooted(name)&&!name.Contains("..")&&!name.Contains(':')&&!name.Contains('\\'),"Unexpected member");
        string p=Path.GetFullPath(Path.Combine(Root,name));
        Check(p.StartsWith(Root+"\\",StringComparison.OrdinalIgnoreCase),"Unexpected member");
        Directory.CreateDirectory(Path.GetDirectoryName(p));return p;
    }
    static void Extract(){
        using(var payload=Resource("app")){
            Check(Hash(payload)==Pins[0],"Runtime package failed its pin.");payload.Position=0;
            using(var z=new ZipArchive(payload,ZipArchiveMode.Read))foreach(var e in z.Entries)Save(e.Open(),Target(e.FullName));
        }
        Check(FileHash(Path.Combine(Root,"FILES.sha256"))==Pins[1],"Manifest hash failed.");
        var pack=Path.Combine(Home,"CreaseGlobal-Assets30.zip");
        var inventory=Text("assets").Trim().Split('\n');
        bool fallback=File.Exists(pack);
        using(var z=fallback?ZipFile.OpenRead(pack):null){
            int reused=0,restored=0;
            foreach(var line in inventory){
                string name=line.Substring(66).Trim(),sha=line.Substring(0,64),to=Target(name),from=Path.Combine(Old,name);
                if(File.Exists(from)){Normal(from);Check(FileHash(from)==sha,"Different source asset. Reconcile first: "+name);
                    Save(File.OpenRead(from),to);reused++;}
                else{
                    Check(fallback&&z.GetEntry(name)!=null,"Matching offline CreaseGlobal-Assets30.zip required: "+name);
                    var entry=z.GetEntry(name);Check(entry.Length<=500000000,"Asset too large");
                    Save(entry.Open(),to);restored++;
                }
                Check(FileHash(to)==sha,"Asset verification failed: "+name);
            }
            Report("Immutable files verified. Existing "+reused+", offline pack "+restored+".");
        }
        foreach(string line in File.ReadLines(Path.Combine(Root,"FILES.sha256")))
            Check(FileHash(Target(line.Substring(66)))==line.Substring(0,64),"Installed file differs: "+line.Substring(66));
        using(var z=new ZipArchive(Resource("proxy"),ZipArchiveMode.Read)){
            foreach(string n in new[]{"caddy.exe","LICENSE","README.md"})
                Save(z.GetEntry(n).Open(),Path.Combine(Owner,n));
        }
        Check(FileHash(Path.Combine(Owner,"caddy.exe"))=="2622e239c79df700b0eb92cbd950d1edee365e155a7859f358f0e55f002df591","Gateway pin mismatch");
        Save(Resource("proof"),Path.Combine(Owner,"proof.json"));
    }
    static void Prepare(){
        Check(Environment.Is64BitProcess,"Windows x64 required.");
        Normal(Path.GetDirectoryName(Parent));
        foreach(var ep in IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners())
            Check(!new[]{9443,9765,9766}.Contains(ep.Port),"Private staging port in use. No changes.");
        Check(new DriveInfo(Path.GetPathRoot(Parent)).AvailableFreeSpace>3L*1024*1024*1024,"At least 3 GiB free required.");
        PrivateFolder(Parent);PrivateFolder(Root);PrivateFolder(Owner);
        Snapshot();
        Report("Checking payload, runtime, models and data.");
        Extract();Certificate(Owner);
        File.WriteAllText(Path.Combine(Owner,"instance.v1"),Name);
        File.WriteAllText(Path.Combine(Owner,"provision"),Release);
        Register();Report("Private automatic service registered. Starting with the virtual account.");
        Start();
        Report("Service running. No traffic switched. Choose Private HTTPS, then Windows code and Open admin.");
    }
    static void Code(){
        using(var s=new ServiceController(Name))Check(s.Status==ServiceControllerStatus.Running,"Start the service first");
        var bytes=new byte[32];using(var rng=RandomNumberGenerator.Create())rng.GetBytes(bytes);
        var salt=Hex(bytes.Skip(8).ToArray());
        var code=(BitConverter.ToUInt64(bytes,0)%100000000).ToString("D8");
        string file=Path.Combine(Owner,"factor.sha256");
        File.WriteAllText(file,DateTimeOffset.UtcNow.ToUnixTimeSeconds()+"|"+salt+"|"+Hash(Encoding.ASCII.GetBytes(salt+"|"+code)),Encoding.ASCII);
        MessageBox.Show("Enter this once in the private Crease browser within three minutes.\n\n"+code+"\n\nNever share this code. Keep your new passphrase for sensitive changes.","Windows owner approval");
    }
    static TextBox log;
    static void Report(string msg){
        File.AppendAllText(Path.Combine(Parent,"Setup.log"),DateTime.UtcNow.ToString("s")+"Z "+msg+Environment.NewLine);
        if(log!=null)log.BeginInvoke((Action)(()=>log.AppendText(msg+Environment.NewLine)));
    }
    static void Inspect(){
        using(var s=new ServiceController(Name)){
            Report("Service "+Name+"  "+s.Status);
            using(var k=Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\"+Name)){
                Check(k!=null&&(string)k.GetValue("ImagePath")==Command&&(int)k.GetValue("Start")==2&&
                    String.Equals((string)k.GetValue("ObjectName"),@"NT SERVICE\"+Name,StringComparison.OrdinalIgnoreCase),"Check service binding.");
            }
        }
        var client=new WebClient(){Proxy=null};
        using(client){Report("Local health "+client.DownloadString("https://127.0.0.1:9443/health"));}
    }
    [STAThread]static int Main(string[] args){
        Application.EnableVisualStyles();
        if(!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator)){
            MessageBox.Show("Use Run as administrator on the verified new setup. No old account password is required.");return 2;
        }
        var form=new Form{Text="Crease Global | Private server 20.30",Width=750,Height=440,StartPosition=FormStartPosition.CenterScreen};
        var controls=new FlowLayoutPanel{Dock=DockStyle.Top,Height=90,Padding=new Padding(7)};
        log=new TextBox{Dock=DockStyle.Fill,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical};
        form.Controls.Add(log);form.Controls.Add(controls);
        log.Text="A new private installation uses its own service, data and ports. Existing websites stay online.\r\n"+
            "Keep this utility for setup and Windows verification. Never enter a Windows password in the app.\r\n"+Parent+"\r\n";
        bool busy=false;
        form.FormClosing+=(o,e)=>{if(busy)e.Cancel=true;};
        Action<string,Action,bool> add=(title,doIt,background)=>{
            var b=new Button{Text=title,AutoSize=true,Height=34};
            b.Click+=async (o,e)=>{
                if(busy)return;busy=true;controls.Enabled=false;
                try{
                    if(title=="1. Install separately"&&MessageBox.Show("Create a new automatic Windows service and a protected backup? The existing installation will stay online.","Crease",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
                    if(background)await Task.Run(doIt);else doIt();
                }catch(Exception ex){log.AppendText("Stopped: "+ex.Message+"\r\n");
                    var diag=Path.Combine(Root,"startup49.txt");
                    if(File.Exists(diag))log.AppendText(File.ReadAllText(diag).Substring(0,Math.Min(240,File.ReadAllText(diag).Length))+"\r\n");}
                finally{busy=false;controls.Enabled=true;}
            };
            controls.Controls.Add(b);
        };
        add("1. Install separately",Prepare,true);
        add("2. Private HTTPS",Trust,false);
        add("3. Windows code",Code,false);
        add("4. Open admin",()=>Process.Start(Url),false);
        add("Check service",Inspect,true);
        add("Start service",Start,true);
        Application.Run(form);return 0;
    }
}
