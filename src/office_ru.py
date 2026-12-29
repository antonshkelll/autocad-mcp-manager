"""Local profiles, Russian symbols and verified snapshots. Never overwrite a drawing."""
from pathlib import Path
import datetime,hashlib,json,uuid,re,shutil,os,math
from integrations import workspace,unique
from drawing_ru import live,drawing,finish,path_for
from quantities import txt,number,fields

def base():
    p=workspace()/'manager6'
    p.mkdir(exist_ok=True)
    if p.is_symlink() or p.is_junction() or p.resolve().parent!=workspace():raise ValueError('Недопустимый каталог профилей')
    return p
def label(name):
    if not re.fullmatch(r'[А-Яа-яЁёA-Za-z0-9_-]{1,48}',name):raise ValueError('Имя до 48 букв, цифр, _ и -')
    return name
def settings(data):
    fields(data,'organization layers stamp_block units scale project_code font sheet title')
    out={}
    for k,v in data.items():
        if k=='layers':
            if not isinstance(v,list) or len(v)>100:raise ValueError('Нужен список до 100 слоёв')
            out[k]=list(dict.fromkeys(txt(s,60) for s in v))
            if any(re.search(r'[<>/\\":;?*|=,]',s) for s in v):raise ValueError('Недопустимое имя слоя')
        elif k=='scale':out[k]=float(number(v))
        else:
            out[k]=txt(v,60)
            if '%<' in v or '%%' in v:raise ValueError('Поля AutoCAD запрещены')
    if 'font' in out and not re.fullmatch(r'[А-Яа-яЁёA-Za-z0-9 _-]+\.(?:ttf|shx)',out['font'],re.I):raise ValueError('Укажите имя файла шрифта без пути')
    if 'stamp_block' in out:label(out['stamp_block'])
    if out.get('units','mm') not in ('mm','cm','m'):raise ValueError('Единицы mm cm m')
    if out.get('sheet','A3') not in ('A0','A1','A2','A3','A4'):raise ValueError('Формат A0–A4')
    return out
def profile(name='',data=None):
    if not name:
        if data is not None:raise ValueError('Укажите имя')
        return {}
    p=base()/('office-'+label(name)+'.json')
    if p.is_symlink():raise ValueError('Недопустимый файл')
    if data is not None:
        clean=settings(data)
        with p.open('x',encoding='utf8') as f:json.dump(clean,f,ensure_ascii=False)
        return clean
    if not p.exists() or p.stat().st_size>50000:raise ValueError('Нет такого профиля')
    return settings(json.loads(p.read_text('utf8')))
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def history():
    rows=[]
    for f in sorted(base().glob('snap-*.json'),reverse=True)[:100]:
        if f.is_symlink() or f.stat().st_size>4096:continue
        row=json.loads(f.read_text('utf8'))
        rows.append(row)
    return rows
def snap(filename,note):
    note=txt(note,120)
    if filename:src=path_for(filename,'.dxf')
    else:
        src=Path(live('snapshot')['path'])
        if src.suffix.lower()!='.dwg' or src.is_symlink() or not src.is_absolute():raise ValueError('Требуется сохранённый DWG')
    return save_snapshot(src,note)
def save_snapshot(src,note):
    id=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:10]
    dst=base()/('snap-'+id+src.suffix.lower())
    h=digest(src)
    try:
        with src.open('rb') as a,dst.open('xb') as b:shutil.copyfileobj(a,b)
        if digest(dst)!=h or digest(src)!=h:raise ValueError('Файл изменился во время копирования')
        row=dict(id=id,name=src.name,note=note,sha256=h,size=dst.stat().st_size)
        with dst.with_suffix('.json').open('x',encoding='utf8') as f:json.dump(row,f,ensure_ascii=False)
    except Exception:
        dst.unlink(missing_ok=True)
        raise
    return row
def restore(id):
    if not re.fullmatch('[0-9]{8}-[0-9]{6}-[a-f0-9]{10}',id):raise ValueError('Нужен ID снимка')
    info=base()/('snap-'+id+'.json')
    if info.is_symlink() or info.stat().st_size>4096:raise ValueError('Некорректный снимок')
    row=json.loads(info.read_text('utf8'))
    ext=Path(row['name']).suffix.lower()
    if ext not in ('.dwg','.dxf') or row['id']!=id:raise ValueError('Неверные данные')
    src=info.with_suffix(ext)
    if src.is_symlink() or digest(src)!=row['sha256']:raise ValueError('Контрольная сумма не совпала')
    dest=unique(ext)
    with src.open('rb') as a,dest.open('xb') as b:shutil.copyfileobj(a,b)
    if digest(dest)!=row['sha256']:
        dest.unlink()
        raise ValueError('Ошибка копирования')
    return dict(file=dest.name,original=row['name'],note='Открыть восстановленную копию отдельно. Исходник не изменён.')
def symbols(items,office):
    if not 1<=len(items)<=300:raise ValueError('От 1 до 300 элементов')
    doc=drawing(office)
    m=doc.modelspace()
    for i,r in enumerate(items):
        fields(r,'kind x y width depth steps angle text')
        k=r['kind'];x,y=float(r['x']),float(r['y']);angle=float(r.get('angle',0))
        if not all(math.isfinite(a) and abs(a)<1e8 for a in (x,y,angle)):raise ValueError('Недопустимые координаты')
        w=float(number(r['width']));h=float(number(r['depth'])) if k not in ('door','north','level') else w
        b=doc.blocks.new('AR_'+label(k)+'_'+str(i+1))
        line=lambda a,c:b.add_line(a,c)
        rect=lambda a,c:b.add_lwpolyline([(0,0),(a,0),(a,c),(0,c)],close=True)
        if k=='door':
            line((0,0),(0,w));b.add_arc((0,0),w,0,90)
        elif k=='window':
            rect(w,h);line((0,h/2),(w,h/2))
        elif k in ('column','wall','opening'):
            rect(w,h)
            if k=='column':line((0,0),(w,h));line((0,h),(w,0))
        elif k=='stair':
            steps=r['steps']
            if type(steps)!=int or not 2<=steps<=100:raise ValueError('Число ступеней 2–100')
            rect(w,h)
            for j in range(1,steps):line((0,j*h/steps),(w,j*h/steps))
            line((w/2,0),(w/2,h));line((w/2,h),(.35*w,.85*h));line((w/2,h),(.65*w,.85*h))
        elif k=='axis':
            b.add_circle((0,0),w/2);line((0,w/2),(0,h+w/2))
        elif k in ('north','level'):
            line((0,0),(0,w))
            if k=='level':
                line((-w/3,w/3),(0,0));line((w/3,w/3),(0,0));line((0,w),(3*w,w))
            else:line((0,w),(-w/4,.6*w));line((0,w),(w/4,.6*w))
        else:raise ValueError('Неизвестный тип блока')
        if 'text' in r:
            text=txt(r['text'],32)
            if '%<' in text:raise ValueError('Недопустимый текст')
            b.add_text(text,height=min(150,w/3)).set_placement((-w/5,-w/6) if k=='axis' else (0,h+w*.1))
        m.add_blockref(b.name,(x,y),dxfattribs={'rotation':angle,'layer':'АР-Оси' if k=='axis' else 'АР-Контур'})
    return dict(file=finish(doc,office),blocks=len(items),note='Отдельные блоки DXF, размеры в мм. Условные эскизы, сверить с принятой легендой.')
