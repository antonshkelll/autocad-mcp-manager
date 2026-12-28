"""Copy to isolated v6 runtime and run with its python.exe."""
import tempfile,sys,asyncio
from pathlib import Path
src=Path(__file__).parent.resolve()
sys.argv=['test','test','mock.json']
exec((src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
async def test():
 with tempfile.TemporaryDirectory() as tmp:
  async with connect(tmp) as s:
   async def tool(name,**args):
    r=await s.call_tool(name,args)
    assert not r.isError,(name,str(r.content)[:350])
    return r.structuredContent or json.loads(r.content[0].text)
   assert 'blender' in str(await tool('cad_skill_route',request='Сделай рендер и ведомость в Ревите'))
   print(await tool('app_status'),flush=True)
   model=await tool('ifc_create',boxes=[[0,0,0,3,4,5]])
   data=await tool('ifc_read',filename=model['file'])
   assert data['elements'][0]['quantities']['Qto_BuildingElementProxyBaseQuantities']['NetVolume']==60
   assert (await s.call_tool('ifc_read',{'filename':'../denied.ifc'})).isError
   print('IFC OK',flush=True)
   for k in ('plan','parcel','flange','terrain','electric'):
    guide=await tool('cad_skill_read',skill=k)
    result=await tool('cad_skill_dxf',skill=k,data=guide['example'])
    print(k,result['entities'],flush=True)
   print('V6 OK',flush=True)
asyncio.run(test())
