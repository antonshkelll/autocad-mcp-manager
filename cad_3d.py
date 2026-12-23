"""Additional bounded 3D operations for the live Windows backend."""
import math
from typing import Literal
from server import mcp, cad_tool, Context, ToolError, _backend, _require_3d, config

def helix_points(cx,cy,z,radius,pitch,turns,segments,clockwise):
    if not all(map(math.isfinite,(cx,cy,z,radius,pitch,turns))) or not (0<radius<=1e8 and 0<abs(pitch)<=1e8 and 0<turns<=500 and 12<=segments<=256):
        raise ValueError("Check radius, signed pitch, turns and segments per turn")
    n=max(1,math.ceil(turns*segments))
    if n>20000:raise ValueError("Reduce turns or resolution to 20000 segments")
    points=[]
    for i in range(n+1):
        t=turns*i/n
        a=(-1 if clockwise else 1)*math.tau*t
        points.extend((cx+radius*math.cos(a),cy+radius*math.sin(a),z+pitch*t))
    return points

async def create(ctx,build):
    _require_3d()
    if config.settings.read_only:raise ToolError("Read-only mode")
    from backends.com_backend import ComBackend,_acad_doc
    backend=_backend(ctx)
    if not isinstance(backend,ComBackend):raise ToolError("Live COM required")
    def draw():
        obj=build(_acad_doc().ModelSpace)
        return {"ok":True,"handle":str(obj.Handle),"type":str(obj.ObjectName)}
    return await backend._run(draw)

@cad_tool(summary="3D helix as one 3D polyline, signed pitch and turns",cost="mutate")
@mcp.tool(tags={"solid"})
async def helix_3d(cx:float,cy:float,z:float,radius:float,pitch:float,turns:float,segments:int=64,clockwise:bool=False,ctx:Context=None)->dict:
    """Create one sampled spiral (3D polyline, NOT native HELIX) around WCS Z. Pitch is rise per turn. Ask before substituting for a native helix."""
    pts=helix_points(cx,cy,z,radius,pitch,turns,segments,clockwise)
    def draw(ms):
        import pythoncom,win32com.client
        return ms.Add3DPoly(win32com.client.VARIANT(pythoncom.VT_ARRAY|pythoncom.VT_R8,pts))
    return await create(ctx,draw)

@cad_tool(summary="Create a native sphere, cone, torus or wedge via COM",cost="mutate")
@mcp.tool(tags={"solid"})
async def solid_primitive(shape:Literal["sphere","cone","torus","wedge"],cx:float,cy:float,cz:float,radius:float=0,height:float=0,tube_radius:float=0,length:float=0,width:float=0,ctx:Context=None)->dict:
    """Native WCS solid. Sphere: radius. Cone: base radius and height. Torus: major radius and smaller tube_radius. Wedge: length, width, height. Coordinates specify ActiveX center."""
    dims={"sphere":(radius,),"cone":(radius,height),"torus":(radius,tube_radius),"wedge":(length,width,height)}[shape]
    if not all(map(math.isfinite,(cx,cy,cz))) or not all(0<x<=1e8 for x in dims) or (shape=="torus" and tube_radius>=radius):
        raise ToolError("Invalid dimensions")
    def draw(ms):
        from backends.com_backend import _apoint
        fn={"sphere":"AddSphere","cone":"AddCone","torus":"AddTorus","wedge":"AddWedge"}[shape]
        return getattr(ms,fn)(_apoint(cx,cy,cz),*dims)
    return await create(ctx,draw)
