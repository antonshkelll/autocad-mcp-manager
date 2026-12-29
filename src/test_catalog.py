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
   init=await s.initialize()
   if edit:assert "entity_create_hatch" in init.instructions
   names={t.name for t in (await s.list_tools()).tools}
   print('CATALOG',edit,sorted(names),flush=True)
   assert {'spds_autocad','lira_status','lira_table','nano_inspect','nano_axes_check','nano_preview','nano_document','roof_context','cad_context'}<=names
   assert ({'nano_draw','lira_scheme','lira_calculate','roof_prepare','roof_results','cad_transfer'} & names)==({'nano_draw','lira_scheme','lira_calculate','roof_prepare','roof_results','cad_transfer'} if edit else set())
   guide=await s.call_tool('spds_autocad',{})
   assert not guide.isError and '21.501-2018' in guide.content[0].text
   print('SPDS PASS',edit,flush=True)
   if edit:
    help_result=await s.call_tool('engineering_help',{})
    assert not help_result.isError and 'loft_from_profiles' in str(help_result.content),str(help_result.content)[:200]
    for word,tool in [('параллелепипед','solid_box'),('спираль','helix_3d'),('лестница','arch_stair'),('выдавить','solid_extrude'),('LOFT','solid_loft'),('SWEEP','solid_sweep'),('фаска','solid_chamfer'),('коллизии','collision_check'),('стекло','window_3d'),('штриховка','entity_create_hatch'),('размеры','dimension_linear')]:
     r=await s.call_tool('search_tools',{'query':word})
     print('SEARCH',word,tool in str(r.content),flush=True)
     assert tool in str(r.content),str(r.content)[:180]
    assert not (set(SOLIDS+ARCH+NATIVE+DRAFT)-names),set(SOLIDS+ARCH+NATIVE+DRAFT)-names
   else:
    assert not (set(SOLIDS+NATIVE)&names)
    r=await s.call_tool('call_tool',{'name':'solid_box','arguments':{}})
    assert r.isError
asyncio.run(check(True))
asyncio.run(check(False))
