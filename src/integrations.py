"""Local adapters. No arbitrary commands, paths or script arguments from MCP."""
import os,sys,json,uuid,time,subprocess,asyncio,math,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parent
HOME=Path(os.environ['LOCALAPPDATA'])/'AutoCAD MCP Manager 6'
PF=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))
def workspace():
    p=Path(os.environ['ALLOWED_PATHS'])
    p.mkdir(parents=True,exist_ok=True)
    return p.resolve()
def unique(ext):
    return workspace()/(uuid.uuid4().hex+ext)
def blender():
    return next((p for p in sorted((PF/'Blender Foundation').glob('Blender */blender.exe'),reverse=True) if p.is_file()),None)
def invoke(cmd,timeout=18):
    return subprocess.run(cmd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW).stdout
def revit_setup():
    import xml.etree.ElementTree as ET
    for year in range(2021,2025):
        d=PF/'Autodesk'/f'Revit {year}'
        if not (d/'RevitAPIUI.dll').exists():continue
        folder=HOME/'revit'/str(year)
        folder.mkdir(parents=True,exist_ok=True)
        dll=folder/'Manager6.dll'
        manifest=Path(os.environ['APPDATA'])/'Autodesk/Revit/Addins'/str(year)/'AutoCADMcpManager6.addin'
        if manifest.exists():continue
        invoke([Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe','/target:library','/platform:x64','/out:'+str(dll),'/r:System.Web.Extensions.dll','/r:'+str(d/'RevitAPIUI.dll'),'/r:'+str(d/'RevitAPI.dll'),ROOT/'Revit6.cs'])
        root=ET.Element('RevitAddIns')
        add=ET.SubElement(root,'AddIn',Type='Application')
        for k,v in dict(Name='AutoCAD MCP Manager 6',Assembly=str(dll),AddInId='9E16CDA9-8FC0-4670-BBBD-33AB5899FE99',FullClassName='Manager6.Reader',VendorId='ACM6').items():ET.SubElement(add,k).text=v
        manifest.parent.mkdir(parents=True,exist_ok=True)
        with manifest.open('xb') as f:ET.ElementTree(root).write(f,encoding='utf-8',xml_declaration=True)
def remove_revit():
    import xml.etree.ElementTree as ET
    for year in range(2021,2025):
        manifest=Path(os.environ['APPDATA'])/'Autodesk/Revit/Addins'/str(year)/'AutoCADMcpManager6.addin'
        dll=HOME/'revit'/str(year)/'Manager6.dll'
        if manifest.is_file() and not manifest.is_symlink() and ET.parse(manifest).findtext('AddIn/Assembly')==str(dll):
            manifest.unlink()
            dll.unlink(missing_ok=True)
def revit(kind,offset=0):
    if kind not in ('status','families','elements','schedules') or not 0<=offset<=1000000:raise ValueError('Параметры Revit')
    folder=HOME/'revit'
    folder.mkdir(parents=True,exist_ok=True)
    req=folder/(uuid.uuid4().hex+'.req')
    out=req.with_suffix('.out')
    try:
        tmp=req.with_suffix('.tmp')
        tmp.write_text(kind+' '+str(offset))
        tmp.rename(req)
        for i in range(40):
            if out.exists():return json.loads(out.read_text('utf-8-sig'))
            time.sleep(.1)
        raise TimeoutError('Нет ответа Revit. Откройте один проект и завершите команду.')
    finally:
        for p in (req,out):p.unlink(missing_ok=True)
def engine():
    if str(ROOT/'ifc') not in sys.path:sys.path.insert(0,str(ROOT/'ifc'))
    import ifcopenshell as lib
    return lib
def probe_one(k,live):
    try:
        if k=='ifc':
            return 'Готов · IFC4' if engine().file(schema='IFC4').schema=='IFC4' else 'Ошибка IFC'
        if not live:return 'Пропущено'
        if k=='acad':
            code="import win32com.client as c;a=c.GetActiveObject('AutoCAD.Application');assert a.GetAcadState().IsQuiescent;d=a.ActiveDocument;assert d.Name.lower().endswith('.dwg');print(d.Layers.Count)"
            return 'Готов · слоёв '+str(int(invoke([sys.executable,'-c',code],7)))
        if k=='blender':
            exe=blender()
            if not exe:return 'Не найден'
            out=invoke([exe,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',ROOT/'scene6.py'])
            return 'Готов · фоновый режим' if b'CAD6_READY' in out else 'Нет ответа'
        if not list((PF/'Autodesk').glob('Revit */Revit.exe')):return 'Не найден'
        if not any((PF/'Autodesk'/f'Revit {y}/RevitAPIUI.dll').exists() for y in range(2021,2025)):return 'Нет совместимого модуля'
        if live==2:revit_setup()
        return 'Готов · чтение' if revit('status')['ok'] else 'Откройте проект'
    except TimeoutError:return 'Перезапустите Revit'
    except Exception:return {'acad':'Нет доступа к DWG','blender':'Ошибка запуска','ifc':'Ошибка библиотеки','revit':'Ошибка модуля'}[k]
def probe(live=True):
    keys=['acad','blender','ifc','revit']
    from roof import status
    with ThreadPoolExecutor(5) as pool:
        extra=pool.submit(status,live)
        result=dict(zip(keys,pool.map(lambda k:probe_one(k,live),keys)))
        try:result.update(extra.result())
        except Exception:result.update(nano='Недоступен',lira='Недоступна')
        return result
def boxes_checked(boxes):
    if not 1<=len(boxes)<=500:raise ValueError('1–500 тел')
    for b in boxes:
        if len(b)!=6 or not all(math.isfinite(x) and abs(x)<1e6 for x in b) or min(b[3:])<=0:raise ValueError('Нужны x,y,z и три положительных размера в метрах')
def create(boxes):
    boxes_checked(boxes)
    lib=engine()
    from ifcopenshell.api import root,unit,context,aggregate,spatial,geometry,pset
    import numpy as np
    f=lib.file(schema='IFC4')
    obj=lambda t:root.create_entity(f,ifc_class=t,name=t)
    project=obj('IfcProject')
    unit.assign_unit(f,units=[unit.add_si_unit(f,unit_type='LENGTHUNIT')])
    model=context.add_context(f,context_type='Model')
    body=context.add_context(f,context_type='Model',context_identifier='Body',target_view='MODEL_VIEW',parent=model)
    parent=project
    for t in ['IfcSite','IfcBuilding','IfcBuildingStorey']:
        child=obj(t)
        aggregate.assign_object(f,products=[child],relating_object=parent)
        parent=child
    for x,y,z,l,w,h in boxes:
        element=obj('IfcBuildingElementProxy')
        spatial.assign_container(f,products=[element],relating_structure=parent)
        volume=pset.add_qto(f,product=element,name='Qto_BuildingElementProxyBaseQuantities')
        pset.edit_qto(f,qto=volume,properties={'NetVolume':float(l*w*h)})
        shape=geometry.add_wall_representation(f,context=body,length=l,thickness=w,height=h)
        geometry.assign_representation(f,product=element,representation=shape)
        m=np.eye(4);m[:3,3]=[x,y,z]
        geometry.edit_object_placement(f,product=element,matrix=m)
    path=unique('.ifc')
    f.write(str(path))
    if len(lib.open(str(path)).by_type('IfcElement'))!=len(boxes):raise ValueError('Ошибка проверки IFC')
    return dict(file=path.name,volume_m3=sum(l*w*h for x,y,z,l,w,h in boxes),count=len(boxes))
def inspect_ifc(filename,offset):
    p=(workspace()/filename).resolve()
    if p.parent!=workspace() or p.suffix.lower()!='.ifc' or p.stat().st_size>200000000 or offset<0:raise ValueError('Нужен IFC в рабочей папке до 200 МБ')
    lib=engine()
    from ifcopenshell.util.element import get_psets
    f=lib.open(str(p))
    items=f.by_type('IfcElement')
    return dict(schema=f.schema,total=len(items),elements=[dict(id=e.GlobalId,type=e.is_a(),name=e.Name,properties=get_psets(e,psets_only=True),quantities=get_psets(e,qtos_only=True)) for e in items[offset:offset+25]])
def render(boxes,color,camera,power):
    boxes_checked(boxes)
    if len(color)!=3 or not all(0<=c<=1 for c in color) or len(camera)!=3 or not all(abs(c)<1e6 for c in camera) or not 0<power<=1e7:raise ValueError('Проверьте RGB, камеру и свет')
    exe=blender()
    if not exe:raise ValueError('Blender не найден')
    p=unique('.json')
    try:
        p.write_text(json.dumps([boxes,color,camera,power]))
        log=invoke([exe,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',ROOT/'scene6.py','--',p],180)
        for ext in ('.png','.blend'):
            if not p.with_suffix(ext).stat().st_size:raise ValueError(ext)
        actual=next((json.loads(row[12:]) for row in log.splitlines() if row.startswith(b'CAD6_CAMERA ')),None)
        return dict(image=str(p.with_suffix('.png')),scene=str(p.with_suffix('.blend')),camera=actual)
    finally:p.unlink(missing_ok=True)
def register(server):
    def tool(title,edit=False):
        def wrap(fn):
            return server.cad_tool(summary=title,cost='mutate' if edit else 'read')(server.mcp.tool(tags={'create' if edit else 'query'},annotations={'readOnlyHint':not edit})(fn))
        return wrap
    @tool('Проверить приложения')
    async def app_status()->dict:
        """Проверить AutoCAD, фоновый Blender, библиотеку IFC Revit, nanoCAD и наличие ЛИРЫ. Для ЛИРЫ только обмен файлами."""
        return await asyncio.to_thread(probe)
    @tool('Свойства и объёмы IFC')
    async def ifc_read(filename:str,offset:int=0)->dict:
        """Файл IFC в рабочей папке. 25 элементов, свойства и записанные количества в единицах проекта. Не угадывай отсутствующие объёмы."""
        return await asyncio.to_thread(inspect_ifc,filename,offset)
    @tool('Чтение проекта Revit')
    async def revit_read(kind:str='status',offset:int=0)->dict:
        """Один открытый Revit. families — семейства, elements — элементы, schedules — список ведомостей. По 100 записей."""
        return await asyncio.to_thread(revit,kind,offset)
    if server.config.settings.read_only:return
    @tool('Создать IFC4',True)
    async def ifc_create(boxes:list[list[float]])->dict:
        """Отдельный IFC4 из тел [x,y,z,длина,ширина,высота] в метрах от нижнего угла. Сумма объёмов без вычета пересечений."""
        return await asyncio.to_thread(create,boxes)
    @tool('Рендер Blender',True)
    async def blender_scene(boxes:list[list[float]],color:list[float],camera:list[float],power:float=1200)->dict:
        """Создать новую сцену и PNG. Тела [x,y,z,длина,ширина,высота] от нижнего угла в метрах, цвет RGB 0–1, камера XYZ (автоматически отдаляется для полного кадра), мощность света Вт."""
        return await asyncio.to_thread(render,boxes,color,camera,power)
    @tool('Копия сохранённого DWG',True)
    async def backup_dwg()->dict:
        """Скопировать последнюю сохранённую версию текущего DWG. При несохранённых изменениях остановиться."""
        if os.getenv('AUTOCAD_MCP_BACKEND')!='com':raise ValueError('Нет AutoCAD')
        code="import win32com.client as c,json;d=c.GetActiveObject('AutoCAD.Application').ActiveDocument;print(json.dumps([d.FullName,bool(d.Saved)]))"
        src,saved=json.loads(await asyncio.to_thread(invoke,[sys.executable,'-c',code]))
        if not saved or not src.lower().endswith('.dwg'):raise ValueError('Сначала сохраните DWG')
        dest=unique('.dwg')
        shutil.copyfile(src,dest)
        return dict(path=str(dest))
