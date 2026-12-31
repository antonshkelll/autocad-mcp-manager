import os,sys,json,zipfile,re,tempfile,subprocess,uuid,hashlib,asyncio
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PACK=ROOT/'cad_skills.zip'
RULES={
'handoff':('', 'Работай только с указанными программами. Не синхронизируй файлы автоматически. Следуй маршруту cad_skill_route.','(?!)'),
'nano24':('', 'Работай только с nanoCAD 24. Прочитай nano_inspect. Для осей вызови nano_axes_check. Для построений сначала nano_preview, покажи параметры пользователю и только после согласия nano_draw для того же документа. Проверь результат повторно. Не перенаправляй операции в AutoCAD.','нанокад|нано[ -]?кад|nano[ -]?cad|накад'),
'roof':('', 'nano_document читает nanoCAD. Для ЛИРЫ проверь lira_status. lira_scheme создаёт новую геометрию в ЛИРА-САПР. lira_calculate только после подтверждения готовности инженером. lira_results читает перемещения и усилия из LiraResAPI после сверки протокола, lira_table читает экспорт. Не выдавай запуск за результат. roof_context ищет передачу, roof_prepare готовит DXF осей и паспорт для ЛИРЫ, roof_results возвращает отдельный DXF по шаблону CSV. Сопоставление и проверка инженером обязательны. Не вызывай команды AutoCAD для nanoCAD.', 'перенеси.*dwg|нанокад|нано кад|nanocad|прогиб'),
'plan':('planta-arquitectonica','План этажа по помещениям, проёмам и мебели. Уточни размеры, толщину стен и единицы.','план этажа|план дом|план квартир|планиров|помещен|комнат|поэтаж|архитектурн.*план'),
'parcel':('cuadro-de-construccion','Границы участка по упорядоченным вершинам и таблица координат. Уточни систему координат.','межев|границ.*участ|земельн|координат.*участ|кадастр|ведомост.*координат|участ.*координат'),
'terrain':('perfil-de-terreno','Продольный профиль, отметки рельефа и проектная линия. Нужны пикеты и высоты.','рельеф|пикет|продольн.*профил|профил.*(земл|дорог|трасс|местност|участ)'),
'flange':('brida-mecanica','Фланец по размерам, окружности расположения и числу отверстий. Уточни стандарт.','флан|болтов.*окружн'),
'electric':('diagrama-unifilar','Только иллюстрация схемы. Расчёт исходника для Мексики 220/127 В. Не применять для РФ, выбора защиты, кабелей или монтажа. Для рабочего проекта нужен инженер.','однолиней|электр|щиток|щитка|нагруз.*фаз|автомат.*кабел'),
'aca_block':('aca-mvblock','Многовидовые блоки AutoCAD Architecture. Для обычного AutoCAD предложи block_create_from_entities и block_insert с согласия пользователя.','многовид|мультивид|mvblock|разн.*вид.*блок'),
'aca':('aca-modeling','Моделирование в AutoCAD Architecture. Нативные ACA-команды требуют совместимого Nodal и Architecture. На обычном 2021 согласуй замену на тела.','autoс?cad architecture|\\baca\\b|витраж|мебел|шкаф|перил|фасад|разрез здания'),
'quality':('premium','Проверь единицы, размеры и версию DWG, перечитай геометрию, зафиксируй непроверенные требования перед выдачей.','проверк|проверь|аудит|сдач|выдач|контрол|провери|приемк|качест'),
'spds':('spds','Вызови spds_autocad. Для рамки используй spds_sheet. Уточни реквизиты.','гост|спдс|штамп|рамк|оформлен'),
'drafting':('drafting','Размеры создавай через dimension_linear или dimension_aligned, штриховку через entity_create_hatch. Проверь типы.','штрихов|заштрих|размерн|простав.*размер'),
'solid':('solid','Вызови engineering_help. Проверь габариты, пересечения и результат предпросмотра.','лофт|loft|sweep|лестниц|3d|3д|объемн|винтов|окно|дверь')}
RULES.update({
'budget':('', 'Сначала material_takeoff, затем estimate_excel. Уточни цены и дату, исходные объёмы через measure_objects. Не угадывай расценки.', 'смет|материал|цен[аыу]|стоимост|закуп|кирпич|блоков|бетон|утеплит|арматур|эксель|excel'),
'views':('', 'building_views создаёт отдельные контуры фасадов, плана и разреза из IFC, STL или тел DWG. Нужна координата Y в метрах.', 'фасад|разрез|проекци|вид[аы]? (?:спереди|сбоку|сверху|слева|справа)|\\.stl'),
'review':('', 'Вызови drawing_audit и standards_ru, для требований бюро office_profile. Отделяй найденные отклонения от непроверенных требований.', 'гост|спдс|ескд|проверь|проверка|дубли|аудит|толщин.*лини'),
'library':('', 'library_dxf создаёт набор блоков в отдельном файле. Для настроек организации save_profile, office_profile.', 'библиотек|блоки|комплект блоков|организац|шаблон|бюро'),
'history':('', 'project_snapshot перед изменениями, project_history для журнала, restore_copy для восстановления в новый файл. Для отката группы уточни активность транзакции.', 'истори|откат|снимок|восстанов|резервн|копи[юяи] (?:чертеж|модел|файл|dwg)|контрольн.*точк'),
'blender':('', 'blender_scene создаёт сцену из параллелепипедов в метрах. Уточни материал, свет, положение камеры.','рендер|визуализац|текстур|освещен|камер|blender|блендер|материал.*(?:сцен|поверхност)'),
'ifc':('', 'ifc_read читает свойства и объёмы из файла, ifc_create создаёт отдельную модель IFC4.','ifc|ифс|объем|open bim'),
'revit':('', 'revit_read читает семейства, элементы и ведомости открытого проекта.','revit|ревит|семейств|ведомост'),
'sheet':('', 'spds_autocad, spds_sheet и viewport_3d. Сверь шаблон и реквизиты. Снимок через model_screenshot.','штамп|лист|рамк|гост|спдс|видов.*экран|изометри'),
'cad3d':('', 'engineering_help, loft_from_profiles, solid_sweep, solid_fillet, solid_chamfer, collision_check. Для разреза section_copy, для отметок drafting_mark. Уточни сечения и траекторию.','лофт|сечени|разрез|траектори|вдоль крив|скругл|фаск|3d|3д')})
GEN={'plan','parcel','flange','terrain','electric'}
def prefix(skill):
    folder=RULES[skill][0]
    if skill in GEN:return 'santmun/skills/'+folder+'/'
    if skill in ('aca','aca_block'):return 'ed-fos/skills/'+folder+'/'
    if skill=='quality':return 'U-C4N/plugin/skills/premium/'
    return None

