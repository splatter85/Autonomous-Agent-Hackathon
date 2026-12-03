"""Real .lnk exercise in a temporary desktop, run from the checkout root."""
from pathlib import Path
import tempfile,sys,subprocess,os
sys.path.insert(0,str(Path.cwd()/'setup'));import launch
with tempfile.TemporaryDirectory(prefix='desk-link-') as tmp:
 root=Path(tmp);desk=root/'Desk';desk.mkdir();desktop=root/'Fake Desktop';desktop.mkdir()
 links=launch.make_shortcuts(desk,True,desktop_dir=lambda:desktop)
 assert len(links)==4 and all(Path(x).is_file() for x in links)
 launch.make_shortcuts(desk,True,desktop_dir=lambda:desktop)
 f=next(x for x in map(Path,links) if x.parent==desktop and 'Stop' in x.name)
 env=dict(os.environ,TEST_LINK=str(f),TEST_CWD=str(root),TEST_EXE=sys.executable)
 subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',"$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:TEST_LINK);$s.TargetPath=$env:TEST_EXE;$s.WorkingDirectory=$env:TEST_CWD;$s.Arguments='owner-fixture';$s.Save()"],check=True, env=env)
 before={x:Path(x).read_bytes() for x in links}
 try:launch.make_shortcuts(desk,True,desktop_dir=lambda:desktop)
 except OSError:pass
 else:raise AssertionError('foreign link changed')
 assert all(Path(k).read_bytes()==v for k,v in before.items())
 print('PASS fresh and repeated installer-created Windows .lnk; conflicting sibling link refused before any batch overwrite. 4 temp links, no real desktop changes.')
