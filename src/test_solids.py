"""Run inside the staged runtime, with a stub model space and no real drawing."""
import os,sys,asyncio
from pathlib import Path
from unittest.mock import MagicMock,patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).parent.resolve()/'pro'))
os.environ.update(ENABLE_3D='true',READ_ONLY='false',AUTOCAD_MCP_BACKEND='com',CAD_LAUNCH='never')
import server,cad_3d
from backends import com_backend as com
async def run():
    ms=MagicMock()
    backend=object.__new__(com.ComBackend)
    async def direct(fn):return fn()
    backend._run=direct
    ctx=SimpleNamespace(lifespan_context={'backend':backend})
    with patch.object(com,'_acad_doc',return_value=SimpleNamespace(ModelSpace=ms)):
        await backend.solid_box(100,100,50,200,200,100)
        pt,*dims=ms.AddBox.call_args.args
        assert tuple(pt.value)==(100,100,50) and dims==[200,200,100]
        await cad_3d.helix_3d(0,0,0,10,5,3,ctx=ctx)
        coords=ms.Add3DPoly.call_args.args[0].value
        assert len(coords)==193*3 and coords[0]==10 and coords[-1]==15
        for kind in ('sphere','cone','torus','wedge'):
            await cad_3d.solid_primitive(kind,0,0,0,10,20,2,30,40,ctx)
            getattr(ms,'Add'+kind.title()).assert_called_once()
        server.config.settings.read_only=True
        try:await cad_3d.helix_3d(0,0,0,1,1,1,ctx=ctx)
        except server.ToolError:pass
        else:raise AssertionError('read-only')
        ms.Add3DPoly.assert_called_once()
    print('PASS: AddBox, Add3DPoly, 4 primitives and read-only')
asyncio.run(run())
