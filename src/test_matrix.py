"""Simulate optional programs while exercising the manager and real JSON configuration."""
import os,sys,tempfile,itertools,json
from pathlib import Path
from unittest.mock import patch,AsyncMock
import integrations
src=Path(__file__).parent.resolve()
code=(src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0]
with tempfile.TemporaryDirectory() as td:
    folder=Path(td)
    cfg=folder/'claude.json'
    sys.argv=['check','apply',str(cfg),'com']
    env={'__file__':str(folder/'manager.py')}
    try:
        exec(code,env)
        states=[]
        env.update(say=lambda s:None,record=lambda *a:None,finish=lambda s,t:states.append(s),attached=lambda:True,bench=AsyncMock(),live=AsyncMock())
        for flags in itertools.product((False,True),repeat=6):
            links={name:('Готов' if flag else 'Не найден') for name,flag in zip(('acad','nano','lira','ifc','revit','blender'),flags)}
            if flags[2]:links['lira']='ЛИРА-САПР · файлы'
            with patch.object(integrations,'probe',return_value=links):
                for action in ('read','write'):
                    env['action']=action
                    cfg.write_text('{}')
                    env['run']()
                    assert states[-1]==('RESTART' if flags[0] else 'OFFRESTART'),(flags,states[-1])
                    config=json.loads(cfg.read_text('utf-8-sig'))['mcpServers'][env['key']]['env']
                    pins=config['DISCOVERY_PINNED'].split(',')
                    assert {'nano_document','roof_context','cad_context'}<=set(pins)
                    assert ('roof_prepare' in pins)==(action=='write')
                    env['run']()
                    assert states[-1]==(('EDIT' if action=='write' else 'PASS') if flags[0] else 'OFFLINE'),(flags,states[-1])
        assert env['live'].await_count==64
        print('MATRIX PASS',len(states))
    finally:os.chdir(src)
