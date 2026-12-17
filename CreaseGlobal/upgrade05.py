"""Optional, local, same-Windows-account migration of a stopped 0.4 private profile."""
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
import hashlib,sqlite3,shutil,os,sys,time
import bootstrap,backup,supervisor,conditions,condition_ledger,tls_settings
from backup import check
ROOT=Path(__file__).resolve().parent
V04='4538dc162f50741bee079e0df79865a81fdd04f6b8e7104ccba089908eb02ba2'
def duplicate(source,root):
    source=source.resolve(strict=True);root=root.resolve(strict=True)
    old=source/'private';dest=root/'private'
    check(source!=root and not root.is_relative_to(source) and not source.is_relative_to(root),'Choose a separate folder.')
    check(not dest.exists() and not dest.is_symlink() and not dest.is_junction(),'Use a new installation without a private folder.')
    check(not (old/tls_settings.REVIEW).exists(),'Complete any previous restore review first.')
    before=backup.inventory(old)
    head=backup.validate(old)
    with TemporaryDirectory(dir=root,prefix='stage-') as d:
        new=Path(d)/'private'
        new.mkdir()
        backup.protect(new)
        for name,info in before.items():
            if info is None:(new/name).mkdir(exist_ok=True)
            else:
                check(not (old/name).is_symlink() and not (old/name).is_junction())
                shutil.copyfile(old/name,new/name)
                check(tls_settings.sha(old/name)==tls_settings.sha(new/name),'Copy verification failed.')
        check(backup.inventory(old)==before,'The previous installation changed during the copy.')
        check(backup.validate(new)==head,'Ledger differs after copy.')
        with closing(sqlite3.connect(new/'crease.db')) as c:
            conditions.init(c)
            condition_ledger.init(c)
            with c:
                c.execute("update settings set value=0 where key='daily_requests'")
                c.execute("insert into audit values(?,?,?,?)",(time.time(),'migration','upgrade','0.4 to 0.5 · retained ledger, polling disabled'))
        check(backup.validate(new)==head,'Ledger differs after migration.')
        (new/tls_settings.REVIEW).write_text('0.5 migration · '+head['head']+'\n',encoding='utf8')
        new.rename(dest)
    return head
def main():
    bootstrap.prepare()
    value=input('Full path of the stopped 0.4 CreaseGlobal application folder: ').strip().strip('"')
    check(Path(value).is_absolute() and not value.startswith(('\\\\','//')),'Choose a local drive.')
    source=Path(value).resolve(strict=True)
    check(tls_settings.sha(source/'FILES.sha256')==V04,'The old application manifest does not match the verified 0.4 release.')
    with supervisor.exclusive(),supervisor.exclusive(source):
        bootstrap.verify_app(source)
        print('Copied and verified ledger',duplicate(source,ROOT))
    print('No applications started. Review old accounts, permissions and incoming files before Review restore.cmd.')
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,sqlite3.Error,bootstrap.SetupError) as e:
        print('Migration stopped.',str(e)[:160]);sys.exit(1)
