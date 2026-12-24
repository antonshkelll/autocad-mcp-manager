"""Run in isolated runtime. No AutoCAD or active user documents required."""
import os,sys,math,asyncio
from pathlib import Path
from unittest.mock import patch,MagicMock
src=Path(__file__).parent.resolve()
os.environ.update(AUTOCAD_MCP_BACKEND='com',READ_ONLY='false',ENABLE_3D='true',TOOL_PACKS='all',CAD_LAUNCH='never')
sys.path.insert(0,str(src/'pro'))
import server
server.main=lambda:None
import native_bridge
from backends import com_backend as cad
from types import SimpleNamespace
import win32com.client
space=MagicMock()
poly=space.AddLightWeightPolyline.return_value
poly.Area=7200
h=space.AddHatch.return_value
h.ObjectName='AcDbHatch'
runner=SimpleNamespace(_run=None)
async def dispatch(job):return job()
runner._run=dispatch
with patch.object(cad,'_msp',return_value=space),patch.object(cad,'_entity_info',side_effect=lambda e:e),patch.object(cad,'_regen'),patch.object(cad,'_av',side_effect=lambda v:v),patch.object(win32com.client,'VARIANT',return_value='loop'):
 for name in ['ANSI31','SOLID']:
  space.reset_mock()
  result=cad.ComBackend._create_hatch_job(runner,name,[[0,0],[120,0],[120,60],[0,60],[0,0]],2,45)()
  assert result is h
  space.AddHatch.assert_called_once_with(1,name,False)
  h.AppendOuterLoop.assert_called_once_with('loop')
  h.Evaluate.assert_called_once()
  poly.Delete.assert_called_once()
  assert space.mock_calls[2][0]=='AddHatch().AppendOuterLoop',space.mock_calls
  print(name,'OK')
 for points in [[],[[1,1],[1,1],[1,2]]]:
  try:cad.ComBackend._create_hatch_job(runner,'ANSI31',points)
  except Exception:continue
  raise AssertionError('Invalid polygon')
 dim=asyncio.run(cad.ComBackend.dimension_aligned(runner,0,0,120,0,60,-15))
 assert dim is space.AddDimAligned.return_value
 print('DIMENSION OK')
