"""Expose the bundled Claude skill to MCP clients without changing account settings."""
from pathlib import Path
import sys,os,zipfile
here=Path(__file__).resolve().parent
os.chdir(here)
sys.path.insert(0,str(here/'pro'))
import server
from discovery.aliases import TOOL_ALIASES, ToolAliases

with zipfile.ZipFile(here/'spds-autocad.zip') as archive:
    guide=archive.read('spds-autocad/SKILL.md').decode('utf-8-sig')
TOOL_ALIASES['spds_autocad']=ToolAliases(synonyms=('ГОСТ','СПДС','листы','оформление','штамп','разметка','spds','gost'))

@server.cad_tool(summary="ГОСТ и СПДС: инструкции по оформлению листа, штампа, размеров и печати",cost="read")
@server.mcp.tool(annotations={"readOnlyHint":True},tags={"layout","query"})
async def spds_autocad()->dict:
    """Перед оформлением чертежей по ГОСТ и СПДС получи инструкцию. Она не изменяет DWG и не удостоверяет соответствие нормам."""
    return {"skill":"spds-autocad","instructions":guide}

import bridge
