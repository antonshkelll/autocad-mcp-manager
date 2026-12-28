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
