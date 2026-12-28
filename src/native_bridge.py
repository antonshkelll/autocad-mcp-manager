"""AutoCAD 2021 .NET bridge. Only the fixed command and a random id enter the command line."""
import json,math,os,re,sys,time,uuid
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here)
sys.path.insert(0,str(here/'pro'))
from server import mcp,cad_tool,Context,ToolError,_backend,_require_3d,config
from discovery.aliases import TOOL_ALIASES,ToolAliases

def handle(value):
    if not isinstance(value,str) or not re.fullmatch('[1-9A-Fa-f][0-9A-Fa-f]{0,15}',value):
        raise ToolError('Provide a hexadecimal AutoCAD handle, not an ObjectID.')
    return value.upper()

def exchange(doc,op,params):
    if not str(doc.Application.Version).startswith('24.0'):
        raise ToolError('Native tools target full AutoCAD 2021 only.')
    if doc.GetVariable('CMDACTIVE') or (op not in ('sheet','screen','viewport','level','section') and not doc.GetVariable('TILEMODE')) or not doc.FullName:
        raise ToolError('Open a saved DWG, select Model and finish active commands.')
    jobs=Path(os.environ['LOCALAPPDATA'])/'AutoCAD MCP Manager 6'/'jobs'
    jobs.mkdir(parents=True,exist_ok=True)
    if jobs.is_symlink() or jobs.is_junction():raise ToolError('Invalid job directory')
    token=uuid.uuid4().hex
    job=jobs/token
    req=job.with_suffix('.json')
    out=job.with_suffix('.out')
    with req.open('x',encoding='utf8') as f:
        json.dump(dict(op=op,doc=doc.FullName,expires=int(time.time())+20,**params),f,allow_nan=False)
    try:
        import win32process,win32file
        pid=win32process.GetWindowThreadProcessId(int(doc.Application.HWND))[1]
        try:
            pipe=win32file.CreateFile(r'\\.\pipe\CadMcp6-'+str(pid),0x40000000,0,None,3,0,None)
        except OSError:
            pipe=None
        if pipe is not None:
            try:win32file.WriteFile(pipe,token.encode('ascii'))
            finally:pipe.Close()
        else:doc.SendCommand('ACMCP6RUN '+token+'\r')
        until=time.monotonic()+8
        while not out.exists() and time.monotonic()<until:time.sleep(.1)
        if not out.exists():
            raise ToolError('No response from CadMcp6. Check plug-in loading and drawing before retrying. Do not retry automatically.')
        data=json.loads(out.read_text('utf-8-sig'))
        if not data.get('ok'):raise ToolError(str(data.get('error','AutoCAD error')))
        return data
    finally:
        for ext in ('.json','.out','.active'):
            try:job.with_suffix(ext).unlink(missing_ok=True)
            except OSError:pass

def preview(data,params):
    """Три проекции планируемых объектов без фона DWG."""
    import base64,io
    from PIL import Image,ImageDraw
    from mcp.types import ImageContent,TextContent
    image=Image.new('RGB',(1080,380),'#14202d')
    draw=ImageDraw.Draw(image)
    shapes=data['geometry']
    for col,(a,b,label) in enumerate([(0,1,'XY'),(0,2,'XZ'),(1,2,'YZ')]):
        lo=[min(g['min'][k] for g in shapes) for k in (a,b)]
        hi=[max(g['max'][k] for g in shapes) for k in (a,b)]
        scale=315/max(hi[0]-lo[0],hi[1]-lo[1],1e-8)
        def xy(p):
            return (col*360+180+(p[a]-(lo[0]+hi[0])/2)*scale,200-(p[b]-(lo[1]+hi[1])/2)*scale)
        draw.text((col*360+16,10),label,fill='white')
        color='#64e0d2'
        if 'sections' in params:
            prev=None
            for x,y,z,r in params['sections']:
                u,v=xy([x,y,z])
                d=r*scale
                if b==1:draw.ellipse((u-d,v-d,u+d,v+d),outline=color,width=2)
                else:
                    draw.line((u-d,v,u+d,v),fill=color,width=2)
                    if prev:
                        for sign in (-1,1):draw.line((prev[0]+sign*prev[2],prev[1],u+sign*d,v),fill=color)
                    prev=u,v,d
        else:
            for i,g in enumerate(shapes):
                if 'boxes' in params and b==1:
                    x,y,z,w,d,h,t=params['boxes'][i]
                    draw.polygon([xy([x+u*math.cos(t)-v*math.sin(t),y+u*math.sin(t)+v*math.cos(t),z]) for u,v in [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]],outline=color,width=2)
                else:
                    x,y=xy(g['min']);u,v=xy(g['max'])
                    draw.rectangle((x,v,u,y),outline=color)
    buf=io.BytesIO()
    image.save(buf,'PNG')
    data['note']='Схема проекций новых элементов без окружения. LOFT показан по сечениям, таблица и текст по габаритам. Записи в DWG нет.'
    return [TextContent(type='text',text=json.dumps(data,ensure_ascii=False)),ImageContent(type='image',data=base64.b64encode(buf.getvalue()).decode(),mimeType='image/png')]

