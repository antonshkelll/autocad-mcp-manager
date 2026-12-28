"""Read-only DWG inventory, DXF diagnostics, orthogonal views and symbol library."""
import json,sys,math,os,collections,subprocess
from pathlib import Path
from integrations import ROOT,workspace,unique,invoke,engine,boxes_checked
from quantities import txt,number,fields
SCALE={4:0.001,5:0.01,6:1,1:.0254,2:.3048}
def path_for(name,ext):
    p=workspace()/name
    if not name or Path(name).name!=name or ':' in name or p.suffix.lower()!=ext or p.is_symlink() or p.resolve().parent!=workspace() or p.stat().st_size>200000000:raise ValueError('Нужен файл из корня рабочей папки до 200 МБ')
    return p
def capture(mode):
    import win32com.client as com
    app=com.GetActiveObject('AutoCAD.Application')
    if not app.GetAcadState().IsQuiescent:raise ValueError('Завершите команду в AutoCAD')
    doc=app.ActiveDocument
    name=doc.Name
    if mode=='snapshot':
        if not doc.Saved or not doc.Path or not name.lower().endswith('.dwg'):raise ValueError('Сохраните DWG перед созданием копии')
        return dict(path=doc.FullName,name=name)
    data=dict(name=name,units=int(doc.GetVariable('INSUNITS')),layers=[l.Name for l in doc.Layers],entities=[],layouts=[],errors=[])
    for layout in doc.Layouts:
        if not layout.ModelType:data['layouts'].append(layout.Name)
        block=layout.Block
        if block.Count+len(data['entities'])>20000:raise ValueError('Более 20 000 объектов. Используйте отдельный DXF')
        for e in block:
            try:
                typ=e.ObjectName
                row=dict(type=typ,layer=e.Layer,id=e.Handle,space='Model' if layout.ModelType else layout.Name)
                if typ=='AcDbBlockReference':row['block']=e.EffectiveName
                if 'Dimension' in typ:row.update(value=float(e.Measurement),override=str(e.TextOverride or ''))
                if typ=='AcDb3dSolid':
                    lo,hi=e.GetBoundingBox()
                    row.update(volume=float(e.Volume),bounds=[list(lo),list(hi)])
                if typ in ('AcDbPolyline','AcDb2dPolyline','AcDbCircle','AcDbRegion','AcDbHatch') and getattr(e,'Closed',True):row['area']=float(e.Area)
                if typ=='AcDbLine':row['points']=[list(e.StartPoint),list(e.EndPoint)]
                if typ=='AcDbViewport' and not layout.ModelType:
                    row['locked']=bool(e.DisplayLocked)
                data['entities'].append(row)
            except Exception as exc:data['errors'].append(str(exc)[:100])
    if app.ActiveDocument.Name!=name:raise ValueError('Активный чертёж сменился')
    return data
def live(mode='audit'):
    if os.getenv('AUTOCAD_MCP_BACKEND')!='com':raise ValueError('Требуется AutoCAD COM')
    result=json.loads(invoke([sys.executable,'-X','utf8',ROOT/'drawing_ru.py',mode],65))
    if 'failure' in result:raise ValueError(result['failure'])
    return result
def dxf_data(filename):
    import ezdxf
    doc=ezdxf.readfile(path_for(filename,'.dxf'))
    data=dict(name=filename,units=int(doc.units),layers=[l.dxf.name for l in doc.layers],entities=[],layouts=[],errors=[])
    for layout in doc.layouts:
        if layout.name!='Model':data['layouts'].append(layout.name)
        if len(layout)+len(data['entities'])>50000:raise ValueError('До 50 000 объектов')
        for e in layout:
            typ=e.dxftype()
            row=dict(type=typ,layer=e.dxf.layer,id=e.dxf.handle,space=layout.name)
            if typ=='LINE':row['points']=[list(e.dxf.start),list(e.dxf.end)]
            if typ=='INSERT':row['block']=e.dxf.name
            if typ=='VIEWPORT' and e.dxf.id!=1:row['locked']=bool(e.dxf.flags&16384)
            if typ=='DIMENSION':row['override']=e.dxf.get('text','')
            if typ=='3DSOLID':data['errors'].append('Для объёма ACIS используйте открытый DWG')
            if typ=='CIRCLE':row['area']=math.pi*e.dxf.radius**2
            if typ=='LWPOLYLINE' and e.closed and not e.has_arc:
                pts=list(e.get_points('xy'))
                row['area']=abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(pts,pts[1:]+pts[:1])))/2
            data['entities'].append(row)
    return data
