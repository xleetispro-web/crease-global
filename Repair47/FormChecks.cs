using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;
using System.Reflection;
using System.Threading;
using System.IO;
class FormChecks {
 static Func<Action<string>,string> caseJob;
 static MethodInfo ctor;
 static int Verify(string outcome,string part) {
  int result=1;
  using (Form form=(Form)ctor.Invoke(null,new object[]{caseJob})) {
   form.ShowInTaskbar=false;
   form.Opacity=0;
   var done=form.Controls.OfType<Button>().Single();
   var labels=form.Controls.OfType<Label>().ToArray();
   var start=DateTime.UtcNow;
   var timer=new System.Windows.Forms.Timer{Interval=40};
   timer.Tick+=(s,e)=>{
    if((DateTime.UtcNow-start).TotalSeconds>8) {Console.WriteLine("Timed out"); Environment.Exit(2);}
    if(!done.Enabled)return;
    bool one=Application.OpenForms.Count==1;
    bool details=labels.Any(x=>x.Text.Contains(part)&&x.Visible&&x.Height>=TextRenderer.MeasureText(x.Text,x.Font,new Size(x.ClientSize.Width,2000),TextFormatFlags.WordBreak).Height);
    if(one&&details&&form.ControlBox&&form.Text.EndsWith(outcome))result=0;
    Console.WriteLine("Single window="+one+" Visible detail="+details+" "+form.Text);
    timer.Stop();form.Close();
   };
   timer.Start();Application.Run(form);timer.Dispose();
  }
  return result;
 }
 [STAThread] static int Main(string[] args){
  Application.EnableVisualStyles();
  var type=Assembly.LoadFile(Path.GetFullPath(args[0])).GetType("Repair");
  var flags=BindingFlags.NonPublic|BindingFlags.Static;
  ctor=type.GetMethod("Window",flags);
  caseJob=f=>{throw new InvalidOperationException("Administrator cannot install this update. No files changed. Use the existing Crease service account, or sign in to Crease Global and check Software Updates. Do not reset a Windows password.");};
  int errors=Verify("Update not confirmed","Administrator cannot");
  caseJob=f=>{f("Working");Thread.Sleep(60);throw new InvalidOperationException("The Windows account is wrong.");};
  errors+=Verify("Update not confirmed","wrong");
  caseJob=f=>{f("Working");Thread.Sleep(60);throw new IOException("sensitive file path");};
  errors+=Verify("Update not confirmed","Check access");
  caseJob=f=>{f("Working");Thread.Sleep(60);return "Checked offline test";};
  errors+=Verify("Check complete","Checked offline test");
  return errors;
 }
}
