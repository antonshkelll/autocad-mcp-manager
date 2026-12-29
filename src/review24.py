"""Lightweight projections and single-use review IDs for one MCP session."""
import hashlib,json,math,secrets,time,threading
from collections import Counter
import roof
_pending={}
_lock=threading.Lock()

def fingerprint(data):
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()).hexdigest()

def issue(data):
    key=secrets.token_hex(16)
    with _lock:
        if len(_pending)>=64:_pending.pop(next(iter(_pending)))
        _pending[key]=(fingerprint(data),time.monotonic()+600)
    return key

def confirm(key,data,approved):
    with _lock:item=_pending.pop(key,None)
    if not approved or not item or item[1]<time.monotonic() or item[0]!=fingerprint(data):
        raise ValueError('Нужны новый предпросмотр без изменений и явное согласие пользователя.')

def sketch(lines):
    # Bounded orthographic sketches for chat, Y and Z up.
    out={}
    for axis,label in [(1,'XY'),(2,'XZ')]:
        xs=[p[0] for line in lines for p in line]
        ys=[p[axis] for line in lines for p in line]
        x,y=min(xs),min(ys)
        w,h=max(xs)-x,max(ys)-y
        scale=min(54/max(w,1e-10),22/max(h,1e-10))
        grid=[[' ']*55 for _ in range(12)]
        def pos(p):return round((p[0]-x)*scale),round((p[axis]-y)*scale/2)
        for a,b in lines:
            u,v=pos(a);i,j=pos(b)
            n=max(abs(i-u),abs(j-v),1)
            for k in range(n+1):grid[round(v+(j-v)*k/n)][round(u+(i-u)*k/n)]='#'
        out[label]=dict(extent=[x,y,x+w,y+h],view='\n'.join(''.join(row).rstrip() for row in reversed(grid)))
    return out

def geometry(items):
    lines=[]
    for item in items:
        k=item['kind']
        if k in ('dimension','line'):
            a,b=item['start'],item['end']
            lines.append((a,b))
            if k=='dimension':lines.extend([(a,item['point']),(b,item['point'])])
        elif k=='polyline':
            ps=[[*p,0] for p in item['points']]
            if item['closed']:ps.append(ps[0])
            lines.extend(zip(ps,ps[1:]))
        elif k=='text':lines.append((item['point'],item['point']))
        else:
            x,y,z=item['center']
            if k=='box':
                a,b,h=[v/2 for v in item['size']]
                xy=[(-a,-b),(a,-b),(a,b),(-a,b)]
            else:
                r=item['radius'];h=item.get('height',0)/2
                xy=[(r*math.cos(i*math.pi/12),r*math.sin(i*math.pi/12)) for i in range(24)]
            for dz in {-h,h}:
                ps=[(x+i,y+j,z+dz) for i,j in xy]
                lines.extend(zip(ps,ps[1:]+ps[:1]))
            if h:lines.extend(((x+i,y+j,z-h),(x+i,y+j,z+h)) for i,j in xy)
    return sketch(lines)

def manifest(key):
    import re
    if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError('Неверный ID')
    raw=roof.checked('roof_'+key+'.json','.json').read_bytes()
    if roof.digest(raw)[:32]!=key:raise ValueError('Изменён паспорт')
    return json.loads(raw)

def changes(old,new):
    def index(ctx):
        m={x['source']:x for x in ctx['members']}
        if len(m)!=len(ctx['members']) or not all(m):raise ValueError('Неоднозначные номера осей')
        return m
    def origin(ctx):return ctx.get('source_identity') or ctx.get('snapshot_of') or ctx['source']
    if origin(old)!=origin(new):raise ValueError('Для сравнения нужен тот же исходный файл')
    a,b=index(old),index(new)
    diff={'added':sorted(b.keys()-a.keys()),'removed':sorted(a.keys()-b.keys())}
    for k in ('xyz_mm','section','layer'):
        diff[k]=sorted(i for i in a.keys()&b.keys() if a[i][k]!=b[i][k])
    return {k:dict(count=len(v),handles=v[:40]) for k,v in diff.items()}

def calculation(name):
    if name.lower().startswith(('calc_','draft_')):raise ValueError('Сначала подготовьте и сохраните модель под новым именем')
    path=roof.checked(name,'.lir')
    if not path.stat().st_size:raise ValueError('Пустой файл')
    return ['calculate',name,roof.file_hash(path)]

def review(transfer='',previous='',filename=''):
    if bool(transfer)==bool(filename):raise ValueError('Укажите либо ID передачи, либо готовый LIR')
    if filename:
        if previous:raise ValueError('Сравнение доступно для двух передач осей')
        data=calculation(filename)
        return dict(file=filename,sha256=data[-1],review_id=issue(data),action='Запуск расчёта новой копии. Содержимое LIR не проверено. Подтвердите нагрузки, опоры и сечения.')
    ctx=roof.read_context(transfer)
    rows=ctx['members']
    lines=[x['xyz_mm'] for x in rows]
    return dict(preview_mm=sketch(lines),axes=len(rows),ignored=ctx['ignored'],
        sections=dict(Counter(x['section'] for x in rows)),
        changes=changes(manifest(previous),ctx) if previous else None,
        review_id=issue(['scheme',transfer]),action='Новая схема КЭ 10 без нагрузок, опор и жёсткостей. Сравнение по handle одного исходника. Сверьте активный DWG со снимком.')