async def run(ctx,op,**params):
    _require_3d()
    if config.settings.read_only or os.getenv('AUTOCAD_MCP_BACKEND')!='com':raise ToolError('COM editing required')
    from backends.com_backend import ComBackend,_acad_doc
    backend=_backend(ctx)
    if not isinstance(backend,ComBackend):raise ToolError('Live COM required')
    result=await backend._run(lambda:exchange(_acad_doc(),op,params))
    if op in ('parts','profile','loft_auto','sheet') and not result['committed']:
        return preview(result,params)
    return result

def distance(x):
    if not 0<x<1e9:raise ToolError('Expected positive distance in drawing units')
    return x

def install_native_hatch():
    # AutoCAD 2021 ActiveX AcPatternType.acHatchPatternTypePreDefined == 1.
    from backends import com_backend as cad
    import pythoncom,win32com.client
    def create(self,pattern,boundary_points,scale=1.0,angle=0.0,layer=None,color=None,xdata=None):
        prepared=cad.prepare_xdata(xdata)
        pts=[tuple(map(float,p)) for p in boundary_points]
        if pts and pts[0]==pts[-1]:pts.pop()
        if not 3<=len(pts)<=10000 or len(set(pts))!=len(pts) or any(len(p)!=2 or not all(map(math.isfinite,p)) for p in pts):
            raise ToolError('Нужны разные вершины замкнутого контура XY')
        if not math.isfinite(angle) or not 0<scale<1e9 or not pattern.strip():
            raise ToolError('Проверьте образец, масштаб и угол штриховки')
        def sync():
            space=cad._msp()
            outline=space.AddLightWeightPolyline(cad._av([v for p in pts for v in p]))
            hatch=None
            attached=False
            try:
                outline.Closed=True
                if not outline.Area>0:raise ToolError('Площадь контура должна быть положительной')
                outer=win32com.client.VARIANT(pythoncom.VT_ARRAY|pythoncom.VT_DISPATCH,[outline])
                hatch=space.AddHatch(1,pattern.strip().upper(),False)
                hatch.AppendOuterLoop(outer)
                attached=True
                if pattern.strip().upper()!='SOLID':
                    hatch.PatternScale=float(scale)
                    hatch.PatternAngle=math.radians(angle)
                hatch.Evaluate()
                cad._apply_entity_attrs(hatch,layer,color,None)
                cad._attach_xdata(hatch,prepared)
                cad._regen(hatch)
                if hatch.ObjectName!='AcDbHatch':raise ToolError('Тип штриховки не подтверждён')
                return cad._entity_info(hatch)
            except Exception:
                if attached:hatch.Delete()
                raise
            finally:
                outline.Delete()
        return cad._job_named(sync,'entity_create_hatch')
    cad.ComBackend._create_hatch_job=create