def route(request):
    q=request[:2000].lower().replace('ё','е')
    ids=[k for k,(_,_,pat) in RULES.items() if re.search(pat,q)]
    nano='nano24' in ids
    lira=bool(re.search(r'\b(?:лир(?:а|у|ы|е|ой|ою)|lira)\b',q))
    acad=bool(re.search(r'авто[ -]?кад|auto[ -]?cad',q))
    transfer=bool(re.search('перен|перекин|переда|переброс|перетащ|откро|перевед|скопир|из .* в ',q))
    steps=[]
    if nano and not lira and 'roof' in ids:ids.remove('roof')
    if nano and acad and transfer:
        steps.append('Уточни направление и точное имя сохранённого DWG. Используй cad_transfer только по запросу, затем cad_context с полученным id. Для копии в nanoCAD вызови nano_inspect, для AutoCAD drawing_info. Сверь имя и сохрани исходную задачу. При расхождении остановись.')
    if nano and lira:
        if 'roof' not in ids:ids.append('roof')
        steps.append('Прочитай nano_inspect, уточни слой LINE, единицы, допуск и сечения. Проверь nano_axes_check, сообщи о разрывах и дублях. По запросу передачи используй roof_prepare с expected, target=sapr. Для продолжения сохрани id, затем roof_context. После согласования создай черновик lira_scheme. Не считай его готовой моделью.')
    if lira:
        if 'roof' not in ids:ids.append('roof')
        steps.append('Проверь lira_status. Для расчёта нужна подготовленная инженером модель LIR. После согласования lira_calculate один раз. После сверки протокола запроси lira_results по имени полученной копии, номерам узлов или элементов и загружению.')
    if steps:
        ids.insert(0,'handoff')
    if 'budget' in ids and 'блоков' in q and 'library' in ids and not re.search('материал|кирпич|цен|стоим|бетон|смет|закуп',q):ids.remove('budget')
    if 'revit' in ids and 'ведомост' in q and not re.search('revit|ревит|семейств',q):ids.remove('revit')
    if re.search(r'\b(?:не\s+(?:меняй(?:те)?|изменяй(?:те)?|трогай(?:те)?|сохраняй(?:те)?|записывай(?:те)?|менять|изменять|трогать|сохранять|записывать|редактировать|вносить\s+(?:изменения|правки))|без\s+(?:записи|(?:внесения\s+)?(?:изменений|правок))|только\s+(?:проверь|покажи|прочитай|чтение|для\s+чтения))\b',q):
        guides={'nano24':'Только nano_inspect и nano_axes_check, без записи.','roof':'Только lira_status и чтение существующих результатов.','ifc':'Только ifc_read.'}
        return dict(matches=[dict(id=k,guide=guides.get(k,'Только просмотр существующих данных, без создания файлов и правок.')) for k in ids if k!='handoff'],next='Режим без записи. Только чтение, без сохранения и изменения модели. Уточни задачу, если нужны правки.')
    return dict(matches=[dict(id=k,guide=' '.join(steps) if k=='handoff' else RULES[k][1]) for k in ids],next='Уточни задачу, не угадывай' if not ids else 'Прочитай cad_skill_read по нужным id. Уточни недостающие данные и формат DWG или DXF.')

