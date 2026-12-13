"""Executed by optional Blender 4.x, not by the studio Python interpreter."""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Vector
root=Path(sys.argv[sys.argv.index('--')+1]);o=json.loads((root/'settings.json').read_text());w=int(o.get('size',1920))
if w not in (640,1024,1920,3840,7680):raise ValueError('Unsupported photography resolution')
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(root/'model.glb'))
meshes=[x for x in bpy.context.scene.objects if x.type=='MESH'];points=[x.matrix_world@Vector(p) for x in meshes for p in x.bound_box];lo=Vector(tuple(min(p[i] for p in points) for i in range(3)));hi=Vector(tuple(max(p[i] for p in points) for i in range(3)));c=(lo+hi)/2;s=max(hi-lo);scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=True
world=bpy.data.worlds.new('Studio environment');scene.world=world;world.use_nodes=True;bg=world.node_tree.nodes.get('Background');bg.inputs['Color'].default_value=(.45,.52,.65,1);bg.inputs['Strength'].default_value=.5
# Optional HDRI supplied via local CLI settings (not through web request).
if o.get('hdr_path'):
    tex=world.node_tree.nodes.new('ShaderNodeTexEnvironment');tex.image=bpy.data.images.load(o['hdr_path']);world.node_tree.links.new(tex.outputs['Color'],bg.inputs['Color']);bg.inputs['Strength'].default_value=1

def area(name,offset,power,size):
    light=bpy.data.lights.new(name,'AREA');light.energy=power*s*s;light.shape='DISK';light.size=s*size;obj=bpy.data.objects.new(name,light);scene.collection.objects.link(obj);obj.location=c+Vector(offset)*s;obj.rotation_euler=(c-obj.location).to_track_quat('-Z','Y').to_euler()
area('Key',(1,-1,2),850,1.5);area('Fill',(-1,-.2,1),400,2);area('Rim',(.3,1,1.6),700,1)
def cube(name,loc,scale,color,metal=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);obj=bpy.context.object;obj.name=name;obj.dimensions=scale;mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1);mat.use_nodes=True;p=mat.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=.65;obj.data.materials.append(mat)
if o.get('environment')!='transparent':
    cube('Concrete floor',(c.x,c.y,lo.z-.035*s),(12*s,12*s,.05*s),(.18,.2,.22))
    if o.get('environment')=='hangar':
        cube('Rear wall',(c.x,c.y+2*s,lo.z+1.4*s),(6*s,.08*s,3*s),(.24,.28,.31));cube('Roof',(c.x,c.y,lo.z+2.8*s),(6*s,5*s,.08*s),(.22,.24,.26));
        for j in range(-3,4):cube('Steel column',(c.x+j*s*.75,c.y+1.92*s,lo.z+1.4*s),(.06*s,.12*s,2.8*s),(.13,.15,.18),.6)
scene.render.film_transparent=o.get('environment')=='transparent';az,el=map(math.radians,o.get('angle',[40,25]));v=Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)));bpy.ops.object.camera_add(location=c+v*s*3);cam=bpy.context.object;cam.rotation_euler=(c-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=s*1.55;scene.camera=cam;scene.render.resolution_x=w;scene.render.resolution_y=round(w*9/16);scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.filepath=str(root/'render.png');bpy.ops.render.render(write_still=True)
