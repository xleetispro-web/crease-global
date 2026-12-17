@echo off
cd /d "%~dp0"
runtime\python.exe -B -c "import json,urllib.request as u; v=json.load(u.urlopen('https://pypi.org/pypi/waitress/3.0.2/json',timeout=15))['vulnerabilities']; print('PyPI advisories for Waitress 3.0.2:',[x['id'] for x in v]);raise SystemExit(bool(v))"
if errorlevel 1 echo Check failed or advisories present. Review before use.
pause

