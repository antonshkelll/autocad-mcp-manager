"""Run with blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python test_framing.py"""
import bpy,sys,json,runpy,tempfile
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
for boxes,eye in [([[0,0,0,2,2,2],[60,0,0,1,1,30]],[1,-1,1]),([[0,0,0,1,2,90]],[0,0,1]),([[-1,-1,-1,2,2,2]],[20,20,20])]:
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'qa.json'
        path.write_text(json.dumps([boxes,[.3,.5,.75],eye,1400]))
        sys.argv=['blender','--',str(path)]
        runpy.run_path(str(Path(__file__).with_name('scene6.py')))
        assert path.with_suffix('.png').stat().st_size>500 and path.with_suffix('.blend').stat().st_size>500
        scene=bpy.context.scene
        visible=[o for o in scene.objects if o.type=='MESH']
        assert len(visible)==len(boxes)
        for obj in visible:
            assert len(obj.data.polygons)==6 and obj.data.materials
            assert tuple(obj.scale)==(1,1,1)
            for corner in obj.bound_box:
                x,y,z=world_to_camera_view(scene,scene.camera,obj.matrix_world @ Vector(corner))
                assert .049<x<.951 and .049<y<.951 and scene.camera.data.clip_start<z<scene.camera.data.clip_end,(x,y,z)
        print('FRAMING PASS',eye,flush=True)