def inventory(filename=''):
    return dxf_data(filename) if filename else live()
def measure(data,layer,handles,mode,unit):
    if not handles and not layer:raise ValueError('Укажите слой или список handle без повторов')
    if len(set(handles))!=len(handles):raise ValueError('Повторный handle')
    factor={'mm':.001,'cm':.01,'m':1,'auto':SCALE.get(data['units'])}.get(unit)
    if not factor:raise ValueError('Неизвестны единицы. Укажите mm, cm или m')
    key={'volume':'volume','area':'area'}.get(mode)
    if not key:raise ValueError('area либо volume')
    rows=[r for r in data['entities'] if r['space']=='Model' and (not layer or r['layer']==layer) and (not handles or r['id'] in handles)]
    used=[r for r in rows if key in r]
    if not used or handles and set(handles)!={r['id'] for r in used}:raise ValueError('Выбор пуст или есть неизмеримые объекты. Проверьте handle, слой и тип')
    items=[dict(id=r['id'],value=round(r[key]*factor**(3 if key=='volume' else 2),9)) for r in used]
    return dict(name=data['name'],unit='м³' if key=='volume' else 'м²',total=round(math.fsum(r['value'] for r in items),9),items=items[:200],count=len(items),skipped=len(rows)-len(used),errors=data['errors'][:5],note='Сумма без объединения пересечений. Исключите дубли контуров и штриховок. При ошибках проверьте выбор вручную.')
def audit(data,profile):
    rows=data['entities'];issues=[];lines={};solids=[];dims=0
    def warn(kind,details):issues.append(dict(issue=kind,details=details))
    if not data['layouts']:warn('Нет листов','Проверить комплект')
    if data['units'] not in SCALE:warn('Неясны единицы',data['units'])
    for name in profile.get('layers',[]):
        if name not in data['layers']:warn('Нет слоя',name)
    if profile.get('units') and {'mm':4,'cm':5,'m':6}[profile['units']]!=data['units']:warn('Единицы расходятся с профилем',profile['units'])
    for r in rows:
        h=r['id']
        if 'DIMENSION' in r['type'].upper():
            dims+=1
            if r.get('override') and '<>' not in r['override']:warn('Переопределён размер',h)
        if 'points' in r:
            a,b=r['points']
            if math.dist(a,b)<1e-8:warn('Нулевая длина',h)
            key=(r['space'],*sorted(tuple(round(float(x),6) for x in pt) for pt in (a,b)))
            if key in lines:warn('Совпадающие линии',[lines[key],h])
            lines[key]=h
        if r.get('locked') is False:warn('Проверить фиксацию масштаба',h)
        if 'bounds' in r and r['space']=='Model':solids.append(r)
    if not dims:warn('Нет нативных размеров','Проверить размерные цепочки')
    for layout in data['layouts']:
        sheet=[r for r in rows if r['space']==layout and 'VIEWPORT' not in r['type'].upper()]
        if not sheet:warn('На листе нет оформления вне экранов',layout)
        if profile.get('stamp_block') and not any(r.get('block')==profile['stamp_block'] for r in sheet):warn('Не найден блок штампа',layout)
    if len(solids)>500:warn('Пересечения не проверялись','Более 500 тел')
    else:
        for i,r in enumerate(solids):
            for other in solids[:i]:
                a,b=r['bounds'];c,d=other['bounds']
                if all(min(y,v)-max(x,u)>1e-6 for x,y,u,v in zip(a,b,c,d)):warn('Пересечение габаритов, проверить collision_check',[r['id'],other['id']])
    return dict(name=data['name'],units=data['units'],objects=len(rows),layers=data['layers'][:150],layouts=data['layouts'][:100],dimensions=dims,issues=issues[:150],issue_count=len(issues),read_errors=len(data['errors']),examples=data['errors'][:5],scope='Верхний уровень. Пересечение габаритов не доказывает коллизию. Проверить полноту размеров, блоки, внешние ссылки, подписи и печать вручную. Не заключение о соответствии ГОСТ.')
