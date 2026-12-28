"""Файловый мост кровли. Не подменяет расчётную программу."""
from functools import lru_cache
import time,subprocess
import csv, hashlib, io, json, math, os, re, sys, uuid
from pathlib import Path

TARGETS={'lira10':'ЛИРА 10','sapr':'ЛИРА-САПР','sapfir':'САПФИР'}
PATTERNS={'lira10':r'(лира|lira)\s*10\b','sapr':r'(лира|lira)[ -]*(сапр|sapr)','sapfir':r'сапфир|sapfir|saphir','nano':r'nanocad|нанокад'}
def installed():
    return list(_installed(int(time.monotonic()//15)))

@lru_cache(maxsize=1)
def _installed(bucket):
    import winreg as w
    found=set()
    for hive in (w.HKEY_LOCAL_MACHINE,w.HKEY_CURRENT_USER):
        for view in (w.KEY_WOW64_32KEY,w.KEY_WOW64_64KEY):
            try:
                with w.OpenKey(hive,r'Software\Microsoft\Windows\CurrentVersion\Uninstall',0,w.KEY_READ|view) as key:
                    for i in range(w.QueryInfoKey(key)[0]):
                        try:
                            with w.OpenKey(key,w.EnumKey(key,i)) as sub:
                                name=str(w.QueryValueEx(sub,'DisplayName')[0]).lower()
                            found.update(k for k,p in PATTERNS.items() if re.search(p,name))
                        except OSError:pass
            except OSError:pass
    return sorted(found)

def nano_com(layer,expected):
    import win32com.client
    doc=win32com.client.GetActiveObject('nanoCAD.Application').ActiveDocument
    name=str(doc.Name)
    if layer and (not expected or name!=expected):raise ValueError('Другой документ')
    result=dict(name=name,entities_count=int(doc.ModelSpace.Count),layers_count=int(doc.Layers.Count),via='COM')
    if not layer:
        result['layers']=[str(doc.Layers.Item(i).Name) for i in range(min(100,result['layers_count']))]
        return result
    if result['entities_count']>30000:raise ValueError('Используйте DXF')
    lines=[]
    for e in doc.ModelSpace:
        if e.Layer!=layer:continue
        if e.ObjectName!='AcDbLine':raise ValueError('Нужны оси LINE')
        lines.append([list(e.StartPoint),list(e.EndPoint)])
    result['lines']=lines
    return result

def nano_http():
    # Optional Evans-Sense engine, fixed read-only endpoints on loopback.
    import http.client
    def get(path):
        c=http.client.HTTPConnection('127.0.0.1',5080,timeout=.6)
        try:
            c.request('GET','/api/'+path)
            r=c.getresponse()
            if r.status!=200:raise ValueError()
            return json.loads(r.read(65537))
        finally:c.close()
    if get('system/health').get('status')!='ok':raise ValueError()
    doc=get('document')
    if not doc.get('name'):raise ValueError()
    return dict(name=str(doc['name']),entities_count=int(doc['entities_count']),via='HTTP')

def nano(layer='',expected=''):
    from integrations import invoke
    try:
        if any('\x00' in v or len(v)>255 for v in (layer,expected)):raise ValueError()
        return json.loads(invoke([sys.executable,'-X','utf8',str(Path(__file__).resolve()),layer,expected],35 if layer else 4))
    except Exception as exc:
        raise ValueError('Нет ответа nanoCAD. Проверьте документ, слой осей LINE или используйте DXF.') from exc

def status(live):
    found=installed()
    names=[TARGETS[k] for k in TARGETS if k in found]
    out=dict(nano='Найден · нет связи' if 'nano' in found else 'Не найден',
             lira=(names[0]+' · файлы' if len(names)==1 else 'Несколько · выберите в чате' if names else 'Не найдена'))
    if live:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,r'LiraSapr.Application\CLSID'):
                import lira_bridge
                if lira_bridge.native('status')['sapr']=='COM':out['lira']='Готов · ЛИРА-САПР COM'
        except Exception:pass
        try:out['nano']='Готов · '+nano()['via']
        except Exception:pass
    return out

def root():
    from integrations import workspace
    return workspace()

def checked(name,ext):
    if not re.fullmatch(r'[\w .()-]{1,140}',name) or not name.lower().endswith(ext):raise ValueError('Нужно простое имя файла '+ext)
    p=root()/name
    if p.resolve().parent!=root() or p.is_symlink() or not p.is_file() or p.stat().st_size>16000000:raise ValueError('Нет файла или больше 16 МБ')
    return p

def digest(data):return hashlib.sha256(data).hexdigest()
def write(name,data):
    with (root()/name).open('xb') as f:f.write(data)
def save(doc,name):
    stream=io.StringIO()
    doc.write(stream)
    write(name,stream.getvalue().encode('utf8'))

@lru_cache(maxsize=2)
def _parse(data):
    return json.loads(data)

def read_context(key):
    if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError('Неверный ID')
    data=checked('roof_'+key+'.json','.json').read_bytes()
    if digest(data)[:32]!=key:raise ValueError('Паспорт изменён')
    ctx=dict(_parse(data)) if len(data)<2000000 else json.loads(data)
    for name,h in ctx['files'].items():
        if digest(checked(name,'.dxf').read_bytes())!=h:raise ValueError('Чертёж изменён. Нужна новая передача')
    return ctx

def context(key='',offset=0):
    if not key:
        files=sorted(root().glob('roof_*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
        return dict(detected=installed(),recent=[p.stem[5:] for p in files[:10]],mode='ЛИРА · файловый обмен, расчёт выполняет инженер')
    ctx=read_context(key)
    rows=ctx.pop('members')
    return dict(ctx,id=key,count=len(rows),members=rows[max(0,offset):max(0,offset)+25])

HEADER=['transfer','member','solver_id','case','deflection_mm','utilization_ratio']
def prepare(filename,sections,unit,target='auto',expected=''):
    import ezdxf
    if target=='auto':
        options=set(installed())&TARGETS.keys()
        if len(options)!=1:raise ValueError('Уточните lira10, sapr или sapfir')
        target=options.pop()
    if target not in TARGETS or unit not in ('mm','m','cm'):raise ValueError('Уточните программу и единицы')
    if not sections or len(sections)>100 or any(not k.strip() or not v.strip() or len(v)>120 for k,v in sections.items()):raise ValueError('Укажите слой и сечение')
    prefix='roof_'+uuid.uuid4().hex
    if not filename:
        if len(sections)!=1:raise ValueError('Для COM задайте один слой')
        layer=next(iter(sections))
        raw=nano(layer,expected)['lines']
        if not 0<len(raw)<=3000:raise ValueError('Нужно 1–3000 осей')
        source=ezdxf.new('R2010',units={'mm':4,'cm':5,'m':6}[unit])
        if layer not in source.layers:source.layers.add(layer)
        for a,b in raw:source.modelspace().add_line(a,b,dxfattribs={'layer':layer})
        filename=prefix+'_snapshot.dxf'
        save(source,filename)
    path=checked(filename,'.dxf')
    h=digest(path.read_bytes())
    doc=ezdxf.readfile(path)
    if doc.units not in (0,{'mm':4,'cm':5,'m':6}[unit]):raise ValueError('Единицы DXF отличаются')
    output=ezdxf.new('R2010',units=4)
    members=[]; seen=set(); used=set(); ignored=0
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer not in sections:
            ignored+=1
            continue
        if e.dxftype()!='LINE':raise ValueError('На выбранном слое есть не LINE. Нужны расчётные оси')
        pts=[[float(v)*{'mm':1,'cm':10,'m':1000}[unit] for v in p] for p in (e.dxf.start,e.dxf.end)]
        if not all(math.isfinite(x) for p in pts for x in p) or math.dist(*pts)<.001:raise ValueError('Неверная ось')
        pair=tuple(sorted(map(tuple,pts)))
        if pair in seen or len(seen)>=3000:raise ValueError('Дубль или более 3000 осей')
        seen.add(pair); used.add(layer)
        if layer not in output.layers:output.layers.add(layer)
        line=output.modelspace().add_line(*pts,dxfattribs={'layer':layer})
        members.append(dict(id='M'+str(len(members)+1),source=e.dxf.handle,handle=line.dxf.handle,layer=layer,section=sections[layer],xyz_mm=pts))
    if used!=set(sections) or digest(path.read_bytes())!=h:raise ValueError('Пустой слой или изменённый источник')
    out=prefix+'_axes.dxf'
    save(output,out)
    data=json.dumps(dict(target=target,source=filename,snapshot_of=expected if filename==prefix+'_snapshot.dxf' else '',axes=out,
        files={filename:h,out:digest(checked(out,'.dxf').read_bytes())},members=members,ignored=ignored,
        template=prefix+'.csv',next='Проверить оси и единицы, назначить сечения, материалы, опоры, связи и нагрузки в ЛИРЕ. Сопоставить ID вручную. Расчёт не выполнен.'),ensure_ascii=False).encode()
    key=digest(data)[:32]
    buf=io.StringIO()
    writer=csv.writer(buf,delimiter=';')
    writer.writerow(HEADER)
    for m in members:writer.writerow([key,m['id'],'','','',''])
    write(prefix+'.csv',buf.getvalue().encode('utf-8-sig'))
    write('roof_'+key+'.json',data)
    return context(key)

def overlay(key,filename):
    import ezdxf
    ctx=read_context(key)
    members={m['id']:m for m in ctx['members']}
    rows=csv.reader(io.StringIO(checked(filename,'.csv').read_text('utf-8-sig')),delimiter=';')
    if next(rows,None)!=HEADER:raise ValueError('Нужен шаблон V6')
    doc=ezdxf.new('R2010',units=4)
    doc.layers.add('RESULTS',color=2)
    doc.layers.add('AXES',color=8)
    cases=set(); ids=set()
    for transfer,member,solver,case,d,u in rows:
        if transfer!=key or member not in members or solver in ids or not re.fullmatch(r'[\w.-]{1,40}',solver) or not re.fullmatch(r'[\w .()-]{1,50}',case.strip()):raise ValueError('Проверьте ID и сочетание')
        ids.add(solver);cases.add(case.strip())
        delta,ratio=[float(v.replace(',','.')) for v in (d,u)]
        if not math.isfinite(delta) or not math.isfinite(ratio) or ratio<0:raise ValueError('Неверные результаты')
        a,b=members.pop(member)['xyz_mm']
        space=doc.modelspace()
        space.add_line(a,b,dxfattribs={'layer':'AXES'})
        space.add_text(f'{member} / {solver} / {case}  f={delta} mm  K={ratio}',dxfattribs={'layer':'RESULTS','height':25,'insert':[(x+y)/2 for x,y in zip(a,b)]})
    if members or len(cases)!=1:raise ValueError('Нужен полный набор для одного сочетания')
    name='results_'+key+'_'+uuid.uuid4().hex+'.dxf'
    save(doc,name)
    return dict(file=name,count=len(ids),case=cases.pop(),notice='Отдельная схема по данным CSV. Проверьте привязку и актуальность исходной модели. Заключение не выдавалось.')

CAD={'autocad':'AutoCAD.Application','nano':'nanoCAD.Application'}

def file_hash(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def handoff(src,dst,expected,note):
    import shutil
    doc=src.ActiveDocument
    path=Path(doc.FullName)
    if not doc.Saved or not path.is_absolute() or path.suffix.lower()!='.dwg' or path.name!=expected:
        raise ValueError('Проверьте имя и сохраните DWG')
    if not path.is_file() or path.stat().st_size>500_000_000:raise ValueError('Нужен DWG до 500 МБ')
    with path.open('rb') as f:
        if f.read(4)!=b'AC10':raise ValueError('Неверный формат DWG')
    token=uuid.uuid4().hex
    dest=root()/('cad_'+token+'.dwg')
    with path.open('rb') as a,dest.open('xb') as b:shutil.copyfileobj(a,b,1024*1024)
    h=file_hash(dest)
    if h!=file_hash(path) or not doc.Saved or Path(src.ActiveDocument.FullName)!=path:
        raise ValueError('Исходник изменился')
    info=dict(note,id=token,source_file=path.name,file=dest.name,sha256=h)
    write('cad_'+token+'.json',json.dumps(info).encode())
    dst.Documents.Open(str(dest))
    if Path(dst.ActiveDocument.FullName).resolve()!=dest:raise ValueError('Не подтверждено открытие копии')
    return dict(info,active=True)

def cad_session(source,target,expected,task,token):
    import win32com.client as com
    if token:
        if not re.fullmatch('[a-f0-9]{32}',token):raise ValueError()
        info=json.loads(checked('cad_'+token+'.json','.json').read_bytes())
        dest=root()/('cad_'+token+'.dwg')
        doc=com.GetActiveObject(CAD[info['target']]).ActiveDocument
        if Path(doc.FullName).resolve()!=dest or dest.is_symlink():raise ValueError()
        return dict(info,active=True,saved=bool(doc.Saved),changed=file_hash(dest)!=info['sha256'] or not doc.Saved)
    if source==target or source not in CAD or target not in CAD or not task.strip() or len(task)>600:raise ValueError()
    return handoff(com.GetActiveObject(CAD[source]),com.GetActiveObject(CAD[target]),expected,
                   dict(source=source,target=target,task=task))

def transfer(source='',target='',expected='',task='',token=''):
    if not source and not token:
        files=sorted(root().glob('cad_*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
        return dict(recent=[p.stem[4:] for p in files[:10]])
    try:
        args=json.dumps([source,target,expected,task,token])
        return json.loads(subprocess.run([sys.executable,'-X','utf8',str(Path(__file__).resolve()),'session'],
            input=args.encode(),capture_output=True,check=True,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW).stdout)
    except Exception as exc:
        raise ValueError('Передача не подтверждена. Проверьте обе программы, сохранение, активное окно и историю cad_context. Не повторяйте автоматически.') from exc

if __name__=='__main__':
    if len(sys.argv)==2:
        print(json.dumps(cad_session(*json.loads(sys.stdin.buffer.read()))))
        sys.exit()
    try:result=nano_com(*sys.argv[1:])
    except Exception:
        if sys.argv[1]:raise
        result=nano_http()
    print(json.dumps(result))
