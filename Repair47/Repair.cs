// Compile with the two sealed update archives and Apply.py as embedded resources.
// The only interactive identity prompt, if needed, is Windows Run as different user.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Security.Principal;
using System.ServiceProcess;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

class Repair {
    const string Old = "9c64a9d34bb2fb02d7a819c38481122393163b565e9ba1271043cb37495a888c";
    const string Recent = "7d981b660e60f105691418d5d39ab037767dd1d38f8a553e577d05d261046d2e";
    static string Target = Encoding.ASCII.GetString(Resource("target")).Trim();
    static byte[] Resource(string name) {
        using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
        using (var m = new MemoryStream()) {s.CopyTo(m); return m.ToArray();}
    }
    static void Require(bool ok,string message) { if (!ok) throw new InvalidOperationException(message); }
    static string Hash(Stream s) {
        using(s) using (var h=SHA256.Create()) return BitConverter.ToString(h.ComputeHash(s)).Replace("-","").ToLowerInvariant();
    }
    static string FindRoot() {
        string local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string found=null;
        foreach(string path in Directory.GetDirectories(local,"CreaseGlobal*")){
            if(!File.Exists(Path.Combine(path,"FILES.sha256"))) continue;
            string id="CreaseGlobal43-"+Hash(new MemoryStream(Encoding.UTF8.GetBytes(path.ToLowerInvariant()))).Substring(0,16);
            using(var k=Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\"+id)){
                if(k==null)continue;
                string command="\""+Path.Combine(path,@"runtime\python.exe")+"\" -B \""+Path.Combine(path,"service43.py")+"\" --service";
                Require(command.Equals(k.GetValue("ImagePath") as string,StringComparison.OrdinalIgnoreCase),"Crease service path differs. No changes.");
                Require((int)k.GetValue("Start")==2,"Automatic startup is not configured. No changes.");
                using(var service=new ServiceController(id)) Require(service.Status==ServiceControllerStatus.Running,"The Crease service must already be running.");
                Require(found==null,"More than one Crease service found. No changes.");
                found=path;
            }
        }
        Require(found!=null,"Open this file on the server as the existing Crease Windows service user. Use Windows Run as different user if needed.");
        return found;
    }
    static void Plain(string path){
        Require((File.GetAttributes(path)&FileAttributes.ReparsePoint)==0,"Unexpected linked installation. No changes.");
    }
    static void Run() {
        Require(!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator),"Use the existing standard Crease service account. Hold Shift, right-click the file and select Run as different user.");
        string root=FindRoot();
        string manifest=Path.Combine(root,"FILES.sha256");
        Plain(root);Plain(manifest);
        string current=Hash(File.OpenRead(manifest));
        Require(current==Old||current==Recent||current==Target,"Unknown or newer build. Nothing was installed.");
        foreach(string row in File.ReadAllLines(manifest)) {
            string name=row.Substring(66).Replace('/','\\');
            string path=Path.GetFullPath(Path.Combine(root,name));
            Require(path.StartsWith(root+"\\",StringComparison.OrdinalIgnoreCase),"Invalid installation.");
            for(string p=path;p.Length>root.Length;p=Path.GetDirectoryName(p))Plain(p);
            Require(Hash(File.OpenRead(path))==row.Substring(0,64),"The installed files differ from the official package. Nothing was installed.");
        }
        if(current==Target){MessageBox.Show("The registered service folder already contains verified 20.27 files. Check running status under Software Updates.");return;}
        string program="BASE='"+current+"'\nTARGET='"+Target+"'\nPAYLOAD='"+Convert.ToBase64String(Resource(current==Old?"direct":"recent"))+"'\n"+Encoding.UTF8.GetString(Resource("apply"));
        var options=new ProcessStartInfo(Path.Combine(root,@"runtime\python.exe"),"-B -"){
            UseShellExecute=false,WorkingDirectory=root,CreateNoWindow=true,RedirectStandardInput=true
        };
        options.EnvironmentVariables.Remove("CREASE_DATA");
        options.EnvironmentVariables.Remove("PYTHONPATH");
        options.EnvironmentVariables.Remove("PYTHONHOME");
        using(var p=Process.Start(options)){
            using(var writer=p.StandardInput)writer.Write(program);
            p.WaitForExit();
            Require(p.ExitCode!=4,"The service rejected the update. Check rollback status in Software Updates.");
            Require(p.ExitCode==0,"Installation not confirmed. Check the service account, free disk space, and Software Updates before retrying.");
        }
        Require(FindRoot()==root && Hash(File.OpenRead(manifest))==Target,"Review the service and installed version.");
        MessageBox.Show("Crease Global v20.27 installed. Backup, application restart and private health verified. Open Software Updates for rollback.");
    }
    [STAThread] static void Main(){
        Application.EnableVisualStyles();
        using(var mutex=new System.Threading.Mutex(false,@"Local\CreaseRepair2027")){
            if(!mutex.WaitOne(0))return;
            var progress=new Form{Text="Crease Global v20.27",Width=485,Height=120,ControlBox=false,StartPosition=FormStartPosition.CenterScreen};
            progress.Controls.Add(new Label{Text="Verifying the service and signed update. Backup and restart can take several minutes. Please wait.",Dock=DockStyle.Fill,Padding=new Padding(15)});
            progress.Shown+=delegate {
                var worker=new System.ComponentModel.BackgroundWorker();
                worker.DoWork+=delegate {try{Run();}catch(InvalidOperationException e){MessageBox.Show(e.Message);}catch(Exception){MessageBox.Show("Check access to this service installation and its private backup. Installation not confirmed.");}};
                worker.RunWorkerCompleted+=delegate {progress.Close();};
                worker.RunWorkerAsync();
            };
            Application.Run(progress);
        }
    }
}