def read(skill,file='SKILL.md'):
    if skill not in RULES:raise ValueError('Неизвестный навык')
    result=dict(id=skill,guide=RULES[skill][1],dxf=skill in GEN)
    p=prefix(skill)
    if not p:return result
    with zipfile.ZipFile(PACK) as z:
        files=[n[len(p):] for n in z.namelist() if n.startswith(p) and n.endswith(('.md','.json','.cs','.ps1','.py'))]
        if file not in files:raise ValueError('Нет такого файла навыка')
        result.update(files=files,source=z.read(p+file).decode('utf-8-sig'))
        if skill in GEN:result['example']=json.loads(z.read(p+next(n for n in files if n.endswith('.json'))))
    return result

def render(skill,data,folder):
    import ezdxf
    if skill not in GEN:raise ValueError('Нет генератора DXF')
    raw=json.dumps(data,ensure_ascii=False,allow_nan=False)
    if not data or len(raw)>50000 or '%<' in raw or '://' in raw:raise ValueError('Проверь данные')
    if skill=='electric' and len(data.get('circuitos',[]))>12:raise ValueError('До 12 цепей')
    if skill=='flange' and not 1<=int(data['n_barrenos'])<=256:raise ValueError('Проверь число отверстий')
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        with zipfile.ZipFile(PACK) as z:
            code=z.read(prefix(skill)+'scripts/generar.py')
        (base/'job.py').write_bytes(b'import sys,os\nsys.path.insert(0,os.path.join(os.path.dirname(sys.executable),\'ifc\'))\n'+code)
        (base/'data.json').write_text(raw,'utf8')
        proc=subprocess.run([sys.executable,'-X','utf8','job.py','data.json','drawing.dxf'],cwd=tmp,capture_output=True,timeout=90,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        if proc.returncode:raise ValueError('Проверь поля по примеру. '+proc.stderr.decode('utf8','replace').splitlines()[-1][:160])
        f=base/'drawing.dxf'
        doc=ezdxf.readfile(f)
        count=len(doc.modelspace())
        if not count or doc.audit().has_errors:raise ValueError('Ошибка проверки DXF')
        folder.mkdir(exist_ok=True,parents=True)
        dst=folder/(skill+'-'+uuid.uuid4().hex[:12]+'.dxf')
        with dst.open('xb') as out:out.write(f.read_bytes())
        return dict(path=str(dst),entities=count,status='Отдельный DXF. Проверь подписи, исходные единицы и местные нормы.',warning=RULES[skill][1])

def start():
    sys.path.insert(0,str(ROOT/'pro'))
    import server
    from discovery.aliases import TOOL_ALIASES,ToolAliases
    msg='Отвечай по-русски. Перед изменениями покажи план и эскиз, запроси явное согласие, после сверь результат. В AutoCAD используй project_snapshot, доступный предпросмотр apply=false и для групп transaction_begin с проверкой drawing_diff перед commit или rollback. Если нет предпросмотра, предупреди. В nanoCAD передавай в nano_preview document_id и layer. Для ЛИРА-САПР перед созданием или расчётом вызывай lira_preview. Передавай одноразовый review_id только после согласия, не повторяй операции автоматически. Перед профильным заданием вызови cad_skill_route с фразой пользователя, затем cad_skill_read только для подходящих навыков. Оригиналы на английском и испанском трактуй по-русски. Сверяй доступность инструментов, не выполняй сторонние скрипты. DXF создавай только по запросу, отдельно от DWG. Не выдумывай размеры и реквизиты. Для СПДС и ГОСТ вызови standards_ru. Перед массовой правкой предложи project_snapshot и уточни профиль организации. Для расценок нужен источник.'
    if os.getenv('MCP_CLIENT')=='desktop':
        try:
            tmp=ROOT/('access-'+str(os.getpid())+'.tmp')
            tmp.write_text(json.dumps([os.getpid(),not server.config.settings.read_only,os.getenv('AUTOCAD_MCP_BACKEND')]))
            tmp.replace(ROOT/'access.json')
        except OSError:pass
    if server.config.settings.read_only:
        msg+=' Сейчас только чтение. Для изменений предложи нажать «Разрешить редактирование» в AutoCAD MCP Manager и полностью перезапустить Claude через трей. Не предлагай править JSON.'
    orig=server._server_instructions
    server._server_instructions=lambda *a,**kw:msg+'\n'+orig(*a,**kw)
    server.mcp.instructions=msg+'\n'+(server.mcp.instructions or '')
    for name in ('cad_skill_route','cad_skill_read','cad_skill_dxf'):
        TOOL_ALIASES[name]=ToolAliases(synonyms=tuple('навыки план фланец участок рельеф электрика схема профиль'.split()))
    @server.cad_tool(summary='Подбор навыка по русскому запросу',cost='read')
    @server.mcp.tool(tags={'query'},annotations={'readOnlyHint':True})
    async def cad_skill_route(request:str)->dict:
        """Подбери навыки по запросу на русском. Передай текст пользователя. При нескольких совпадениях выбери подходящие этапы."""
        return route(request)
    @server.cad_tool(summary='Инструкция и пример данных',cost='read')
    @server.mcp.tool(tags={'query'},annotations={'readOnlyHint':True})
    async def cad_skill_read(skill:str,file:str='SKILL.md')->dict:
        """Получить один навык по id из cad_skill_route. Переведи пояснения клиенту. Не подставляй демонстрационные значения без согласия."""
        return read(skill,file)
    if not server.config.settings.read_only:
        @server.cad_tool(summary='Создать отдельный DXF по заданным параметрам',cost='mutate')
        @server.mcp.tool(tags={'create'})
        async def cad_skill_dxf(skill:str,data:dict)->dict:
            """План plan, участок parcel, профиль terrain, фланец flange, демонстрация electric. Взять ключи из example. Создаёт отдельный файл вне DWG. Электрика только для учебного примера Мексики."""
            return await asyncio.to_thread(render,skill,data,Path(os.environ['ALLOWED_PATHS']))
    import integrations
    integrations.register(server)
    import engineering_ru
    engineering_ru.register(server)
    import native_bridge
def launch():
    if os.getenv('MCP_CLIENT')=='desktop' and ROOT.parent.name=='AutoCAD MCP Manager 6':
        import re
        store=ROOT.parent/'versions'
        try:
            active,previous,base,highest,auto=(store/'active.txt').read_text('utf8').split('|')
            if not all(re.fullmatch(r'6\.0\.[1-9][0-9]{0,3}',v) for v in (active,previous,base,highest)):raise ValueError()
            slot=store/active
            exe=store/base/'AutoCAD-MCP-Manager-V6.exe'
            if auto=='on' and exe.is_file():
                subprocess.Popen([str(exe),'--refresh'],creationflags=subprocess.CREATE_NO_WINDOW,
                    stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if active!=base:
                rt=slot/'runtime'
                try:result=subprocess.call([str(rt/'python.exe'),'-X','utf8',str(rt/'skills_host.py')],cwd=rt)
                except OSError:result=-1
                if result and exe.is_file():
                    subprocess.run([str(exe),'--fallback',active],timeout=8,check=False,creationflags=subprocess.CREATE_NO_WINDOW,
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                if result!=-1:return result
        except (ValueError,OSError,subprocess.TimeoutExpired):pass
    start()

if __name__=='__main__':sys.exit(launch())
