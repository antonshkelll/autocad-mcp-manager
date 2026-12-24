import sys,os,asyncio
from pathlib import Path
src=Path(__file__).parent.resolve()
sys.argv=['test','test','mock.json']
exec((src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
async def check(edit):
 e=entry(edit,'com')
 e['env']['MCP_CLIENT']='check'
 async with stdio_client(StdioServerParameters(**e)) as streams:
  async with ClientSession(*streams) as s:
   await s.initialize()
   import win32com.client as c,array,json,math
   d=c.GetActiveObject('AutoCAD.Application.24').ActiveDocument
   assert d.FullName==(src/'drawing.txt').read_text()
   m=d.ModelSpace
   def p(*x):return c.VARIANT(8197,x)
   assert not m.Count and d.Name=='native-check.dwg'
   if not m.Count:
    m.AddCircle(p(0,0,0),10)
    m.AddCircle(p(0,0,50),20)
    m.AddLine(p(0,0,0),p(0,0,50))
    for x in (300,600):m.AddBox(p(x,0,0),200,200,100)
   assert m.Count==5
   a,b,l,x,y=[i.Handle for i in m]
   async def call(n,**kw):
    assert d.Application.ActiveDocument.FullName==d.FullName
    r=await s.call_tool('solid_'+n,kw)
    print(n,r.isError,str(r.content)[:330],flush=True)
    assert not r.isError
    return r.structuredContent or json.loads(r.content[0].text)
   edges=await call('edges',source=x)
   for op,h in [('fillet',x),('chamfer',y)]:
    z=(await call('edges',source=h))['edges'][0]
    await call(op,source=h,edge=z['edge'],**({'radius':5} if h==x else dict(face=z['face'],distance1=5,distance2=5)))
   await call('loft',profiles=[a,b])
   await call('sweep',profile=a,path=l)
   v=[i.Volume for i in d.ModelSpace if i.ObjectName=='AcDb3dSolid']
   print(v)
   assert len(v)==4 and all(math.isclose(i,j,rel_tol=1e-6) for i,j in zip(v,[3998926.990817,3997500,36651.91429,15707.96327]))
   print('PASS')
asyncio.run(check(True))
