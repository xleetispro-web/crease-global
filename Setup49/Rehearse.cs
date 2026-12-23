using System;
using System.IO;
using System.Security.Principal;

internal static partial class Install {
    internal static int Stage(string target,string snapshot) {
        Check(!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator),"Non-elevated test only");
        Parent=Path.GetFullPath(target);
        Check(Path.GetFileName(Parent)=="CreaseGlobal30"&&!Directory.Exists(Parent),"Use an empty rehearsal folder");
        Root=Path.Combine(Parent,"CreasePrivate30"); Owner=Path.Combine(Parent,"Owner");
        Directory.CreateDirectory(Root);Directory.CreateDirectory(Owner);
        Old=Path.Combine(Parent,"absent");
        Extract();
        Certificate(Owner);
        File.WriteAllText(Path.Combine(Owner,"instance.v1"),"fixture");
        File.WriteAllText(Path.Combine(Owner,"provision"),Release);
        if(snapshot!="skip")CopyDB(snapshot,Path.Combine(Parent,"snapshot.db"));
        Console.WriteLine("Verified launch resources, offline data, installed files and local certificate.");
        return 0;
    }
}
internal class Rehearsal {
    static int Main(string[] args){return Install.Stage(args[0],args[1]);}
}
