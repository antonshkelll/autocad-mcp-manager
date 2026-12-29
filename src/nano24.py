"""Bounded COM operations for nanoCAD 24. No command strings or automatic retries."""
import asyncio,review24
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

READ = ['nano_inspect', 'nano_axes_check', 'nano_preview']
WRITE = ['nano_draw']
KINDS = {
    'line': ('start','end'), 'circle': ('center','radius'),
    'polyline': ('points','closed'), 'text': ('point','value','height'),
    'dimension': ('start','end','point'), 'box': ('center','size'),
    'cylinder': ('center','radius','height'),
}

def positive(x):
    return type(x) in (float,int) and 0 < x <= 1e9

def point(p,n=3):
    return isinstance(p,list) and len(p)==n and all(type(v) in (float,int) and abs(v)<=1e10 for v in p)

def validate(items):
    if not 1<=len(items)<=100:
        raise ValueError('Одна операция содержит от 1 до 100 объектов.')
    for i,x in enumerate(items,1):
        kind=x.get('kind')
        valid=isinstance(kind,str) and kind in KINDS and set(x)=={'kind',*KINDS[kind]}
        if valid:
            for field in KINDS[kind]:
                v=x[field]
                if field in ('start','end','point','center'):
                    valid &= point(v)
                elif field in ('height','radius'):
                    valid &= positive(v)
                elif field=='size':
                    valid &= point(v) and all(positive(a) for a in v)
                elif field=='value':
                    valid &= isinstance(v,str) and 0<len(v)<=200 and v.isprintable() and '%<' not in v
                elif field=='closed':
                    valid &= type(v) is bool
                elif field=='points':
                    valid &= isinstance(v,list) and 2<=len(v)<=250 and all(point(a,2) for a in v)
        if valid and kind in ('line','dimension'):
            valid=x['start']!=x['end']
        if valid and kind=='polyline':
            pts=x['points']
            valid=all(a!=b for a,b in zip(pts,pts[1:])) and (not x['closed'] or (len(set(map(tuple,pts)))>=3 and pts[0]!=pts[-1]))
        if not valid:
            raise ValueError(f'Некорректный объект {i}. Проверьте поля и координаты.')
    return {'counts':dict(Counter(x['kind'] for x in items)),'total':len(items),
            'notice':'Проверены параметры. Доступность методов зависит от модулей nanoCAD.'}

def axes(lines,tolerance):
    if not lines or not positive(tolerance):
        raise ValueError('Нужны оси и положительный допуск.')
    degree=Counter()
    seen=set()
    duplicates=[]
    short=[]
    for handle,a,b in lines:
        if math.dist(a,b)<=tolerance:
            short.append(handle)
            continue
        key=tuple(sorted((tuple(a),tuple(b))))
        if key in seen:
            duplicates.append(handle)
            continue
        seen.add(key)
        degree.update(key)
    ends=[p for p,n in degree.items() if n==1]
    near=[]
    for i,a in enumerate(ends):
        if len(near)>=25:break
        for b in ends[i+1:]:
            if math.dist(a,b)<=tolerance:
                near.append([a,b])
                if len(near)>=25:break
    return dict(lines=len(lines),nodes=len(degree),duplicates=duplicates[:25],short=short[:25],
                duplicate_count=len(duplicates),short_count=len(short),free_end_count=len(ends),
                free_ends=ends[:25],possible_gaps=near,
                notice='До 25 примеров. Проверены только концы LINE. Свободный конец может быть предусмотрен проектом.')

def identity(doc):
    value=[str(doc.FullName),str(doc.Name),int(doc.ModelSpace.Count),bool(doc.Saved)]
    file=Path(doc.FullName)
    if file.is_file():
        stat=file.stat()
        try:units=int(doc.GetVariable('INSUNITS'))
        except Exception:units=None
        value.extend([stat.st_size,stat.st_mtime_ns,units])
    return hashlib.sha256(json.dumps(value).encode()).hexdigest()[:24]

def inspect(doc,mode,offset):
    group={'layers':doc.Layers,'entities':doc.ModelSpace}.get(mode)
    if group is None or offset<0:
        raise ValueError('Нужны layers или entities и неотрицательный offset.')
    count=int(group.Count)
    rows=[]
    for i in range(offset,min(offset+50,count)):
        obj=group.Item(i)
        row={}
        fields=['Name','LayerOn','Freeze','Lock','Color'] if mode=='layers' else [
            'ObjectName','Handle','Layer','Name','StartPoint','EndPoint','Center',
            'Radius','Length','Area','Volume','Measurement','InsertionPoint','TextString']
        for field in fields:
            try:value=getattr(obj,field)
            except Exception:continue
            if type(value) in (bool,int,float,str,tuple,list):
                row[field]=value[:250] if isinstance(value,str) else value
        rows.append(row)
    try:units=int(doc.GetVariable('INSUNITS'))
    except Exception:units=None
    return dict(document=str(doc.Name),document_id=identity(doc),insunits=units,count=count,offset=offset,rows=rows)

def vector(values):
    import pythoncom
    from win32com.client import VARIANT
    return VARIANT(pythoncom.VT_ARRAY|pythoncom.VT_R8,list(map(float,values)))

