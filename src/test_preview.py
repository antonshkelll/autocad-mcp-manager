"""Run in isolated runtime only. Stub transport, no AutoCAD calls."""
import os,sys,asyncio,json,tempfile
from pathlib import Path
src=Path(__file__).parent.resolve()
sys.argv=['test','test','mock.json']
exec((src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
async def check():
 with tempfile.TemporaryDirectory(dir=src) as tmp:
  mock=Path(tmp)/'stub.py'
  code=(src/'native_bridge.py').read_text('utf8').replace('here=Path(__file__).resolve().parent','here=Path(__file__).resolve().parent.parent').replace('    result=await backend._run(lambda:exchange(_acad_doc(),op,params))',"""    assert not params['apply']
    shapes=[]
    for box in params.get('boxes',[[0,0,0,20,20,10,0]]):
        shapes.append({'min':[box[i]-box[3+i]/2 for i in range(3)],'max':[box[i]+box[3+i]/2 for i in range(3)]})
    result=dict(committed=False,geometry=shapes)""")
  mock.write_text(code,encoding='utf8')
  e=entry(True,'com')
  e['args'][-1]=str(mock)
  e['env']['MCP_CLIENT']='check'
  async with stdio_client(StdioServerParameters(**e)) as streams:
   async with ClientSession(*streams) as s:
    await s.initialize()
    for name,args in [('window_3d',dict(origin=[0,0,0],width=900,height=1200)),('door_3d',dict(origin=[0,0,0],width=900,height=2100)),('spiral_staircase_3d',dict(origin=[0,0,0],inner_radius=200,outer_radius=900,rise=3000,steps=16,tread=220,thickness=40)),('loft_from_profiles',dict(sections=[[0,0,0,10],[0,0,50,20]])),('spds_sheet',dict(layout='Лист1',title='План')),('profile_3d',dict(center=[0,0,0],radius=10))]:
     r=await s.call_tool(name,args)
     assert not r.isError and any(x.type=='image' for x in r.content),str(r.content)[:250]
     print(name,'OK')
asyncio.run(check())
