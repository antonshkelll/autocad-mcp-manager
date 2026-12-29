from pathlib import Path
import tempfile,sys,os
base=Path.cwd()
code=Path("manager.py").read_text(encoding="utf-8").split("try:\n action=sys.argv")[0]
with tempfile.TemporaryDirectory() as td:
 try:
  temp=Path(td)
  sys.argv=['helper','apply',str(temp/'mock.json')]
  scope={'__file__':str(temp/'manager.py')}
  exec(code,scope)
  import json
  from itertools import product
  for candidate in ('com','ezdxf'):
   for flags in product((False,True),repeat=6):
    status={k:('Готов' if v else 'Не найден') for k,v in zip(('acad','nano','lira','ifc','revit','blender'),flags)}
    assert scope['available_backend'](candidate,status)==('com' if flags[0] and candidate=='com' else 'ezdxf')
  print('PASS 128 backend selection cases')
  for back in ('com','ezdxf'):
   for mode in (False,True):
    prev=scope['entry'](mode,back)
    prev['env']['DISCOVERY_PINNED']=','.join(n for n in prev['env']['DISCOVERY_PINNED'].split(',') if n not in ('lira_preview','nano_inspect','nano_axes_check','nano_preview','nano_draw'))
    assert scope['previous_install'](prev)
    prev['env']['EXTRA']='1'
    assert not scope['previous_install'](prev)
    old=scope['entry'](mode,back)
    old['env']['DISCOVERY_PINNED']='drawing_info,layer_list'
    assert scope['requested_edit']('apply',old)==mode
    assert scope['requested_edit']('read',old)==False
    assert scope['requested_edit']('write',old)==True
    old['command']='other.exe'
    assert not scope['requested_edit']('apply',old)
  assert not scope['requested_edit']('apply',None)
  print('PASS previous V6 permissions')
  scope.update(backend="com",edit=False)
  cfg=scope['cfg']
  original={'preferences':{'mode':'русский'},'mcpServers':{'other':{'command':'unchanged'}}}
  cfg.write_text(json.dumps(original))
  change=scope['change']
  change('read')
  data=cfg.read_bytes()
  assert json.loads(data)['mcpServers']['autocad-engineering-v6']['env']['READ_ONLY']=='true'
  change('read')
  assert cfg.read_bytes()==data and len(list(temp.glob('*.bak')))==1
  change('remove')
  assert json.loads(cfg.read_bytes())==original
  print('PASS: existing settings, default read only, repeat, rollback')
  for source in [b'{"bad"',b'{"mcpServers":{},"mcpServers":{}}',b'{"mcpServers":{"autocad-engineering-v6":{"command":"other"}}}',b'{"mcpServers":[]}']:
   cfg.write_bytes(source)
   try:change('read')
   except ValueError:pass
   else:raise AssertionError()
   assert cfg.read_bytes()==source
  print('PASS: malformed, duplicate keys, name collision, wrong structure')
 finally:os.chdir(base)
