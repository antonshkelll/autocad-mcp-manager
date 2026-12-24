"""Run only with an expendable DWG copy named native-annotations.dwg."""
from pathlib import Path
import sys,os,asyncio
src=Path(__file__).parent.resolve()
sys.argv=['test','test','mock.json']
exec((src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
import win32com.client as com
async def check():
 a=com.GetActiveObject('AutoCAD.Application.24')
 d=a.ActiveDocument
 assert d.Name=='native-annotations.dwg'
 e=entry(True,'com')
 e['env'].update(MCP_CLIENT='check',ALLOWED_PATHS=d.Path)
 async with stdio_client(StdioServerParameters(**e)) as streams:
  async with ClientSession(*streams) as s:
   await s.initialize()
   async def create(name,**kw):
    assert a.ActiveDocument.FullName==d.FullName
    before={o.Handle for o in d.ModelSpace}
    r=await s.call_tool(name,kw)
    print(name,r.isError,str(r.content)[:180],flush=True)
    objs=[o for o in d.ModelSpace if o.Handle not in before]
    print([(o.ObjectName,o.Handle) for o in objs],flush=True)
    return objs
   info=await s.call_tool('drawing_info',{})
   print(str(info.content)[:300],flush=True)
   assert d.Name in str(info.content)
   dims=await create('dimension_aligned',x1=0,y1=0,x2=120,y2=0,dim_x=60,dim_y=-15)
   hatch=await create('entity_create_hatch',pattern='ANSI31',boundary_points=[[0,0],[120,0],[120,60],[0,60]],scale=2)
   await create('dimension_linear',x1=0,y1=0,x2=0,y2=60,dim_x=-15,dim_y=30,rotation=90)
   await create('entity_create_table',x=0,y=-50,rows=[['A','B'],['1','2']])
   await create('leader_create_mleader',points=[[120,60],[150,80],[190,80]],text='Позиция 1',layer='0')
   txt=await create('entity_create_mtext',text='Образец',x=150,y=0)
   if txt:
    await create('block_create_from_entities',name='MCP_SAMPLE',handles=[txt[0].Handle])
    await create('block_insert',name='MCP_SAMPLE',x=200,y=100)
   assert len(dims)==len(hatch)==1 and dims[0].ObjectName=='AcDbAlignedDimension' and hatch[0].ObjectName=='AcDbHatch'
   assert abs(dims[0].Measurement-120)<.01 and abs(hatch[0].Area-7200)<.01
   d.Save()
   print('PASS')
asyncio.run(check())
