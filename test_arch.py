import sys,os,asyncio
from pathlib import Path
src=Path(__file__).parent.resolve()
sys.argv=['test','test','mock.json']
exec((src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
async def run(folder):
 import jsonschema,ezdxf
 from mcp import ClientSession,StdioServerParameters
 from mcp.client.stdio import stdio_client
 e=entry(True,'ezdxf')
 e['env'].update(MCP_CLIENT='check',DISCOVERY_MODE='off',ALLOWED_PATHS=folder)
 async with stdio_client(StdioServerParameters(**e)) as streams:
  async with ClientSession(*streams) as s:
   await s.initialize()
   tools=(await s.list_tools()).tools
   for tool in tools:jsonschema.Draft202012Validator.check_schema(tool.inputSchema)
   print('Schemas',len(tools),flush=True)
   async def do(n,**a):
    r=await s.call_tool(n,a)
    print(n,r.isError,r.content[0].text[:180],flush=True)
    assert not r.isError and json.loads(r.content[0].text).get('ok')!=False
   await do('drawing_new')
   pts=[[0,0],[6000,0],[6000,4000],[0,4000],[0,0]]
   await do('arch_wall',walls=[dict(id=f'W{i}',axis=[p,q],thickness=200) for i,(p,q) in enumerate(zip(pts,pts[1:]))])
   await do('arch_room',x=3000,y=2000,name='Hall')
   await do('arch_opening',wall='W0',offset=500,width=900,kind='door')
   await do('arch_opening',wall='W2',offset=900,width=1500,kind='window')
   await do('arch_stair',stair_id='S1',start_x=7500,start_y=0,width=1100,risers=16,riser_height=175,going=280)
   path=Path(folder)/'plan.dxf'
   await do('drawing_save_as',path=str(path))
   doc=ezdxf.readfile(path)
   assert len(doc.modelspace())>10 and not doc.audit().has_errors
   print('PASS',len(doc.modelspace()))
with tempfile.TemporaryDirectory() as folder:asyncio.run(run(folder))
