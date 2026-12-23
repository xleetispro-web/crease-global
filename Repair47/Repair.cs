// Compile with the three sealed update archives and Apply.py as embedded resources.
// No Windows credentials are accepted by this program. Use the existing service identity.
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
    const string Prior = "6f49d1eec16ace3f3ba43d922d162263dec9619371852273a0a40f37388bd387";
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
    static string Run(Action<string> show) {
        Require(!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator),"Administrator cannot install this update. No files changed. Use the existing Crease service account, or sign in to Crease Global and check Software Updates. Do not reset a Windows password.");
        show("Checking the installed Windows service and its startup folder.");
        string root=FindRoot();
        show("Checking the installed release files.");
        string manifest=Path.Combine(root,"FILES.sha256");
        Plain(root);Plain(manifest);
        string current=Hash(File.OpenRead(manifest));
        Require(current==Old||current==Recent||current==Prior||current==Target,"Unknown or newer build. Nothing was installed.");
        foreach(string row in File.ReadAllLines(manifest)) {
            string name=row.Substring(66).Replace('/','\\');
            string path=Path.GetFullPath(Path.Combine(root,name));
            Require(path.StartsWith(root+"\\",StringComparison.OrdinalIgnoreCase),"Invalid installation.");
            for(string p=path;p.Length>root.Length;p=Path.GetDirectoryName(p))Plain(p);
            Require(Hash(File.OpenRead(path))==row.Substring(0,64),"The installed files differ from the official package. Nothing was installed.");
        }
        if(current==Target)return "The service folder already contains verified 20.28 files. Check the running version under Software Updates.";
        string program="BASE='"+current+"'\nTARGET='"+Target+"'\nPAYLOAD='"+Convert.ToBase64String(Resource(current==Old?"direct":current==Prior?"prior":"recent"))+"'\n"+Encoding.UTF8.GetString(Resource("apply"));
        var options=new ProcessStartInfo(Path.Combine(root,@"runtime\python.exe"),"-B -"){
            UseShellExecute=false,WorkingDirectory=root,CreateNoWindow=true,RedirectStandardInput=true
        };
        options.EnvironmentVariables.Remove("CREASE_DATA");
        options.EnvironmentVariables.Remove("PYTHONPATH");
        options.EnvironmentVariables.Remove("PYTHONHOME");
        show("Checking the owner profile and signed package. If eligible, the service will verify its backup and restart the application. Allow several minutes.");
        using(var p=Process.Start(options)){
            using(var writer=p.StandardInput)writer.Write(program);
            p.WaitForExit();
            Require(p.ExitCode!=3,"Timed out waiting for the service. Check Software Updates before retrying.");
            Require(p.ExitCode!=4,"The service rejected the update. Check rollback status in Software Updates.");
            Require(p.ExitCode==0,"Installation not confirmed. Check the service account, free disk space, and Software Updates before retrying.");
        }
        Require(FindRoot()==root && Hash(File.OpenRead(manifest))==Target,"Review the service and installed version.");
        return "Crease Global v20.28 installed. Backup, application restart and private health verified. Open Software Updates for rollback.";
    }
    // All progress and results belong to one UI window. Worker threads never open dialogs.
    internal static Form Window(Func<Action<string>,string> job) {
        var form=new Form{Text="Crease Global v20.28 - Update",Width=540,Height=230,ControlBox=false,StartPosition=FormStartPosition.CenterScreen,Padding=new Padding(18)};
        form.MinimumSize=form.Size;
        var heading=new Label{Text="Checking Windows account",Dock=DockStyle.Top,Height=32};
        heading.Font=new System.Drawing.Font(heading.Font,System.Drawing.FontStyle.Bold);
        var body=new Label{Text="No changes have been made.",Dock=DockStyle.Fill,AutoEllipsis=false};
        var close=new Button{Text="Close",Dock=DockStyle.Bottom,Enabled=false,Height=32};
        form.Controls.Add(body);form.Controls.Add(heading);form.Controls.Add(close);
        close.Click+=delegate {form.Close();};
        form.FormClosing+=(sender,e)=>{if(!close.Enabled && e.CloseReason==CloseReason.UserClosing)e.Cancel=true;};
        var elapsed=System.Diagnostics.Stopwatch.StartNew();
        var timer=new Timer{Interval=1000};
        timer.Tick+=delegate {form.Text="Crease Global v20.28 - Checking ("+(int)elapsed.Elapsed.TotalSeconds+" s)";};
        form.Shown+=delegate {
            var worker=new System.ComponentModel.BackgroundWorker{WorkerReportsProgress=true};
            worker.ProgressChanged+=(sender,e)=>{heading.Text="In progress";body.Text=(string)e.UserState;};
            worker.DoWork+=(sender,e)=>{e.Result=job(msg=>worker.ReportProgress(0,msg));};
            worker.RunWorkerCompleted+=(sender,e)=>{
                timer.Stop();
                bool ok=e.Error==null;
                heading.Text=ok?"Check complete":"Update not confirmed";
                form.Text="Crease Global v20.28 - "+heading.Text;
                body.Text=ok?(string)e.Result:e.Error is InvalidOperationException?e.Error.Message:
                    "Check access to the service and its backup in Software Updates. No password is needed in this window.";
                close.Enabled=true;
                form.ControlBox=true;
                close.Focus();
                worker.Dispose();
            };
            timer.Start();
            worker.RunWorkerAsync();
        };
        form.FormClosed+=delegate {timer.Dispose();};
        return form;
    }
    [STAThread] static void Main(){
        Application.EnableVisualStyles();
        System.Threading.Mutex guard=null;
        bool acquired=false;
        try {
            try {
                guard=new System.Threading.Mutex(false,@"Local\CreaseRepair2027");
                try {acquired=guard.WaitOne(0);}
                catch(System.Threading.AbandonedMutexException){acquired=true;}
            } catch(UnauthorizedAccessException) {}
            if(!acquired) {
                MessageBox.Show("Another Crease repair window may already be open. Check the taskbar for its result. No second update was started.","Crease Global v20.28");
                return;
            }
            using(var form=Window(Run))Application.Run(form);
        } finally {
            if(acquired)guard.ReleaseMutex();
            if(guard!=null)guard.Dispose();
        }
    }
}
