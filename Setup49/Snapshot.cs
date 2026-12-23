using System;
using System.IO;
using System.Text;
using System.Runtime.InteropServices;
using System.Threading;
using System.Linq;
using Microsoft.Win32;

internal static partial class Install {
    const string SQL="winsqlite3.dll";
    [DllImport(SQL)] static extern int sqlite3_open_v2(byte[] file,out IntPtr db,int flags,IntPtr vfs);
    [DllImport(SQL)] static extern int sqlite3_close(IntPtr db);
    [DllImport(SQL)] static extern IntPtr sqlite3_backup_init(IntPtr dest,string destName,IntPtr src,string srcName);
    [DllImport(SQL)] static extern int sqlite3_backup_step(IntPtr ctx,int pages);
    [DllImport(SQL)] static extern int sqlite3_backup_finish(IntPtr ctx);
    [DllImport(SQL)] static extern int sqlite3_prepare_v2(IntPtr db,byte[] sql,int length,out IntPtr stmt,IntPtr tail);
    [DllImport(SQL)] static extern int sqlite3_step(IntPtr stmt);
    [DllImport(SQL)] static extern IntPtr sqlite3_column_text16(IntPtr stmt,int column);
    [DllImport(SQL)] static extern int sqlite3_finalize(IntPtr stmt);
    static byte[] U8(string v){return Encoding.UTF8.GetBytes(v+"\0");}
    static string Scalar(IntPtr db,string sql){
        IntPtr s=IntPtr.Zero;
        try{
            Check(sqlite3_prepare_v2(db,U8(sql),-1,out s,IntPtr.Zero)==0,"SQLite review failed");
            int result=sqlite3_step(s);
            if(result==101)return "";
            Check(result==100,"Could not read snapshot.");
            return Marshal.PtrToStringUni(sqlite3_column_text16(s,0));
        }finally{if(s!=IntPtr.Zero)sqlite3_finalize(s);}
    }
    static void CopyDB(string from,string dest){
        IntPtr old=IntPtr.Zero,copy=IntPtr.Zero;
        try{
            Normal(from);
            Check(!File.Exists(dest),"Recovery file already exists.");
            Check(sqlite3_open_v2(U8(from),out old,1,IntPtr.Zero)==0,"Read-only database inaccessible.");
            Check(sqlite3_open_v2(U8(dest),out copy,6,IntPtr.Zero)==0,"Recovery target unavailable.");
            Scalar(old,"pragma trusted_schema=off");Scalar(copy,"pragma trusted_schema=off");
            IntPtr b=sqlite3_backup_init(copy,"main",old,"main");
            Check(b!=IntPtr.Zero,"SQLite backup unavailable");
            try{
                int result=0;
                for(int i=0;i<1500;i++){
                    result=sqlite3_backup_step(b,256);
                    if(result==101)break;
                    if(result==5||result==6)Thread.Sleep(50);else Check(result==0,"SQLite backup interrupted.");
                }
                Check(result==101,"Database busy. Wait before staging a new snapshot.");
            }finally{sqlite3_backup_finish(b);}
            Check(Scalar(copy,"pragma integrity_check")=="ok","Recovery integrity check failed");
            foreach(var t in new[]{"predictions","outcomes","live_decisions","runs","results","fits","models","candidates"}){
                if(Scalar(copy,"select count(*) from sqlite_master where type='table' and name='"+t+"'")=="1")
                    Report(Path.GetFileName(from)+" "+t+" rows archived "+Scalar(copy,"select count(*) from "+t));
            }
            if(Path.GetFileName(from)=="crease.db"){
                Check(Scalar(copy,"select count(*) from live_controls where cap=9000 and alert=80")=="1",
                    "Old site budget differs. Review before migration.");
                Check(Scalar(copy,"select count(*) from limits43 where ceiling<>9000 or gemini<>500")=="0",
                    "Review previous approved allocations before migration.");
            }
        }finally{if(old!=IntPtr.Zero)sqlite3_close(old);if(copy!=IntPtr.Zero)sqlite3_close(copy);}
        Report("Verified private recovery copy "+Path.GetFileName(dest)+" "+FileHash(dest));
    }
    static void Snapshot(){
        if(!Directory.Exists(Old)){Report("Clean installation. No readable previous service folder detected.");return;}
        Normal(Old);
        string manifest=Path.Combine(Old,"FILES.sha256");Normal(manifest);
        Check(FileHash(manifest)=="9c64a9d34bb2fb02d7a819c38481122393163b565e9ba1271043cb37495a888c","Existing manifest is not the reviewed v20.23 baseline.");
        using(var k=Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\CreaseGlobal43-4169423bb5fbc529")){
            Check(k!=null,"Review the previous service registration.");
            string expected="\""+Old+"\\runtime\\python.exe\" -B \""+Old+"\\service43.py\" --service";
            Check(String.Equals((string)k.GetValue("ImagePath"),expected,StringComparison.OrdinalIgnoreCase),"Previous service target differs");
            Report("Old service "+k.GetValue("ObjectName")+" "+expected+" start="+k.GetValue("Start"));
        }
        int n=0;
        foreach(string line in File.ReadLines(manifest)){
            string file=Path.Combine(Old,line.Substring(66));Normal(file);
            Check(FileHash(file)==line.Substring(0,64),"Existing file differs. Review "+Path.GetFileName(file));n++;
        }
        Report("Previous signed baseline matches "+n+" application files.");
        string source=Path.Combine(Old,"private"),dest=Path.Combine(Parent,"Recovery");
        PrivateFolder(dest);
        foreach(string name in new[]{"crease.db","learning28.db","six29.db","players33.db","research34.db","evolution35.db","training35.db","deep36.db","memory37.db","meta42.db"}){
            var path=Path.Combine(source,name);
            if(File.Exists(path))CopyDB(path,Path.Combine(dest,name));
            else if(name=="crease.db")Report("Protected previous database unavailable. Old profile preserved.");
        }
        Report("Recovery snapshots are offline. No credential, role, billing history or private provider setting was activated.");
    }
}
