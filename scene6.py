import bpy,sys,json
from mathutils import Vector
from pathlib import Path
if '--' not in sys.argv:
    print('CAD6_READY')
else:
    p=Path(sys.argv[-1])
    boxes,rgb,cam,power=json.loads(p.read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=16
    s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=1280,800,100
    mat=bpy.data.materials.new('Материал')
    mat.use_nodes=True
    mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*rgb,1)
    target=Vector((0,0,0))
    for x,y,z,l,w,h in boxes:
        pos=Vector((x+l/2,y+w/2,z+h/2))
        target+=pos
        bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
        obj=bpy.context.object
        obj.dimensions=(l,w,h)
        obj.data.materials.append(mat)
    target/=len(boxes)
    bpy.ops.object.light_add(type='AREA',location=target+Vector((4,-4,8)))
    lamp=bpy.context.object
    lamp.data.energy=power
    lamp.data.size=6
    lamp.rotation_euler=(target-lamp.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add(location=cam)
    s.camera=bpy.context.object
    s.camera.rotation_euler=(target-Vector(cam)).to_track_quat('-Z','Y').to_euler()
    s.render.filepath=str(p.with_suffix('.png'))
    bpy.ops.wm.save_as_mainfile(filepath=str(p.with_suffix('.blend')))
    bpy.ops.render.render(write_still=True)