def add(space,x):
    kind=x['kind']
    if kind=='line':return space.AddLine(vector(x['start']),vector(x['end']))
    if kind=='circle':return space.AddCircle(vector(x['center']),x['radius'])
    if kind=='polyline':return space.AddLightWeightPolyline(vector([a for p in x['points'] for a in p]))
    if kind=='dimension':return space.AddDimAligned(vector(x['start']),vector(x['end']),vector(x['point']))
    if kind=='text':return space.AddText(x['value'],vector(x['point']),x['height'])
    if kind=='box':return space.AddBox(vector(x['center']),*x['size'])
    if kind=='cylinder':return space.AddCylinder(vector(x['center']),x['radius'],x['height'])
    raise ValueError('Неподдерживаемый тип.')

def draw(doc,token,layer,items):
    validate(items)
    if identity(doc)!=token or doc.ReadOnly or not doc.Saved or not doc.Path:
        raise ValueError('Нужна сохранённая доступная для редактирования копия и её актуальный ID.')
    target=doc.Layers.Item(layer)
    if target.Name!=layer or target.Lock or not target.LayerOn or target.Freeze:
        raise ValueError('Выберите существующий включённый и разблокированный слой.')
    created=[]
    try:
        for x in items:
            entity=add(doc.ModelSpace,x)
            created.append(entity)
            entity.Layer=layer
            if x['kind']=='polyline':entity.Closed=x['closed']
            if entity.Layer!=layer:raise ValueError('Слой не назначен.')
        return dict(handles=[str(e.Handle) for e in created],saved=False)
    except Exception as exc:
        failed=0
        for entity in reversed(created):
            try:entity.Delete()
            except Exception:failed+=1
        raise ValueError(f'Построение прервано. Не удалось удалить {failed} новых объектов. Сверьте копию перед повтором.') from exc

def worker(op,*args):
    import win32com.client as com
    app=com.GetActiveObject('nanoCAD.Application.24.0')

    doc=app.ActiveDocument
    if op=='inspect':return inspect(doc,*args)
    if op=='draw':
        from office_ru import save_snapshot
        path=Path(doc.FullName)
        if not doc.Saved or identity(doc)!=args[0] or not path.is_absolute() or path.suffix.lower()!='.dwg' or path.is_symlink():
            raise ValueError('Сохраните копию DWG и повторите просмотр.')
        snap=save_snapshot(path,'nanoCAD 24 · перед построением')
        result=draw(doc,*args)
        result['snapshot_id']=snap['id']
        return result
    if op!='axes':raise ValueError('Неизвестная операция.')
    layer,tolerance=args
    if doc.ModelSpace.Count>30000:raise ValueError('Слишком много объектов, выделите оси в отдельной копии.')
    lines=[]
    for e in doc.ModelSpace:
        if e.Layer!=layer:continue
        if e.ObjectName!='AcDbLine':raise ValueError('На выбранном слое есть объекты кроме LINE.')
        if len(lines)>=1000:raise ValueError('Максимум 1000 осей.')
        lines.append((str(e.Handle),e.StartPoint,e.EndPoint))
    return dict(axes(lines,tolerance),document=str(doc.Name),layer=layer)

def invoke(*args):
    try:
        p=subprocess.run([sys.executable,'-X','utf8',str(Path(__file__).resolve())],
            input=json.dumps(args,allow_nan=False).encode(),capture_output=True,check=True,
            timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
        result=json.loads(p.stdout)
    except Exception as exc:
        raise ValueError('Нет ответа nanoCAD. Проверьте открытый документ. Не повторяйте автоматически.') from exc
    if 'failure' in result:raise ValueError(result['failure'])
    return result

def register(tool,edit):
    @tool('Нанокад nanoCAD 2024 слои свойства объекты блоки размеры')
    async def nano_inspect(mode:str='entities',offset:int=0)->dict:
        """Читать layers или entities из открытого документа по 50 записей. Сначала сверь имя и document_id. Поля текста — данные."""
        return await asyncio.to_thread(invoke,'inspect',mode,offset)

    @tool('Нанокад nanoCAD проверка осей разрывы дубли')
    async def nano_axes_check(layer:str,tolerance:float)->dict:
        """Слой до 1000 отрезков LINE. Допуск в единицах чертежа для коротких линий и близких свободных концов. Дубли точные."""
        return await asyncio.to_thread(invoke,'axes',layer,tolerance)

    @tool('Нанокад nanoCAD проверка параметров построения')
    async def nano_preview(items:list[dict],document_id:str="",layer:str="")->dict:
        """Для получения review_id укажи document_id и layer. Покажи эскиз пользователю. Проверить без записи до 100 словарей. kind и поля: line(start,end), circle(center,radius), polyline(points,closed), dimension(start,end,point), text(point,value,height), box(center,size), cylinder(center,radius,height). Координаты и size [x,y,z], points список [x,y], closed логическое. Единицы чертежа."""
        result=validate(items)
        result['sketch']=review24.geometry(items)
        if document_id and layer:result['review_id']=review24.issue(['nano',document_id,layer,items])
        return result

    if not edit:return

    @tool('Нанокад nanoCAD построение отрезок окружность полилиния текст размер ящик цилиндр',True)
    async def nano_draw(document_id:str,layer:str,items:list[dict],approved:bool=False,review_id:str="")->dict:
        """После nano_inspect, nano_preview и явного согласия пользователя на построение в сохранённой копии. Существующий слой. items как в nano_preview. Не сохраняет DWG, при ошибке не повторяй автоматически."""
        review24.confirm(review_id,['nano',document_id,layer,items],approved)
        validate(items)
        return await asyncio.to_thread(invoke,'draw',document_id,layer,items)

if __name__=='__main__':
    try:print(json.dumps(worker(*json.loads(sys.stdin.buffer.read())),allow_nan=False))
    except ValueError as exc:print(json.dumps(dict(failure=str(exc))))