def box_from_solid(r,scale):
    a,b=r['bounds'];size=[y-x for x,y in zip(a,b)]
    if not math.isclose(math.prod(size),r['volume'],rel_tol=1e-6):raise ValueError('Тело '+r['id']+' не является осевым ящиком. Для сложной геометрии укажите IFC')
    return [x*scale for x in a+size]
def triangles(boxes):
    boxes_checked(boxes)
    for x,y,z,l,w,h in boxes:
        p=[(x+(i&1)*l,y+((i>>1)&1)*w,z+((i>>2)&1)*h) for i in range(8)]
        for a,b,c,d in [(0,1,3,2),(4,5,7,6),(0,1,5,4),(2,3,7,6),(0,2,6,4),(1,3,7,5)]:
            yield p[a],p[b],p[c]
            yield p[c],p[d],p[a]
def ifc_mesh(filename):
    lib=engine()
    import ifcopenshell.geom as geom
    f=lib.open(str(path_for(filename,'.ifc')))
    config=geom.settings()
    config.set(config.USE_WORLD_COORDS,True)
    result=[]
    for e in f.by_type('IfcElement'):
        if not e.Representation or e.is_a('IfcOpeningElement'):continue
        shape=geom.create_shape(config,e)
        p=shape.geometry.verts;faces=shape.geometry.faces
        if len(result)+len(faces)//3>60000:raise ValueError('Для фасада выберите часть IFC до 60 тысяч треугольников')
        result.extend(tuple(tuple(p[3*j:3*j+3]) for j in faces[i:i+3]) for i in range(0,len(faces),3))
    if not result:raise ValueError('Нет геометрии IFC')
    return result
def segments(t,cut):
    pts=set()
    for a,b in zip(t,t[1:]+t[:1]):
        if (a[1]<=cut<b[1]) or (b[1]<=cut<a[1]):
            u=(cut-a[1])/(b[1]-a[1])
            pts.add(tuple(round(a[j]+u*(b[j]-a[j]),7) for j in (0,2)))
    return list(pts) if len(pts)==2 else []
def drawing(profile):
    import ezdxf
    doc=ezdxf.new('R2010',setup=True);doc.units=4
    for name,col in [('АР-Контур',7),('АР-Сечение',1),('АР-Подпись',3),('АР-Оси',5)]:
        doc.layers.add(name,color=col)
    for name in profile.get('layers',[]):
        if name not in doc.layers:doc.layers.add(name)
    if profile.get('font'):doc.styles.new('AR-TEXT',dxfattribs={'font':profile['font']})
    return doc
