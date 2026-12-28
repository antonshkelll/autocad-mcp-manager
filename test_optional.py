from unittest.mock import patch
from pathlib import Path
import tempfile,subprocess
import integrations as i
with tempfile.TemporaryDirectory() as tmp:
    pf=Path(tmp)
    for rel in ['Autodesk/Revit 2021/Revit.exe','Autodesk/Revit 2021/RevitAPIUI.dll','Blender Foundation/Blender 4.5/blender.exe']:
        f=pf/rel
        f.parent.mkdir(parents=True,exist_ok=True)
        f.touch()
    def fake(cmd,*args):
        if str(cmd[0]).endswith('blender.exe'):raise subprocess.TimeoutExpired('blender',18)
        return b'12'
    with patch.object(i,'PF',pf),patch.object(i,'invoke',fake),patch.object(i,'revit',side_effect=TimeoutError),patch.object(i,'engine',side_effect=ImportError):
        status=i.probe()
        assert status['acad']=='Готов · слоёв 12'
        assert not any(status[k].startswith('Готов') for k in ('blender','ifc','revit'))
        print('SIMULATION OK',status)
