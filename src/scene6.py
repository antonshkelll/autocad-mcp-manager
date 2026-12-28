import bpy,sys,json
from mathutils import Vector,Matrix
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
    corners=[]
    for x,y,z,l,w,h in boxes:
        pos=Vector((x+l/2,y+w/2,z+h/2))
        corners.extend(Vector((x+i*l,y+j*w,z+k*h)) for i in (0,1) for j in (0,1) for k in (0,1))
        bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
        obj=bpy.context.object
        obj.data.transform(Matrix.Diagonal((l,w,h,1)))
        obj.data.update()
        obj.data.materials.append(mat)
    target=Vector([(min(p[i] for p in corners)+max(p[i] for p in corners))/2 for i in range(3)])
    radius=max((p-target).length for p in corners)
    if radius<1e-6:raise ValueError('Проверьте размеры модели')
    bpy.ops.object.light_add(type='AREA',location=target+Vector((.7,-.7,1.4))*radius)
    lamp=bpy.context.object
    lamp.data.energy=power
    lamp.data.size=radius
    lamp.rotation_euler=(target-lamp.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add(location=cam)
    s.camera=bpy.context.object
    from bpy_extras.object_utils import world_to_camera_view
    eye=Vector(cam)-target
    if eye.length<1e-6:eye=Vector((1,-1,.7)).normalized()*radius
    rot=(-eye).to_track_quat('-Z','Y')
    frame=s.camera.data.view_frame(scene=s)
    tx=min(abs(v.x/v.z) for v in frame)*.88
    ty=min(abs(v.y/v.z) for v in frame)*.88
    local=[rot.inverted() @ (p-target) for p in corners]
    distance=max(eye.length,max(p.z+max(abs(p.x)/tx,abs(p.y)/ty,radius*.01) for p in local))
    s.camera.location=target+eye.normalized()*distance
    s.camera.rotation_euler=rot.to_euler()
    s.camera.data.clip_start=max(1e-6,(distance-max(p.z for p in local))*.25)
    s.camera.data.clip_end=(distance+radius)*2
    bpy.context.view_layer.update()
    for pnt in corners:
        u,v,depth=world_to_camera_view(s,s.camera,pnt)
        if not (.05<=u<=.95 and .05<=v<=.95 and s.camera.data.clip_start<depth<s.camera.data.clip_end):
            raise ValueError('Объект не помещается в кадр. Проверьте координаты и размеры.')
    print('CAD6_CAMERA '+json.dumps(list(s.camera.location)),flush=True)
    s.render.filepath=str(p.with_suffix('.png'))
    bpy.ops.wm.save_as_mainfile(filepath=str(p.with_suffix('.blend')))
    bpy.ops.render.render(write_still=True)
