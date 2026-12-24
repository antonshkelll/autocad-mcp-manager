import sys,os,asyncio
from pathlib import Path
src=Path(__file__).parent.resolve()
sys.argv=['test','test','mock.json']
exec((src/'manager.py').read_text('utf8').split('try:\n action=sys.argv')[0])
async def run(folder):
 import jsonschema,ezdxf
 from mcp import ClientSession,StdioServerParameters
 from mcp.client.stdio import stdio_client
 e=entry(True,'com')
 e['env'].update(MCP_CLIENT='check',DISCOVERY_MODE='off',ALLOWED_PATHS=folder)
 async with stdio_client(StdioServerParameters(**e)) as streams:
  async with ClientSession(*streams) as s:
   await s.initialize()
   tools=(await s.list_tools()).tools
   for tool in tools:jsonschema.Draft202012Validator.check_schema(tool.inputSchema)
   print('Schemas',len(tools),flush=True)

   assert set(SOLIDS+ARCH+NATIVE)<={t.name for t in tools}
   assert not {'system_run_lisp','system_run_command'}&{t.name for t in tools}
   Path('tools.md').write_text('# AutoCAD MCP Manager · Version 4\n\nСнимок каталога для режима COM с редактированием. Проверены описания параметров, выполнение зависит от AutoCAD и чертежа. Используйте имя в запросе к Claude.\n\n'+'\n'.join('- `'+t.name+'` — '+(t.description or '').split('\n')[0][:140] for t in sorted(tools,key=lambda t:t.name)),encoding='utf8')
with tempfile.TemporaryDirectory() as folder:asyncio.run(run(folder))
