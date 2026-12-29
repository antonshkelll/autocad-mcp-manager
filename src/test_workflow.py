"""Disposable MCP workflows, no installed CAD or model account required."""
import tempfile,sys,asyncio,os,json
from pathlib import Path
from openpyxl import load_workbook
import ezdxf
from test_upgrade import cases
root=Path(__file__).parent.resolve()
sys.argv=['test','test','mock.json']
exec((root/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
async def workflow():
 with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    async with connect(tmp) as s:
        async def call_one(tool,**params):
            r=await s.call_tool(tool,params)
            assert not r.isError,(tool,str(r.content)[:400])
            return r.structuredContent or json.loads(r.content[0].text)
        for phrase,want,skip in [('Перекинь из Автокада в Нанокад','cad_transfer','lira_calculate'),('Из нанокада в лиру проверь кровлю','nano_axes_check','cad_transfer'),('В нанокаде начерти окружность','nano_draw','lira_calculate'),('Только проверь в нанокаде без изменений','nano_inspect','cad_transfer')]:
            route=await call_one('cad_skill_route',request=phrase)
            assert want in str(route) and skip not in str(route),route
        preview=await call_one('nano_preview',items=[dict(kind='line',start=[0,0,0],end=[50,0,0])])
        assert preview
        print('ROUTES AND PREVIEW PASS',flush=True)
        for text,expected in cases:
            result=await call_one('cad_skill_route',request=text)
            assert expected<={v['id'] for v in result['matches']}
        print('ROUTE PASS',len(cases),flush=True)
        data=[dict(kind='block',name='Газоблок',length_m=10,height_m=3,thickness_m=.3,openings=[dict(width_m=2,height_m=2)],block_m3=.036,waste_pct=5,price=100)]
        amounts=await call_one('material_takeoff',items=data)
        result=await call_one('estimate_excel',items=data,project='Контроль',region='Пример',as_of='2026-12-28')
        assert amounts['total_rub']==result['total_rub']==load_workbook(result['file'],data_only=True).active['H6'].value==22800
        assert load_workbook(result['file']).active['H6'].data_type=='f'
        print('TAKEOFF XLSX PASS',flush=True)
        part=await call_one('ifc_create',boxes=[[-2,-3,0,4,6,3]])
        plan=await call_one('building_views',filename=part['file'],cut_y_m=0)
        audit=await call_one('drawing_audit',filename=plan['file'])
        assert audit['read_errors']==0 and audit['dimensions']==0
        snap=await call_one('project_snapshot',filename=plan['file'],note='Виды до выдачи')
        copy=await call_one('restore_copy',snapshot_id=snap['id'])
        assert (folder/plan['file']).read_bytes()==(folder/copy['file']).read_bytes()
        print('IFC DXF AUDIT RESTORE PASS',flush=True)
        status=await call_one('lira_status')
        assert 'sapr' in status
        (folder/'solver.csv').write_bytes('Узел;Z\n1;0,2\n'.encode('cp1251'))
        table=await call_one('lira_table',filename='solver.csv')
        assert table['rows']==[['1','0,2']]
        for cmd,args in [('lira_scheme',dict(transfer='bad')),('lira_calculate',dict(filename='file.lir')),('lira_results',dict(filename='invalid.lir',kind='nodes',ids=[1],case=1))]:
            assert (await s.call_tool(cmd,args)).isError
        print('LIRA STATUS CSV GUARDS PASS',flush=True)
        import csv
        result=await call_one('cad_skill_route',request='Из нанокада в ЛИРУ передай кровлю и верни прогиб')
        assert 'roof' in [item['id'] for item in result['matches']]
        doc=ezdxf.new('R2010',units=6)
        doc.layers.add('Оси')
        for x in (0,4):doc.modelspace().add_line((x,0,0),(2,0,1),dxfattribs={'layer':'Оси'})
        path=folder/'Кровля.dxf'
        doc.saveas(path)
        for target in ('lira10','sapfir'):
            assert (await s.call_tool('roof_prepare',dict(filename=path.name,sections={'Оси':'S1'},unit='m',target=target))).isError
        for target in ('auto','sapr'):
            data=await call_one('roof_prepare',filename=path.name,sections={'Оси':'S1'},unit='m',target=target)
            assert data['count']==2 and data['members'][0]['xyz_mm'][1]==[2000,0,1000]
            key=data['id']
            review=await call_one('lira_preview',transfer=key,previous=key)
            assert review['axes']==2 and review['review_id'] and not review['changes']['added']['count']
            assert (await s.call_tool('lira_scheme',dict(transfer=key,approved=True))).isError
            assert (await call_one('roof_context',transfer=key))['target']=='sapr'
            assert key in (await call_one('roof_context'))['recent']
            table=folder/data['template']
            assert (await s.call_tool('roof_results',dict(transfer=key,filename=table.name))).isError
            lines=table.read_text('utf-8-sig').splitlines()
            table.write_text(lines[0]+'\n'+''.join(f'{key};M{i};{i};Тест;2,1;0,2\n' for i in [2,1]),encoding='utf8')
            result=await call_one('roof_results',transfer=key,filename=table.name)
            out=ezdxf.readfile(folder/result['file'])
            assert not out.audit().has_errors and len(out.modelspace().query('TEXT'))==2
            assert len(ezdxf.readfile(folder/data['axes']).modelspace())==2
            print('FILE ROUNDTRIP PASS',target,flush=True)
        path.write_bytes(path.read_bytes()+b' ')
        assert (await s.call_tool('roof_results',dict(transfer=key,filename=table.name))).isError
        print('STALE REJECT PASS')
        from drawing_ru import triangles
        stl=['solid fixture']
        for face in triangles([[0,0,0,1000,2000,3000]]):
            stl+=['facet normal 0 0 0','outer loop',*['vertex %s %s %s'%p for p in face],'endloop','endfacet']
        (folder/'part.stl').write_text('\n'.join(stl+['endsolid fixture']))
        before=set(folder.glob('*.dxf'))
        assert (await s.call_tool('building_views',dict(filename='part.stl',cut_y_m=1))).isError
        assert before==set(folder.glob('*.dxf'))
        part=await call_one('building_views',filename='part.stl',stl_unit='mm',cut_y_m=1)
        assert not ezdxf.readfile(folder/part['file']).audit().has_errors
        print('STL REJECT AND RETRY PASS')
asyncio.run(workflow())
