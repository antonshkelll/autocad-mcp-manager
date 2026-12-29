import sys,os,json,hashlib,zipfile,io,time,urllib.request,shutil,tempfile,asyncio,traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
os.chdir(root)
cfg=Path(sys.argv[2])

def say(s):print(s,flush=True)
def install():
 lock=json.loads(Path('lock.json').read_text())
 dest=Path('Lib/site-packages')
 dest.mkdir(parents=True,exist_ok=True)
 def fetch(pair):
  url,h=pair
  for i in range(3):
   try:
    if not url.startswith('https://files.pythonhosted.org/'):raise ValueError('URL')
    with urllib.request.urlopen(url,timeout=45) as r:
     if not r.url.startswith('https://files.pythonhosted.org/'):raise ValueError('URL')
     b=r.read(80000000)
    if hashlib.sha256(b).hexdigest()!=h:raise ValueError('SHA256: '+url)
    return b
   except OSError:
    if i==2:raise
    time.sleep(2)
 with ThreadPoolExecutor(5) as pool:
  for i,(url,b) in enumerate(zip(lock,pool.map(fetch,lock.items())),1):
   say(f'{i}/{len(lock)}  '+url.split('/')[-1].split('-')[0])
   with zipfile.ZipFile(io.BytesIO(b)) as z:z.extractall(dest)
 for folder in dest.glob('*.data'):
  for sub in ['purelib','platlib']:
   if (folder/sub).exists():shutil.copytree(folder/sub,dest,dirs_exist_ok=True)
from contextlib import asynccontextmanager
home=Path(os.environ['CAD6_BASE']) if os.environ.get('CAD6_BASE') else root.parent
work=Path.home()/'autocad-mcp-workspace-v6'
key='autocad-engineering-v6'
SOLIDS="solid_box solid_cylinder solid_extrude solid_revolve solid_boolean solid_primitive helix_3d".split()
DRAFT='dimension_linear dimension_aligned dimension_radius dimension_diameter dimension_angular entity_create_hatch leader_create_mleader entity_create_mtext entity_create_table block_create_from_entities block_insert'.split()
HIGH='viewport_3d section_copy drafting_mark profile_3d loft_from_profiles collision_check spiral_staircase_3d window_3d door_3d model_validation model_screenshot spds_sheet engineering_help'.split()
NATIVE=HIGH+'solid_loft solid_sweep solid_edges solid_fillet solid_chamfer'.split()
ARCH="arch_wall arch_opening arch_stair arch_grid arch_room arch_plan_from_spec arch_schedule arch_rooms_detect arch_dimension_chains".split()
def env_for(folder,backend,edit):
 if ',' in str(folder):raise ValueError('Путь содержит запятую. Выберите профиль без запятой.')
 live=edit and backend=='com'
 pins=['cad_skill_route','cad_skill_read','app_status','ifc_read','revit_read']+(['cad_skill_dxf','blender_scene','ifc_create','backup_dwg'] if edit else [])+['spds_autocad','drawing_info','entity_list','cad_batch','layer_list','system_capabilities']+(ARCH if edit else [])+(SOLIDS+NATIVE+DRAFT if live else [])
 from engineering_ru import READ,WRITE
 pins+=READ+(WRITE+['transaction_begin','transaction_commit','transaction_rollback','drawing_diff'] if edit else [])
 return dict(ENABLE_3D=str(live).lower(),DISCOVERY_PINNED=','.join(pins),AUTOCAD_MCP_BACKEND=backend,ALLOWED_PATHS=str(folder),READ_ONLY=str(not edit).lower(),CAD_LAUNCH='never',CAD_SEAT='guard',LISP_POLICY='off',TOOL_DENYLIST='system_run_command,system_run_lisp',TOOL_PACKS='all',DISCOVERY_MODE='search',MCP_CLIENT='desktop',FASTMCP_SHOW_SERVER_BANNER='false')
def entry(edit,backend):
 launch=home/'runtime' if os.environ.get('CAD6_BASE') else root
 return dict(command=str(launch/'python.exe'),args=['-X','utf8',str(launch/'skills_host.py')],env=env_for(work,backend,edit))
rows=[]
def record(state,msg):
 rows.append(state+'   '+msg)
 say(rows[-1])
