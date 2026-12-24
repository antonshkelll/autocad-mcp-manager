"""AutoCAD 2021 .NET bridge. Only the fixed command and a random id enter the command line."""
import json,math,os,re,sys,time,uuid
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here)
sys.path.insert(0,str(here/'pro'))
from server import mcp,cad_tool,Context,ToolError,_backend,_require_3d,config
from discovery.aliases import TOOL_ALIASES,ToolAliases

def handle(value):
    if not isinstance(value,str) or not re.fullmatch('[1-9A-Fa-f][0-9A-Fa-f]{0,15}',value):
        raise ToolError('Provide a hexadecimal AutoCAD handle, not an ObjectID.')
    return value.upper()

def exchange(doc,op,params):
    if not str(doc.Application.Version).startswith('24.0'):
        raise ToolError('Native tools target full AutoCAD 2021 only.')
    if doc.GetVariable('CMDACTIVE') or not doc.GetVariable('TILEMODE') or not doc.Path:
        raise ToolError('Open a saved DWG, select Model and finish active commands.')
    jobs=Path(os.environ['LOCALAPPDATA'])/'AutoCAD MCP Manager 4'/'jobs'
    jobs.mkdir(parents=True,exist_ok=True)
    if jobs.is_symlink() or jobs.is_junction():raise ToolError('Invalid job directory')
    token=uuid.uuid4().hex
    job=jobs/token
    req=job.with_suffix('.json')
    out=job.with_suffix('.out')
    with req.open('x',encoding='utf8') as f:
        json.dump(dict(op=op,doc=doc.FullName,expires=int(time.time())+20,**params),f,allow_nan=False)
    try:
        doc.SendCommand('ACMCP4RUN '+token+'\r')
        until=time.monotonic()+8
        while not out.exists() and time.monotonic()<until:time.sleep(.1)
        if not out.exists():
            raise ToolError('No response from CadMcp4. Check plug-in loading and drawing before retrying. Do not retry automatically.')
        data=json.loads(out.read_text('utf-8-sig'))
        if not data.get('ok'):raise ToolError(str(data.get('error','AutoCAD error')))
        return data
    finally:
        for ext in ('.json','.out','.active'):
            try:job.with_suffix(ext).unlink(missing_ok=True)
            except OSError:pass

async def run(ctx,op,**params):
    _require_3d()
    if config.settings.read_only or os.getenv('AUTOCAD_MCP_BACKEND')!='com':raise ToolError('COM editing required')
    from backends.com_backend import ComBackend,_acad_doc
    backend=_backend(ctx)
    if not isinstance(backend,ComBackend):raise ToolError('Live COM required')
    return await backend._run(lambda:exchange(_acad_doc(),op,params))

def distance(x):
    if not 0<x<1e9:raise ToolError('Expected positive distance in drawing units')
    return x

def register():
    for name,words in {
        'solid_loft':'loft лофт сечения сечениям переход',
        'solid_sweep':'sweep протянуть протягивание траектории профиль труба перила',
        'solid_edges':'edges ребра рёбра грани',
        'solid_fillet':'filletedge скруглить скругление сопряжение',
        'solid_chamfer':'chamferedge фаска фаску'
    }.items():TOOL_ALIASES[name]=ToolAliases(synonyms=tuple(words.split()))

    @cad_tool(summary='LOFT: solid through ordered closed profiles in AutoCAD 2021',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def solid_loft(profiles:list[str],ctx:Context=None)->dict:
        """AutoCAD 2021: create a solid through 2–64 distinct closed planar profile handles in order, without guides. Do not repeat on timeout."""
        seq=[handle(h) for h in profiles]
        if not 2<=len(seq)<=64 or len(set(seq))!=len(seq):raise ToolError('Need 2–64 different profiles')
        return await run(ctx,'loft',profiles=seq)

    @cad_tool(summary='SWEEP: sweep closed profile along a curve',cost='mutate')
    @mcp.tool(tags={'solid'})
    async def solid_sweep(profile:str,path:str,ctx:Context=None)->dict:
        """AutoCAD 2021: place closed planar profile at curve start. Supply two handles. Align profile to path. Do not repeat on timeout."""
        seq=[handle(profile),handle(path)]
        if seq[0]==seq[1]:raise ToolError('Profile and path must differ')
        return await run(ctx,'sweep',profiles=seq)

    @cad_tool(summary='List solid edges with adjacent faces and endpoints',cost='read')
    @mcp.tool(tags={'solid'},annotations={'readOnlyHint':True})
    async def solid_edges(source:str,ctx:Context=None)->dict:
        """AutoCAD 2021: list edge/face pairs per 3DSOLID handle. Re-read after every modification. Never guess indices."""
        return await run(ctx,'edges',source=handle(source))

    @cad_tool(summary='3D fillet on a single solid edge',cost='mutate')
    @mcp.tool(tags={'solid'},annotations={'destructiveHint':True})
    async def solid_fillet(source:str,edge:int,radius:float,ctx:Context=None)->dict:
        """AutoCAD 2021: edit one edge in place. First call solid_edges; confirm ambiguous selections with user."""
        return await run(ctx,'fillet',source=handle(source),edge=edge,a=distance(radius))

    @cad_tool(summary='3D chamfer on one solid edge and adjacent face',cost='mutate')
    @mcp.tool(tags={'solid'},annotations={'destructiveHint':True})
    async def solid_chamfer(source:str,edge:int,face:int,distance1:float,distance2:float,ctx:Context=None)->dict:
        """AutoCAD 2021: edit in place. Use an edge/face pair from solid_edges and two positive distances."""
        return await run(ctx,'chamfer',source=handle(source),edge=edge,face=face,a=distance(distance1),b=distance(distance2))

if config.settings.enable_3d and not config.settings.read_only and os.getenv('AUTOCAD_MCP_BACKEND')=='com':
    register()
import spds_bridge
