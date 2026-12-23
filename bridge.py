import os,sys,json,time
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here)
sys.path.insert(0,str(here/'pro'))
import server
from fastmcp.server.middleware import Middleware
class Connection(Middleware):
 async def on_list_tools(self,context,call_next):
  result=await call_next(context)
  if os.getenv('MCP_CLIENT')=='desktop' and result:
   try:
    info=context.fastmcp_context.session.client_params.clientInfo
    if 'claude' in info.name.lower():
     (here/'handshake.json').write_text(json.dumps([os.getpid(),time.time(),len(result),os.environ['AUTOCAD_MCP_BACKEND']]))
   except Exception:pass
  return result
server.mcp.add_middleware(Connection())
server.main()