def paper(doc,profile):
    if not profile.get('sheet'):return
    from ezdxf import bbox
    w,h={'A0':(1189,841),'A1':(841,594),'A2':(594,420),'A3':(420,297),'A4':(210,297)}[profile['sheet']]
    lay=doc.layouts.get('Layout1')
    lay.page_setup(size=(w,h),units='mm',scale=(1,1))
    lay.add_lwpolyline([(20,5),(w-5,5),(w-5,h-5),(20,h-5)],close=True)
    b=bbox.extents(doc.modelspace())
    width,height=w-35,h-65
    minimum=max(b.size.x/width,b.size.y/height)*1.03
    scale=profile.get('scale',next((n for n in [1,2,5,10,20,25,50,100,200,500,1000,2000,5000] if n>=minimum),None))
    if not scale or scale<minimum:raise ValueError('Геометрия не помещается на лист. Увеличьте знаменатель масштаба или формат')
    if 'АР-Экран' not in doc.layers:doc.layers.add('АР-Экран',plot=False)
    lay.add_viewport(center=(25+width/2,55+height/2),size=(width,height),view_center_point=b.center.xy,view_height=height*scale,dxfattribs={'layer':'АР-Экран','flags':16384})
    block=doc.blocks.new(profile.get('stamp_block','АР-Штамп'))
    block.add_lwpolyline([(0,0),(180,0),(180,45),(0,45)],close=True)
    for i in range(1,5):block.add_line((0,i*9),(180,i*9))
    values=[('ORG',profile.get('organization','')),('CODE',profile.get('project_code','')),('TITLE',profile.get('title','')),('SCALE',f'1:{scale:g}'),('STATUS','Эскиз · проверить по шаблону организации')]
    for j,(tag,value) in enumerate(values):
        block.add_attdef(tag,insert=(3,39-j*9),height=2.5,dxfattribs={'style':'AR-TEXT' if profile.get('font') else 'Standard'})
    lay.add_blockref(block.name,(w-185,5)).add_auto_attribs(dict(values))
def finish(doc,profile):
    import ezdxf
    from ezdxf import zoom
    paper(doc,profile)
    zoom.extents(doc.modelspace())
    f=unique('.dxf')
    try:
        doc.saveas(f)
        reopened=ezdxf.readfile(f)
        if reopened.audit().has_errors or not len(reopened.modelspace()):raise ValueError('Проверка DXF не пройдена')
        return f.name
    except Exception:
        f.unlink(missing_ok=True)
        raise