def register():
    install_native_hatch()
    for name,words in {
        'solid_loft':'loft лофт сечения сечениям переход',
        'solid_sweep':'sweep протянуть протягивание траектории профиль труба перила',
        'solid_edges':'edges ребра рёбра грани',
        'solid_fillet':'filletedge скруглить скругление сопряжение',
        'solid_chamfer':'chamferedge фаска фаску'
    }.items():TOOL_ALIASES[name]=ToolAliases(synonyms=tuple(words.split()))

    @cad_tool(summary='LOFT: solid through ordered closed profiles in AutoCAD 2021',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def solid_loft(profiles:list[str],ctx:Context=None)->dict:
        """Построй тело по 2–64 замкнутым плоским контурам в заданном порядке. Если контуров ещё нет, используй loft_from_profiles для круглых сечений."""
        seq=[handle(h) for h in profiles]
        if not 2<=len(seq)<=64 or len(set(seq))!=len(seq):raise ToolError('Need 2–64 different profiles')
        return await run(ctx,'loft',profiles=seq)

    @cad_tool(summary='SWEEP: sweep closed profile along a curve',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def solid_sweep(profile:str,path:str,ctx:Context=None)->dict:
        """Протяни замкнутый профиль вдоль кривой. Передай идентификаторы профиля и пути, совмести профиль с началом пути."""
        seq=[handle(profile),handle(path)]
        if seq[0]==seq[1]:raise ToolError('Profile and path must differ')
        return await run(ctx,'sweep',profiles=seq)

    @cad_tool(summary='List solid edges with adjacent faces and endpoints',cost='read')
    @mcp.tool(tags={'solid'},annotations={'readOnlyHint':True})
    async def solid_edges(source:str,ctx:Context=None)->dict:
        """Получи пары ребро и грань для тела. Повторяй после каждой правки."""
        return await run(ctx,'edges',source=handle(source))

    @cad_tool(summary='3D fillet on a single solid edge',cost='mutate')
    @mcp.tool(tags={'solid'},annotations={'destructiveHint':True})
    async def solid_fillet(source:str,edge:int,radius:float,ctx:Context=None)->dict:
        """Скругли одно ребро по радиусу. Сначала запроси solid_edges и уточни неоднозначный выбор."""
        return await run(ctx,'fillet',source=handle(source),edge=edge,a=distance(radius))

    @cad_tool(summary='3D chamfer on one solid edge and adjacent face',cost='mutate')
    @mcp.tool(tags={'solid'},annotations={'destructiveHint':True})
    async def solid_chamfer(source:str,edge:int,face:int,distance1:float,distance2:float,ctx:Context=None)->dict:
        """Сними фаску по двум расстояниям. Выбери ребро и смежную грань из solid_edges."""
        return await run(ctx,'chamfer',source=handle(source),edge=edge,face=face,a=distance(distance1),b=distance(distance2))

    import server
    drafting={
        'dimension_linear':'размер размеры линейный горизонтальный вертикальный',
        'dimension_aligned':'размер размеры параллельный наклонный расстояние',
        'dimension_angular':'угловой угол размер',
        'dimension_radius':'радиус радиальный размер',
        'dimension_diameter':'диаметр диаметральный размер',
        'entity_create_hatch':'штриховка заштрихуй заштриховать заливка штриховку',
        'leader_create_mleader':'выноска мультивыноска',
        'entity_create_mtext':'многострочный текст надпись',
        'entity_create_table':'таблица спецификация ведомость',
        'block_create_from_entities':'блок создай объединить',
        'block_insert':'вставить блок вставка'
    }
    for name,words in drafting.items():
        prev=TOOL_ALIASES.get(name,ToolAliases())
        TOOL_ALIASES[name]=ToolAliases(acad=prev.acad,synonyms=prev.synonyms+tuple(words.split()))
    policy=("В DWG создавай редактируемые объекты AutoCAD. Размеры только DIMENSION через dimension_linear, dimension_aligned, dimension_angular, dimension_radius, dimension_diameter. "
            "Для штриховки и заливки используй entity_create_hatch (HATCH, замкнутый контур XY). Не имитируй размеры и штриховку линиями и текстом. "
            "Применяй leader_create_mleader, entity_create_mtext, entity_create_table, block_create_from_entities и block_insert. "
            "Проверь тип и handle результата. При ошибке сообщи причину и спроси перед упрощением. Не разбивай объекты.")
    base_instructions=server._server_instructions
    def instructions(*args,**kwargs):
        return policy+'\n'+base_instructions(*args,**kwargs)
    server._server_instructions=instructions
    server.mcp.instructions=policy+'\n'+(server.mcp.instructions or '')
    def coords(v,n=3):
        if len(v)!=n or any(not math.isfinite(x) or abs(x)>1e8 for x in v):
            raise ToolError('Проверьте число координат и диапазон значений')
        return v

    def requirements(expected,tolerance):
        if not 0<=tolerance<=10000:raise ToolError('Проверьте допуск')
        if expected is not None:
            if min(coords(expected))<0:raise ToolError('Размеры не могут быть отрицательными')
        return dict(expected=expected,tolerance=tolerance)

    async def parts(ctx,boxes,apply,expected,tolerance):
        return await run(ctx,'parts',boxes=boxes,apply=apply,**requirements(expected,tolerance))

    @cad_tool(summary='Профиль на высоте Z',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def profile_3d(center:list[float],radius:float,apply:bool=False,ctx:Context=None):
        """Создай круг в плоскости XY с центром [X,Y,Z] и радиусом. Сначала предпросмотр. После согласования apply=true. Для LOFT передай полученный handle."""
        return await run(ctx,'profile',sections=[coords(center)+[distance(radius)]],apply=apply)

    @cad_tool(summary='Тело по круглым сечениям на разных высотах',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def loft_from_profiles(sections:list[list[float]],expected:list[float]|None=None,tolerance:float=0.01,apply:bool=False,ctx:Context=None):
        """LOFT без готовых контуров. Дай 2–64 сечения [X,Y,Z,радиус] по возрастанию Z. Сверь expected=[длина,ширина,высота]. После согласования повтори с apply=true."""
        if not 2<=len(sections)<=64:raise ToolError('Нужно 2–64 сечения')
        for s in sections:distance(coords(s,4)[3])
        if any(a[2]>=b[2] for a,b in zip(sections,sections[1:])):raise ToolError('Высоты должны возрастать')
        return await run(ctx,'loft_auto',sections=sections,apply=apply,**requirements(expected,tolerance))

    def opening(origin,w,h,d,f,door):
        x,y,z=coords(origin)
        for v in (w,h,d,f):distance(v)
        if min(w,h)<=2*f:raise ToolError('Рама слишком широкая')
        boxes=[[x+u,y+d/2,z+h/2,f,d,h,0] for u in (f/2,w-f/2)]
        boxes.append([x+w/2,y+d/2,z+h-f/2,w-2*f,d,f,0])
        if not door:boxes.append([x+w/2,y+d/2,z+f/2,w-2*f,d,f,0])
        boxes.append([x+w/2,y+d/2,z+(h-f)/2 if door else z+h/2,w-2*f,min(d,40 if door else 6),h-(f if door else 2*f),0])
        return boxes

    @cad_tool(summary='Окно с рамой и стеклом',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def window_3d(origin:list[float],width:float,height:float,depth:float=70,frame:float=50,apply:bool=False,ctx:Context=None):
        """Окно в готовом проёме. origin — левый нижний передний угол XYZ, ширина по X, глубина по Y, высота по Z, мм. Четыре бруска и пластина стекла до 6 мм без материала. Проверь предпросмотр перед apply=true."""
        return await parts(ctx,opening(origin,width,height,depth,frame,False),apply,[width,depth,height],.01)

    @cad_tool(summary='Дверь с коробкой и полотном',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def door_3d(origin:list[float],width:float,height:float,depth:float=100,frame:float=50,apply:bool=False,ctx:Context=None):
        """Дверь для готового проёма в мм. Начало XYZ слева снизу спереди. Ширина X, глубина Y, высота Z. Три бруска и закрытое полотно. После проверки примени apply=true."""
        return await parts(ctx,opening(origin,width,height,depth,frame,True),apply,[width,depth,height],.01)

    @cad_tool(summary='Эскиз винтовой лестницы',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def spiral_staircase_3d(origin:list[float],inner_radius:float,outer_radius:float,rise:float,steps:int,tread:float,thickness:float,turns:float=1,apply:bool=False,ctx:Context=None):
        """Эскиз прямоугольных ступеней вокруг оси XYZ. rise — общий подъём, tread — ширина ступени по касательной. До apply=true проверь габариты, затем collision_check со стенами. Не подтверждает безопасность лестницы."""
        x,y,z=coords(origin)
        for v in (inner_radius,outer_radius,rise,tread,thickness):distance(v)
        if not 2<=steps<=100 or outer_radius<=inner_radius or thickness>=rise/steps or not 0<abs(turns)<=10:raise ToolError('Проверь радиусы, толщину, число ступеней и оборотов')
        r=(outer_radius+inner_radius)/2
        boxes=[]
        for i in range(steps):
            a=math.tau*i*turns/steps
            boxes.append([x+r*math.cos(a),y+r*math.sin(a),z+(i+1)*rise/steps-thickness/2,outer_radius-inner_radius,tread,thickness,a])
        return await parts(ctx,boxes,apply,None,.01)

    def ids(values,minimum):
        if not minimum<=len(values)<=128:raise ToolError('Проверьте количество объектов, максимум 128')
        out=[handle(h) for h in values]
        if len(set(out))!=len(out):raise ToolError('Уберите повторные идентификаторы')
        return out

    @cad_tool(summary='Проверить пересечения 3D-тел',cost='read')
    @mcp.tool(tags={'solid'},annotations={'readOnlyHint':True})
    async def collision_check(handles:list[str],ctx:Context=None)->dict:
        """Передай от 2 до 128 handle тел, включая препятствия. pairs содержит пересекающиеся пары. Проверяются только перечисленные тела, без контроля минимального зазора."""
        return await run(ctx,'collision',profiles=ids(handles,2))

    @cad_tool(summary='Проверка габаритов по техническому заданию',cost='read')
    @mcp.tool(tags={'solid'},annotations={'readOnlyHint':True})
    async def model_validation(handles:list[str],expected:list[float],tolerance:float=.01,ctx:Context=None)->dict:
        """Проверь общие размеры XYZ по мировым осям для выбранных объектов. expected берётся из ТЗ. Сообщи расхождения и непроверенные требования. Это не полная экспертиза."""
        return await run(ctx,'verify',profiles=ids(handles,1),**requirements(expected,tolerance))

    @cad_tool(summary='Снимок текущего вида модели',cost='read')
    @mcp.tool(tags={'solid'},annotations={'readOnlyHint':True})
    async def model_screenshot(ctx:Context=None):
        """Сними текущий вид DWG для визуальной проверки. Не меняет масштаб. Перед вызовом получи разрешение на передачу изображения модели в чат."""
        from mcp.types import ImageContent
        result=await run(ctx,'screen')
        return ImageContent(type='image',data=result['png'],mimeType='image/png')

    @cad_tool(summary='Рамка СПДС, штамп и таблица на листе',cost='mutate')
    @mcp.tool(tags={'layout'})
    async def spds_sheet(layout:str,title:str,format:str='A3',cells:list[list[str]]|None=None,apply:bool=False,ctx:Context=None):
        """Укажи существующий пустой лист по имени, заголовок и строки таблицы cells. A4 вертикально, A0–A3 горизонтально. Сначала предпросмотр. После согласования apply=true. Проверь шрифт, поля печати и реквизиты вручную."""
        cells=cells or []
        if format not in ('A0','A1','A2','A3','A4') or not layout.strip() or not title.strip() or len(title)>32:raise ToolError('Уточни формат, лист и название до 32 знаков')
        if len(cells)>18 or any(not 1<=len(row)<= (4 if format=='A4' else 8) or len(row)!=len(cells[0]) for row in cells):raise ToolError('Нужна прямоугольная таблица до 18 строк и 4–8 столбцов')
        if any(len(s)>80 or '%<' in s or s.startswith('=') for s in [title]+[s for row in cells for s in row]):raise ToolError('Только короткий текст без полей и формул')
        return await run(ctx,'sheet',layout=layout,title=title,format=format,cells=cells,apply=apply)

    @cad_tool(summary='Настроить вид на листе',cost='mutate')
    @mcp.tool(tags={'layout'})
    async def viewport_3d(viewport:str,target:list[float],direction:list[float],height:float,style:str='',apply:bool=False,ctx:Context=None):
        """На активном листе задай handle экрана, центр XYZ, направление от центра к камере (ЮЗ [-1,-1,1]), высоту вида в единицах модели. Стиль по имени словаря. Изменит масштаб. Сначала apply=false."""
        if len(target)!=3 or len(direction)!=3 or not any(direction):raise ToolError('XYZ')
        return await run(ctx,'viewport',source=handle(viewport),expected=target+direction,a=distance(height),format=style,apply=apply)

    @cad_tool(summary='Разрез на копии тела',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def section_copy(solid:str,point:list[float],normal:list[float],offset:list[float],apply:bool=False,ctx:Context=None):
        """Рассечь копию тела плоскостью через XYZ, оставить положительную сторону нормали и сместить на вектор offset. Сначала apply=false."""
        if any(len(v)!=3 for v in (point,normal,offset)) or not any(normal) or not any(offset):raise ToolError('XYZ')
        return await run(ctx,'slice',source=handle(solid),expected=point+normal+offset,apply=apply)

    @cad_tool(summary='Отметка высоты и обозначение разреза',cost='mutate')
    @mcp.tool(tags={'layout'})
    async def drafting_mark(kind:str,xyz:list[float],label:str,height:float,span:float=100,apply:bool=False,ctx:Context=None):
        """Эскиз из линий и текста. level — отметка высоты, section — два знака разреза по X на расстоянии span. Укажи текст, XYZ и высоту текста. Сначала apply=false."""
        if kind not in ('level','section') or len(xyz)!=3 or not 0<len(label)<=24:raise ToolError('Параметры знака')
        return await run(ctx,kind,expected=xyz,title=label,a=distance(height),b=distance(span),apply=apply)

    operations=[viewport_3d,section_copy,drafting_mark,profile_3d,loft_from_profiles,collision_check,spiral_staircase_3d,window_3d,door_3d,model_validation,model_screenshot,spds_sheet]
    guide={f.__name__:f.__doc__ for f in operations}
    for name,words in zip(guide,['вид экран изометрия','срез разрез','отметка уровень знак','профиль круг высота сечение','лофт переход сечения','пересечения коллизии столкновения','лестница винтовая ступени','окно стекло рама','дверь коробка полотно','проверка размеры ТЗ','снимок скриншот вид','лист штамп рамка таблица ГОСТ СПДС']):
        TOOL_ALIASES[name]=ToolAliases(synonyms=tuple(words.split()))

    @cad_tool(summary='Инструкция инженера по работе с моделью',cost='read')
    @mcp.tool(tags={'solid'},annotations={'readOnlyHint':True})
    async def engineering_help()->dict:
        """Перед 3D-построением прочитай русские инструкции. Уточни единицы, размеры, ограничения и положение."""
        return dict(tools=guide,drafting=policy,workflow='Сначала apply=false. Покажи габариты и состав, уточни выбор. После согласования повтори те же параметры с apply=true. Проверь committed, handles, model_validation и collision_check. Не повторяй запрос при тайм-ауте. Не выдавай эскиз за рабочий проект.')

if config.settings.enable_3d and not config.settings.read_only and os.getenv('AUTOCAD_MCP_BACKEND')=='com':
    register()
import spds_bridge
