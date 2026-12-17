"""Stage an optional, non-elevated installation without touching private user data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import sys

import bootstrap


ROOT=Path(__file__).resolve().parent
PRODUCT='CreaseGlobal-0.5'


def verify(folder):
    bootstrap.verify_app(folder)
    for name,expected in bootstrap.data_manifest(folder).items():
        bootstrap.check(bootstrap.member(folder,name),expected)


def install(source=ROOT, *, open_folder=True):
    base=os.environ.get('LOCALAPPDATA')
    if not base or not Path(base).is_absolute() or not Path(base).is_dir():
        raise bootstrap.SetupError('Your Windows Local AppData folder is unavailable.')
    folder=Path(base).resolve()
    dest=bootstrap.member(folder,PRODUCT)
    if dest.exists():
        raise bootstrap.SetupError(f'{dest} already exists. Open its Start.cmd or use another fresh '
                                   'portable folder. Existing installations are unchanged.')
    files=bootstrap.verify_app(source)
    print('New private installation folder',dest)
    if input('Type INSTALL and press Enter to continue, or press Enter to cancel. ').strip()!='INSTALL':
        print('Installation cancelled. Nothing was copied.')
        return
    with TemporaryDirectory(prefix='crease-setup-',dir=folder) as temp:
        stage=Path(temp)/PRODUCT
        stage.mkdir()
        for name in [*files,'FILES.sha256']:
            target=bootstrap.member(stage,name)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(bootstrap.member(source,name),target)
        bootstrap.verify_app(stage)
        bootstrap.prepare_data(source,stage)
        verify(stage)
        if dest.exists():
            raise bootstrap.SetupError('Another installation already exists. It was left unchanged.')
        stage.rename(dest)
    print('Installation verified. Double-click Start.cmd in',dest)
    if open_folder:
        try:
            os.startfile(dest)
        except OSError:
            print('Open the installation folder manually.')
    return dest


def main():
    try:
        if sys.argv[1:]==['--verify']:
            bootstrap.prepare(ROOT)
            print('Application and databases match the supplied checksums.')
        elif not sys.argv[1:]:
            install()
        else:
            raise bootstrap.SetupError('Unsupported installation command.')
    except bootstrap.ERRORS as exc:
        print('Installation stopped.',exc)
        return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