def checked_mesh(faces,scale,volume=None):
    if not scale or not 4<=len(faces)<=60000:raise ValueError('Нужны единицы и замкнутая сетка до 60 тысяч треугольников')
    edges=collections.Counter()
    result=[]
    signed=[]
    for f in faces:
        if len(f)!=3 or any(len(p)!=3 or not all(math.isfinite(x) and abs(x*scale)<1e8 for x in p) for p in f):
            raise ValueError('Некорректная вершина')
        tri=tuple(tuple(round(x*scale,9) for x in p) for p in f)
        if len(set(tri))<3:continue
        if not result:origin=tri[0]
        a,b,c=[[p[i]-origin[i] for i in range(3)] for p in tri]
        signed.append((a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6)
        for u,v in zip(tri,tri[1:]+tri[:1]):edges[tuple(sorted((u,v)))]+=1
        result.append(tri)
    if not result or any(n!=2 for n in edges.values()):raise ValueError('Сетка не замкнута или содержит неоднозначные рёбра. Проверьте исходную геометрию')
    if volume is not None and (not math.isfinite(volume) or volume<=0 or not math.isclose(abs(math.fsum(signed)),volume*scale**3,rel_tol=.01)):
        raise ValueError('Объём сетки расходится с телом более чем на 1 %. Проверьте геометрию')
    return result

def native_mesh(data,handles):
    rows=data['objects']
    if not handles or len(handles)!=len(set(handles)) or [r['handle'] for r in rows]!=handles or sum(len(r['triangles']) for r in rows)>60000:
        raise ValueError('Ответ не соответствует выборке тел или превышен лимит')
    result=[]
    for row in rows:result.extend(checked_mesh(row['triangles'],SCALE.get(data['unit']),row['volume']))
    return result

def stl_mesh(filename,unit):
    import struct
    scale={'m':1,'mm':.001,'cm':.01}.get(unit)
    if not scale:raise ValueError('Уточните единицы STL: mm, cm или m')
    path=path_for(filename,'.stl')
    if path.stat().st_size>16000000:raise ValueError('STL больше 16 МБ')
    raw=path.read_bytes()
    if len(raw)<84:raise ValueError('Повреждён STL')
    n=struct.unpack_from('<I',raw,80)[0]
    if len(raw)==84+50*n:
        if n>60000:raise ValueError('До 60000 треугольников')
        faces=[(a[3:6],a[6:9],a[9:12]) for a in struct.iter_unpack('<12fH',raw[84:])]
    else:
        if not raw.lstrip().lower().startswith(b'solid'):raise ValueError('Неверная длина STL')
        faces=[];current=[]
        for line in raw.decode('ascii').splitlines():
            parts=line.lower().split()
            if not parts:continue
            if parts[0]=='vertex':
                if len(parts)!=4 or len(current)>=3:raise ValueError('Неверный STL')
                current.append(tuple(map(float,parts[1:])))
            if parts[0]=='endfacet':
                if len(current)!=3 or len(faces)>=60000:raise ValueError('Неверная грань STL или превышен лимит')
                faces.append(current);current=[]
        if current or b'endsolid' not in raw.lower():raise ValueError('Незавершённый STL')
    return checked_mesh(faces,scale)

def views(boxes,filename,handles,cut,profile,native=None,stl_unit=''):
    if sum(bool(x) for x in (boxes,filename,handles))!=1 or not math.isfinite(cut):raise ValueError('Выберите один источник и Y разреза в метрах')
    if handles and native is None:
        data=live()
        factor=SCALE.get(data['units'])
        if not factor:raise ValueError('Проверьте INSUNITS')
        boxes=[box_from_solid(r,factor) for r in data['entities'] if r['space']=='Model' and r['id'] in handles and 'volume' in r]
        if len(boxes)!=len(handles):raise ValueError('Проверьте идентификаторы 3D-тел')
    if native is not None:mesh=native_mesh(native,handles)
    elif filename.lower().endswith('.stl'):mesh=stl_mesh(filename,stl_unit)
    elif filename:mesh=ifc_mesh(filename)
    else:mesh=list(triangles(boxes))
    engine()
    from shapely import Polygon,LineString,union_all
    from shapely.ops import polygonize_full
    doc=drawing(profile);m=doc.modelspace()
    segs=[LineString(s) for t in mesh if (s:=segments(t,cut))]
    if not segs:raise ValueError('Плоскость разреза не пересекает модель. Уточните Y')
    polys,unused,dangles,invalid=polygonize_full(union_all(segs))
    if not invalid.is_empty:raise ValueError('Некорректные контуры сечения')
    if polys.is_empty:raise ValueError('Нет замкнутого сечения')
    xoff=0;counts=[]
    for label,i,j in [('Фасад XZ',0,2),('Фасад YZ',1,2),('План XY',0,1),('Разрез А–А, Y='+str(cut)+' м',-1,2)]:
        if i>=0:
            flat=[Polygon([(p[i],p[j]) for p in t]) for t in mesh]
            geom=union_all([p for p in flat if p.area>1e-12])
        else:geom=polys
        if geom.is_empty:raise ValueError('Пустой вид')
        x0,y0,x1,y1=geom.bounds
        count=0
        for g in getattr(geom,'geoms',[geom]):
            for ring in [g.exterior,*g.interiors]:
                m.add_lwpolyline([((x-x0)*1000+xoff,(y-y0)*1000) for x,y in list(ring.coords)[:-1]],close=True,dxfattribs={'layer':'АР-Сечение' if i<0 else 'АР-Контур'})
                count+=1
        counts.append(count)
        m.add_text(label,height=120,dxfattribs={'layer':'АР-Подпись'}).set_placement((xoff,-400))
        xoff+=max(4500,(x1-x0)*1000+1200)
    return dict(file=finish(doc,profile),contours=counts,open_fragments=sum(len(g.geoms) for g in (unused,dangles,invalid)),scope='DXF в мм. Ортогональные силуэты и контуры сечения, без скрытых рёбер, размеров и деталировки. Проверить проёмы и незамкнутые фрагменты.')
if __name__=='__main__':
    try:print(json.dumps(capture(sys.argv[1]),allow_nan=False))
    except Exception as exc:print(json.dumps(dict(failure=str(exc)[:250])))
