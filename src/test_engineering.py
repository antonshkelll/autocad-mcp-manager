"""Integration and failure cases in a disposable runtime. No changes to the active DWG."""
from pathlib import Path
import tempfile,sys,asyncio,os,json
from openpyxl import load_workbook
import ezdxf
import quantities as q,drawing_ru as cad,office_ru as office,engineering_ru as ru
from skills_host import route
src=Path(__file__).parent.resolve()
read_live='--live' in sys.argv
sys.argv=['test','test','mock.json']
exec((src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
items=[
 dict(kind='block',name='Газоблок',length_m=10,height_m=3,thickness_m=.3,openings=[dict(width_m=2,height_m=2)],block_m3=.036,waste_pct=5,price=100),
 dict(kind='brick',name='Кирпич',net_m3=2,pieces_per_m3=400,price=10),
 dict(kind='rebar',name='Арматура',count=10,length_m=6,kg_per_m=.888,price=50),
 dict(kind='insulation',name='Утеплитель',length_m=5,height_m=3,layers=2,pack_m2=4,price=10),
 dict(kind='concrete',name='Бетон',net_m3=2.1,price=1000),
 dict(kind='resource',name='=1+1',unit='ч',qty=3,source='=2+2')]
def reject(fn,*args):
 try:fn(*args)
 except (ValueError,FileExistsError):return
 raise AssertionError(fn)
def offline(tmp):
 assert len(ru.standards('')['items'])==20
 assert ru.standards('бетонная смесь')['items'][0]['id']=='ГОСТ 7473-2026'
 for word,id in [('посчитай смету','budget'),('фасады','views'),('проверь ГОСТ','review'),('библиотека','library'),('откат','history')]:
    assert id in [r['id'] for r in route(word)['matches']]
 result=q.budget(items)
 assert [r['order'] for r in result['rows']]==[228,800,53.28,8,2.1,3]
 assert result['total_rub'] is None and result['missing_prices']==[6]
 assert result['priced_rub']==35644
 assert q.budget(items[:-1])['total_rub']==35644
 for update in [dict(price=-1),dict(height_m=0),dict(count=1.5),dict(length_m=1),dict(waste_pct=101),dict(block_m3=0),dict(extra=1),dict(price=float('nan'))]:
    reject(q.budget,[dict(items[0],**update)])
 reject(cad.path_for,'../test.dxf','.dxf')
 reject(office.profile,'../oops',{})
 reject(office.restore,'../../old')
 sample=ezdxf.new('R2010');sample.units=4;m=sample.modelspace()
 for _ in range(2):m.add_line((0,0),(10,0))
 m.add_lwpolyline([(0,0),(3000,0),(3000,2000),(0,2000)],close=True)
 sample.saveas(Path(tmp)/'demo.dxf')
 data=cad.dxf_data('demo.dxf')
 assert cad.measure(data,'0',[],'area','auto')['total']==6
 assert 'Совпадающие' in str(cad.audit(data,{}))
 assert abs(cad.measure(dict(entities=[dict(id='FF',layer='A',space='Model',volume=2e9)],name='box',units=4,errors=[]),'A',[],'volume','auto')['total']-2)<1e-8
 reject(cad.box_from_solid,dict(bounds=[[0,0,0],[1,1,1]],volume=.2,id='A'),1)
 reject(cad.views,[[0,0,0,1,1,1]],'',[],5,{})
 snap=office.snap('demo.dxf','Проверка хеша')
 (office.base()/('snap-'+snap['id']+'.dxf')).write_bytes(b'changed')
 reject(office.restore,snap['id'])
 print('OFFLINE PASS',flush=True)
async def run(tmp):
 async with connect(tmp) as s:
    async def tool(tool_id,**args):
        r=await s.call_tool(tool_id,args)
        assert not r.isError,(tool_id,str(r.content)[:400])
        return r.structuredContent or json.loads(r.content[0].text)
    names={t.name for t in (await s.list_tools()).tools}
    assert set(ru.READ+ru.WRITE)<=names,names
    assert len((await tool('standards_ru'))['items'])==20
    assert (await tool('material_takeoff',items=items))['missing_prices']==[6]
    p=await tool('estimate_excel',items=items,project='Дом',region='Пример',as_of='2026-12-28')
    book=load_workbook(p['file'])
    assert book['Закупка']['B10'].data_type=='s' and book.active['I10'].data_type=='s'
    assert 'COUNT' in book.active['H11'].value and 'ROUND' in book.active['H5'].value
    book.close()
    await tool('save_profile',name='АР',data=dict(layers=['Оси','Фасады'],units='mm',stamp_block='Штамп',sheet='A3',scale=100,font='arial.ttf',organization='Бюро'))
    assert (await tool('office_profile',name='АР'))['layers']==['Оси','Фасады']
    assert (await s.call_tool('save_profile',dict(name='АР',data={}))).isError
    lib=await tool('library_dxf',profile='АР',items=[dict(kind=k,x=i*3000,y=0,width=900,depth=2000,steps=12,text='А') for i,k in enumerate('axis door window stair wall column opening level north'.split())])
    doc=ezdxf.readfile(Path(tmp)/lib['file'])
    assert len(doc.modelspace().query('INSERT'))==9 and 'Фасады' in doc.layers
    assert doc.layouts.get('Layout1').query('INSERT')[0].get_attrib_text('ORG')=='Бюро'
    result=await tool('drawing_audit',filename='demo.dxf',profile='АР')
    assert result['issue_count']>=4
    assert (await tool('measure_objects',filename='demo.dxf',mode='area',layer='0'))['total']==6
    snap=await tool('project_snapshot',filename='demo.dxf',note='До правок')
    restored=await tool('restore_copy',snapshot_id=snap['id'])
    assert (Path(tmp)/restored['file']).read_bytes()==(Path(tmp)/'demo.dxf').read_bytes()
    history=await tool('project_history')
    assert history['calls'] and len(history['snapshots'])>=2
    boxes=[[0,0,0,3,4,5]]
    model=await tool('ifc_create',boxes=boxes)
    for args in [dict(boxes=boxes),dict(filename=model['file'])]:
        result=await tool('building_views',cut_y_m=2,**args)
        assert result['contours']==[1,1,1,1],result
        doc=ezdxf.readfile(Path(tmp)/result['file'])
        from ezdxf import bbox
        assert list(bbox.extents(doc.modelspace().query('LWPOLYLINE[layer=="АР-Сечение"]')).size)[:2]==[3000,5000]
    print('MCP WRITE PASS',flush=True)
 async with connect(tmp,'com',readonly=True) as s:
    names={t.name for t in (await s.list_tools()).tools}
    assert not set(ru.WRITE)&names and set(ru.READ)<=names
    assert (await s.call_tool('call_tool',{'name':'restore_copy','arguments':{'snapshot_id':'invalid'}})).isError
    if read_live:
        r=await s.call_tool('drawing_audit',{})
        assert not r.isError,str(r.content)[:300]
        result=r.structuredContent or json.loads(r.content[0].text)
        print('LIVE READ',result['objects'],result['dimensions'],result['read_errors'])
    print('MCP READ PASS',flush=True)
with tempfile.TemporaryDirectory() as tmp:
 os.environ['ALLOWED_PATHS']=tmp
 offline(tmp)
 asyncio.run(run(tmp))
