"""Prepare a separate Windows startup task. Windows Task Scheduler owns the logon secret."""
import re,subprocess,sys,xml.etree.ElementTree as ET,os
from pathlib import Path
import supervisor as s,bootstrap,core,vault,tls_settings as tls
NS='http://schemas.microsoft.com/windows/2004/02/mit/task'
def template(sid):
    ET.register_namespace('',NS)
    def tag(name):return '{'+NS+'}'+name
    doc=ET.fromstring(s.xml(sid))
    tr=doc.find(tag('Triggers'));tr.clear()
    boot=ET.SubElement(tr,tag('BootTrigger'))
    ET.SubElement(boot,tag('Enabled')).text='true'
    ET.SubElement(boot,tag('Delay')).text='PT1M'
    doc.find('.//'+tag('LogonType')).text='Password'
    config=doc.find(tag('Settings'))
    ET.SubElement(config,tag('StartWhenAvailable')).text='true'
    retry=ET.SubElement(config,tag('RestartOnFailure'))
    ET.SubElement(retry,tag('Interval')).text='PT2M'
    ET.SubElement(retry,tag('Count')).text='5'
    return ET.tostring(doc,encoding='utf-16',xml_declaration=True)
def check():
    root=core.ROOT;base=root/'private'
    if sys.getwindowsversion().product_type==1 or base!=core.DATA or not (base/'server35.flag').is_file():
        raise ValueError('Prepare this only on the paired Windows Server profile.')
    bootstrap.verify_app();bootstrap.prepare_data(audit_only=True)
    if not vault.read(base/'owner.dpapi'):raise ValueError('Initialize the dedicated account first.')
    gw=tls.load(base)
    if not gw.secure:raise ValueError('Enable private HTTPS first.')
    gw.validate()
    if (base/'monitor.stop').exists():raise ValueError('Review the existing monitor stop marker before enabling startup.')
    raw=subprocess.check_output([str(s.SYSTEM/'whoami.exe'),'/user','/fo','csv','/nh'])
    sid=re.search(rb'S-1-[0-9-]+',raw)[0].decode()
    dest=base/'CreaseGlobal-Startup.xml'
    with dest.open('xb')as fp:fp.write(template(sid))
    print('Prepared',dest)
    print('Import in Task Scheduler with this same standard Windows account. Confirm no duplicate tasks before enabling.')
if __name__=='__main__':
    try:check()
    except ValueError as e:print(e);sys.exit(1)
    except Exception as e:print('Startup preparation held.',type(e).__name__);sys.exit(1)