@asynccontextmanager
async def connect(folder,backend='ezdxf',alt=False,readonly=False):
 from mcp import ClientSession,StdioServerParameters
 from mcp.client.stdio import stdio_client
 e=entry(not readonly,backend)
 e.update(command=str(root/'python.exe'),args=['-X','utf8',str(root/'skills_host.py')])
 env=env_for(folder,backend,not readonly)
 env.update(MCP_CLIENT='check',AUTOCAD_MCP_ALLOWED_DIRS=str(folder),AUTOCAD_MCP_READ_ONLY='1')
 args=['-X','utf8','-m','autocad_mcp.server'] if alt else e['args']
 with open(os.devnull,'w') as err:
  async with stdio_client(StdioServerParameters(command=e['command'],args=args,env={**os.environ,**env}),errlog=err) as streams:
   async with ClientSession(*streams) as s:
    await s.initialize()
    names={t.name for t in (await s.list_tools()).tools}
    if not ({'status','dxf_info'} if alt else {'drawing_info','search_tools'})<=names:raise ValueError('Отсутствуют обязательные инструменты')
    if not alt:
     from engineering_ru import READ,WRITE
     required=set(READ+([] if readonly else WRITE))
     if not required<=names or (readonly and set(WRITE)&names):raise ValueError('Каталог инженерных инструментов')
     if not {'spds_autocad','cad_skill_route','ifc_read','revit_read','app_status'}<=names:raise ValueError('SPDS missing')
     guide=await s.call_tool('spds_autocad',{})
     if guide.isError or '21.501-2018' not in guide.content[0].text:raise ValueError('SPDS check failed')
     record('OK','СПДС / доступна инструкция spds-autocad')
    yield s
async def call(s,name,**args):
 res=await s.call_tool('call_tool',{'name':name,'arguments':args}) if name not in ('drawing_info','dxf_info') else await s.call_tool(name,args)
 data=json.loads(res.content[0].text) if not res.isError else {}
 if res.isError or data.get('ok')==False:raise ValueError(name+' '+str(res.content[0].text)[:240])
 return data
async def bench(folder):
 import ezdxf,openpyxl,pythoncom,matplotlib
 record('OK','Python '+sys.version.split()[0]+'  /  COM, DXF, Excel, PDF — модули загружены')
 path=Path(folder)/'plate.dxf'
 pdf=path.with_suffix('.pdf')
 async with connect(folder) as s:
  record('OK','U-C4N 1.9.0  /  MCP initialize + tools/list')
  await call(s,'drawing_new')
  pts=[(0,0),(120,0),(120,60),(0,60),(0,0)]
  for (x,y),(a,b) in zip(pts,pts[1:]):await call(s,'entity_create_line',x1=x,y1=y,x2=a,y2=b,layer='GEOMETRY')
  for x in (20,100):await call(s,'entity_create_circle',cx=x,cy=30,radius=6,layer='GEOMETRY')
  await call(s,'dimension_linear',x1=0,y1=0,x2=120,y2=0,dim_x=60,dim_y=-15,layer='DIM')
  await call(s,'drawing_save_as',path=str(path))
  await call(s,'drawing_export_pdf',path=str(pdf))
  if not pdf.read_bytes().startswith(b'%PDF-') or pdf.stat().st_size<1000:raise ValueError('PDF')
  record('OK','Экспорт DXF и PDF через MCP')
 m=ezdxf.readfile(path).modelspace()
 if sorted((tuple(o.dxf.start)[:2],tuple(o.dxf.end)[:2]) for o in m.query('LINE'))!=sorted(zip(pts,pts[1:])) or sorted((o.dxf.center.x,o.dxf.center.y,o.dxf.radius) for o in m.query('CIRCLE'))!=[(20,30,6),(100,30,6)] or len(m.query('DIMENSION'))!=1 or abs(m.query('DIMENSION')[0].get_measurement()-120)>1e-5:raise ValueError('Геометрия не совпала')
 record('OK','Пластина 120 × 60, два отверстия Ø12, размер 120')
 before=path.read_bytes()
 async with connect(folder,alt=True) as s:
  info=await call(s,'dxf_info',path=str(path))
  if info['data']['modelspace_counts']!={'LINE':4,'CIRCLE':2,'DIMENSION':1} or path.read_bytes()!=before:raise ValueError('DXF не прошёл повторное чтение')
  record('OK','C48H74  /  7 объектов подтверждены, файл не изменён')
 for f in (path,pdf):shutil.copyfile(f,home/('demo-'+f.name))
async def live(folder):
 async with connect(folder,'com',readonly=True) as s:
  info=await call(s,'drawing_info')
  if info.get('backend')!='com' or not info.get('name') or not str(info['name']).lower().endswith('.dwg'):raise ValueError('Откройте DWG в AutoCAD')
  if not isinstance(info.get('layer_count'),int):raise ValueError('Нет данных о слоях')
  record('OK','AutoCAD COM  /  DWG прочитан, слоёв: '+str(info.get('layer_count','?')))
def configured():
 try:
  e=json.loads(cfg.read_text('utf-8-sig'))['mcpServers'][key]
  return e==entry(edit,backend)
 except Exception:return False
