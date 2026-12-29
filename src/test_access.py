"""Run in isolated test runtime only. --live reads the open AutoCAD drawing."""
import sys, os, asyncio, tempfile
from pathlib import Path
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
src=Path(__file__).parent.resolve()
assert 'AutoCAD MCP Manager 6' not in src.parts
check_live='--live' in sys.argv
sys.argv=['test','test','mock.json']
exec((src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
async def check(write,engine):
 global backend,edit
 backend,edit=engine,write
 with tempfile.TemporaryDirectory() as folder:
  e=entry(write,engine)
  e['env']=env_for(folder,engine,write)
  with open(os.devnull,'w') as err:
   async with stdio_client(StdioServerParameters(**e),errlog=err) as streams:
    async with ClientSession(*streams,client_info=types.Implementation(name="Claude-test-client",version="1")) as s:
     init=await s.initialize()
     tools={t.name for t in (await s.list_tools()).tools}
     assert ('nano_draw' in tools)==write
     assert ('lira_calculate' in tools)==write
     if not write:assert 'Разрешить редактирование' in init.instructions
     assert attached(), (engine,write,'handshake')
     edit=not write
     assert not attached(), 'wrong permissions accepted'
     edit=write
     if engine=='ezdxf':
      if write:
       await call(s,'drawing_new')
       await call(s,'entity_create_line',x1=0,y1=0,x2=5,y2=10,layer='TEST')
       await call(s,'drawing_save_as',path=str(Path(folder)/'test.dxf'))
       import ezdxf
       assert len(ezdxf.readfile(Path(folder)/'test.dxf').modelspace().query('LINE'))==1
      else:
       result=await s.call_tool('call_tool',{'name':'drawing_new','arguments':{}})
       assert result.isError or 'READ_ONLY' in str(result.content)
     elif check_live:
      data=await call(s,'drawing_info')
      assert data['backend']=='com' and data['name'].lower().endswith('.dwg')
      print('DWG layers',data['layer_count'])
     print('PASS',engine,write,flush=True)
for engine in ('ezdxf','com'):
 for write in (False,True):asyncio.run(check(write,engine))
