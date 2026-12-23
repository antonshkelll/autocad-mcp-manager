import os,sys,json,time
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here)
sys.path.insert(0,str(here/'pro'))
import server
if server.config.settings.enable_3d and os.getenv("AUTOCAD_MCP_BACKEND")=="com" and not server.config.settings.read_only:
 import cad_3d
from discovery.aliases import TOOL_ALIASES, ToolAliases
for name,words in {
 'solid_box':'параллелепипед куб коробка брус плита перекрытие балка фундамент',
 'solid_cylinder':'цилиндр колонна свая',
 'solid_boolean':'объединить вычесть пересечение отверстие',
 'solid_extrude':'выдавить выдавливание вытянуть экструзия',
 'solid_revolve':'вращение вращать',
 'solid_primitive':'sphere cone torus wedge сфера шар конус тор клин',
 'helix_3d':'helix spiral спираль пружина витки',
 'arch_wall':'стены стену стена перегородка',
 'arch_opening':'проем проём окно дверь окна двери',
 'arch_stair':'лестница лестницу ступени',
 'arch_room':'помещение комната площадь',
 'arch_grid':'оси сетка',
 'arch_schedule':'ведомость спецификация',
 'arch_plan_from_spec':'план этаж планировка',
 'dimension_linear':'размер длина ширина',
 'drawing_info':'чертеж чертёж файл',
 'layer_list':'слои',
 'drawing_export_pdf':'печать экспорт',
}.items():
 old=TOOL_ALIASES.get(name,ToolAliases())
 TOOL_ALIASES[name]=ToolAliases(acad=old.acad,synonyms=old.synonyms+tuple(words.split()))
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