def requested_edit(action,old):
 if action!='apply':return action=='write'
 if not isinstance(old,dict) or not isinstance(old.get('env'),dict):return False
 env=old['env']
 if env.get('READ_ONLY')!='false':return False
 # A generated tool catalogue can change independently of the permission.
 for b in ('ezdxf','com'):
  expected=entry(True,b)
  if isinstance(env.get('DISCOVERY_PINNED'),str):
   expected['env']['DISCOVERY_PINNED']=env['DISCOVERY_PINNED']
  if old==expected:return True
 return previous_install(old)
def attached():
 import win32api,win32process
 try:
  pid,t,count,engine=json.loads((root/'handshake.json').read_text())
  if json.loads((root/'access.json').read_text())!=[pid,edit,backend]:return False
  h=win32api.OpenProcess(0x410,False,pid)
  return Path(win32process.GetModuleFileNameEx(h,0)).resolve()==Path(sys.executable).resolve() and engine==backend and count>0 and win32process.GetProcessTimes(h)['CreationTime'].timestamp()<=t+1
 except Exception:return False
def before_native(edit,backend):
 e=entry(edit,backend)
 e['args'][-1]=str(root/'spds_bridge.py')
 e['env']['DISCOVERY_PINNED']=','.join(n for n in e['env']['DISCOVERY_PINNED'].split(',') if n not in NATIVE+DRAFT)
 return e
def legacy(edit,backend):
 e=before_native(edit,backend)
 e['args'][-1]=str(root/'bridge.py')
 e['env']['DISCOVERY_PINNED']=e['env']['DISCOVERY_PINNED'].removeprefix('spds_autocad,')
 return e
def previous_install(old):
 for mode in (False,True):
  for back in ('com','ezdxf'):
   prior=entry(mode,back)
   import copy
   v6=copy.deepcopy(prior)
   v6['env']['DISCOVERY_PINNED']=','.join(n for n in v6['env']['DISCOVERY_PINNED'].split(',') if n not in ('lira_preview','nano_inspect','nano_axes_check','nano_preview','nano_draw'))
   if old==v6:return True
   previous=copy.deepcopy(prior)
   previous['env']['DISCOVERY_PINNED']=previous['env']['DISCOVERY_PINNED'].split(',standards_ru')[0]
   if old==previous:return True
   prior['env']['DISCOVERY_PINNED']=','.join(n for n in prior['env']['DISCOVERY_PINNED'].split(',') if n not in DRAFT)
   if old==prior:return True
   for field in ('command',):
    prior[field]=prior[field].replace('AutoCAD MCP Manager 6','AutoCAD MCP Manager 4')
   prior['args'][-1]=prior['args'][-1].replace('AutoCAD MCP Manager 6','AutoCAD MCP Manager 4')
   prior['env']['DISCOVERY_PINNED']=','.join(n for n in prior['env']['DISCOVERY_PINNED'].split(',') if n not in HIGH+DRAFT)
   if old==prior:return True
 if any(old in (legacy(x,b),before_native(x,b)) for x in (False,True) for b in ('ezdxf','com')):return True
 if not isinstance(old,dict) or not isinstance(old.get('command'),str):return False
 exe=Path(old['command'])
 bridge=exe.with_name('bridge.py') if exe.name else None
 if exe.name!='python.exe' or exe.parent.name!='runtime' or exe.parent.parent.parent!=home.parent:return False
 if old.get('args')!=['-X','utf8',str(bridge)]:return False
 try:return hashlib.sha256(bridge.read_bytes()).hexdigest() in ('891080a45aaffd2d821cdbf9fdadc60d71513220c6bcd88c66a2ca6c6f8b741b','f27c69aea01769980fd7c2b2343be7cf0ce4551f3b576980872711b8bb40ae35')
 except OSError:return False

def change(action):
 cfg.parent.mkdir(parents=True,exist_ok=True)
 raw=cfg.read_bytes() if cfg.exists() else None
 doc=parse(raw)
 servers=doc.setdefault('mcpServers',{})
 old=servers.get(key)
 exe=entry(False,'com')['command']
 if key in servers and not previous_install(old) and (not isinstance(old,dict) or old.get('command')!=exe or old.get('args')!=entry(False,'com')['args']):raise ValueError('Имя сервера занято. Настройки не изменены.')
 if action=='remove':
  if key not in servers:return
  del servers[key]
 else:
  if cfg.name!='mock.json':work.mkdir(exist_ok=True)
  servers[key]=entry(edit,backend)
 if old==servers.get(key):return
 if raw is not None:
  backup=cfg.with_name(cfg.name+'.mcp-'+str(time.time_ns())+'.bak')
  with backup.open('xb') as bak:bak.write(raw)
  say('Копия настроек — '+str(backup))
 with tempfile.NamedTemporaryFile(dir=cfg.parent,delete=False) as f:
  f.write(json.dumps(doc,ensure_ascii=False,indent=2).encode())
 if (cfg.read_bytes() if cfg.exists() else None)!=raw:raise RuntimeError('Настройки изменились. Повторите операцию.')
 os.replace(f.name,cfg)
 say('Настройки Claude обновлены. Перезапустите Claude Desktop.')

def strict(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError('Duplicate key')
  d[k]=v
 return d
def parse(raw):
 d=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=strict) if raw is not None else {}
 if not isinstance(d,dict) or not isinstance(d.get('mcpServers',{}),dict):raise ValueError('Config')
 return d
def finish(code,text):
 record(code,text)
 report='AutoCAD MCP Manager Version 6    '+time.strftime('%d.%m.%Y %H:%M')+'\n\n'+'\n'.join(rows)+'\n\nТест DXF выполняется отдельно. Запись в DWG и запрос из чата не проверяются.'
 (home/'report.txt').write_text(report,encoding='utf-8-sig')
 say('RESULT '+code)
def available_backend(candidate,status):
 return 'com' if candidate=='com' and status.get('acad','').startswith('Готов') else 'ezdxf'

def run():
 global edit,backend
 import logging
 logging.getLogger('mcp.client.session').setLevel(logging.ERROR)
 backend='com' if sys.argv[3]=='com' else 'ezdxf'
 edit=False
 if action=='remove':
  if cfg.name!='mock.json':
   import integrations
   integrations.remove_revit()
  change('remove')
  return finish('REMOVED','Подключение удалено')
 if action not in ('apply','write','read','demo','absent'):raise ValueError('action')
 with tempfile.TemporaryDirectory() as f:
  import integrations
  links=integrations.probe(2 if action!='demo' and cfg.name!='mock.json' else False)
  backend=available_backend(backend,links)
  for name,status in links.items():
   say('LINK|'+name+'|'+status)
   record('•',name+' / '+status)
  say('STEP DXF')
  try:asyncio.run(asyncio.wait_for(bench(f),180))
  except Exception as e:
   say(type(e).__name__)
   return finish('DXFERR','Ошибка проверки DXF или PDF')
  if action=='demo':return finish('DEMO','Автономная проверка пройдена. Claude и AutoCAD не проверялись.')
  if action=='absent':return finish('ABSENT','Откройте Claude Desktop и повторите проверку')
  say('STEP CONFIG')
  try:
   if cfg.is_symlink() or cfg.parent.is_symlink() or cfg.parent.is_junction():raise ValueError('link')
   doc=parse(cfg.read_bytes() if cfg.exists() else None)
   old=doc.get('mcpServers',{}).get(key)
   edit=requested_edit(action,old)
   say('MODE '+('WRITE' if edit else 'READ'))
   if not configured():
    change('write' if edit else 'read')
    (root/'handshake.json').unlink(missing_ok=True)
    (root/'options.json').write_text(json.dumps([edit,backend]))
    if not configured():raise ValueError('retry')
    record('OK','Настройки обновлены. '+('AutoCAD' if backend=='com' else 'DXF и доступные модули'))
    return finish('RESTART' if backend=='com' else 'OFFRESTART','Полностью закройте Claude через значок в трее и запустите снова')
  except Exception as e:
   say(type(e).__name__)
   return finish('CONFIG','Не удалось безопасно обновить настройки Claude. Проверьте конфигурацию.')
  record('OK','Конфигурация Claude  /  '+('Редактирование' if edit else 'Чтение'))
  deadline=time.monotonic()+15
  while not attached() and time.monotonic()<deadline:time.sleep(.5)
  if not attached():return finish('NOCLIENT','Claude не запросил инструменты. Перезапустите Claude и повторите проверку.')
  record('OK','Claude запросил каталог у работающего MCP')
  if backend!='com':return finish('OFFLINE','Claude подключён. Доступны DXF и готовые модули из списка.')
  say('STEP CAD')
  try:asyncio.run(asyncio.wait_for(live(f),80))
  except Exception as e:
   say(type(e).__name__)
   return finish('NOCAD','AutoCAD не ответил при повторном чтении. Остальные подключения проверены отдельно.')
  if not attached():return finish('NOCLIENT','Связь с Claude потеряна')
  finish('EDIT' if edit else 'PASS','Claude запросил инструменты. Менеджер прочитал DWG через MCP.')
try:
 action=sys.argv[1]
 if action=='install':install()
 elif action=='smoke':
  async def smoke():
   with tempfile.TemporaryDirectory() as folder:
    for ro in (True,False):
     async with connect(folder,readonly=ro):pass
  asyncio.run(smoke())
 else:run()
except Exception as e:
 if action=='smoke':traceback.print_exc()
 say('Ошибка: '+type(e).__name__)
 sys.exit(1)
