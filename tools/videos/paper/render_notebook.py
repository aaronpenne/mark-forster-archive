import bpy,math,sys,json,random
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as w2c
SCALE,SPP,OUT=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]; random.seed(2); SP=sys.argv[4]=='two'; LONG=sys.argv[4]=='long'; PW=5.7 if SP else 20; GAP=.06 if SP else 0
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; C=bpy.context
def mat(n): m=bpy.data.materials.new(n); m.use_nodes=True; return m,m.node_tree.nodes,m.node_tree.links,m.node_tree.nodes['Principled BSDF']
def link(o): S.collection.objects.link(o); return o
# page: x to the right, y up, 1 unit = 1 cm. Top left corner of the page is at (0, 6.2).
TOP=6.2
def zf(x,y,k=0): return .05*math.exp(-x/1.1)*(1+.25*math.sin(y*.5+k))+.03*math.sin(x*.24+y*.12+k)+.012*math.sin(y*.55-x*.33+k*2)
def sheet(k,z0,tex,dx=0,rot=0,side=1):
    n,mm=150,150; vs=[];fs=[];uv=[]
    for j in range(mm+1):
        for i in range(n+1):
            x,y=PW*i/n,TOP-20*j/mm; vs.append((side*(x+GAP+dx+rot*y),y,z0+zf(x,y,k+(9 if side<0 else 0)))); uv.append((i/n,1-j/mm))
    for j in range(mm):
        for i in range(n): a=j*(n+1)+i; fs.append((a,a+n+1,a+n+2,a+1))
    me=bpy.data.meshes.new('p'); me.from_pydata(vs,[],fs); l=me.uv_layers.new()
    for p in me.polygons:
        p.use_smooth=True
        for li in p.loop_indices: l.data[li].uv=uv[me.loops[li].vertex_index]
    o=link(bpy.data.objects.new('p',me)); me.materials.append(tex); return o
pm,n,L,b=mat('paper'); t=n.new('ShaderNodeTexImage'); t.image=bpy.data.images.load('/tmp/nb/'+('page2.png' if SP else 'page.png')); L.new(t.outputs[0],b.inputs['Base Color']); L.new(t.outputs[1],b.inputs['Alpha']); b.inputs['Roughness'].default_value=.78; b.inputs['Specular IOR Level'].default_value=.25
g=n.new('ShaderNodeNewGeometry'); h=None
def nz(s,d,a):
    q=n.new('ShaderNodeTexNoise'); q.inputs['Scale'].default_value=s; q.inputs['Detail'].default_value=d; L.new(g.outputs['Position'],q.inputs[0]); m=n.new('ShaderNodeMath'); m.operation='MULTIPLY'; m.inputs[1].default_value=a; L.new(q.outputs[0],m.inputs[0]); return m.outputs[0]
ad=n.new('ShaderNodeMath'); L.new(nz(38,6,.0022),ad.inputs[0]); L.new(nz(.9,2,.035),ad.inputs[1]); bu=n.new('ShaderNodeBump'); bu.inputs['Distance'].default_value=1; L.new(ad.outputs[0],bu.inputs['Height']); L.new(bu.outputs[0],b.inputs['Normal'])
for k in range(7): sheet(k*1.7,-k*.035,pm,-random.uniform(0,.05)*(k>0),random.uniform(-.002,.002)*(k>0))
if SP:
    for k in range(5): sheet(k*1.3,-k*.035,pm,-random.uniform(0,.05)*(k>0),random.uniform(-.002,.002)*(k>0),-1)
# cardboard back cover
cm,n2,L2,b2=mat('card'); b2.inputs['Base Color'].default_value=(.30,.235,.165,1); b2.inputs['Roughness'].default_value=.9
bpy.ops.mesh.primitive_cube_add(size=1,location=(9.9,-4,-.36)); o=C.object; o.scale=(20.1,21,.08); o.data.materials.append(cm)
if SP: o.scale=(12.0,21,.08); o.location=(0,-4,-.36)
# spiral: one continuous wire through every hole
wm,_,_,wb=mat('wire'); wb.inputs['Metallic'].default_value=1; wb.inputs['Base Color'].default_value=(.56,.57,.59,1); wb.inputs['Roughness'].default_value=.24
cu=bpy.data.curves.new('w','CURVE'); cu.dimensions='3D'; cu.bevel_depth=.036; cu.bevel_resolution=8; sp=cu.splines.new('POLY'); pts=[]; R=.46 if SP else .33; cx=0 if SP else .07; cz=-.02; pitch=.635; y0=TOP-.4+pitch*2
for i in range(36*40):
    a=i/40*2*math.pi; fr=(i%40)/40; lean=(.0 if fr<.5 else (fr-.5)*2)   # the wire crosses over on the back
    y=y0-pitch*(i//40+ (fr*.35 if fr<.5 else .175+(fr-.5)*2*.825)); pts.append((cx+R*math.cos(a),y,cz+R*.92*math.sin(a),1))
sp.points.add(len(pts)-1)
for p,q in zip(sp.points,pts): p.co=q
sp.use_smooth=True; cu.materials.append(wm); link(bpy.data.objects.new('w',cu))
# desk
dm,n,L,b=mat('desk'); g=n.new('ShaderNodeNewGeometry'); mp=n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1.6,.07,1); L.new(g.outputs['Position'],mp.inputs[0]); q=n.new('ShaderNodeTexNoise'); q.inputs['Scale'].default_value=3; q.inputs['Detail'].default_value=10; q.inputs['Distortion'].default_value=.5; L.new(mp.outputs[0],q.inputs[0]); r=n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=.3; r.color_ramp.elements[1].position=.7; r.color_ramp.elements[0].color=(.16,.085,.045,1); r.color_ramp.elements[1].color=(.36,.21,.115,1); L.new(q.outputs[0],r.inputs[0]); L.new(r.outputs[0],b.inputs['Base Color']); b.inputs['Roughness'].default_value=.42
bpy.ops.mesh.primitive_plane_add(size=90,location=(0,0,-.62)); C.object.data.materials.append(dm)
# window light with soft bars, and a dim room
def area(loc,tg,sx,sy,p,c):
    l=bpy.data.lights.new('a','AREA'); l.shape='RECTANGLE'; l.size=sx; l.size_y=sy; l.energy=p; l.color=c; o=link(bpy.data.objects.new('a',l)); o.location=loc; o.rotation_euler=(Vector(tg)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
for dx in (-9,9): area((-34+dx*.5,38+dx*.8,34),(6,0,0),9,16,15500,(1,.965,.92))
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.80,.88,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=.42
cam=bpy.data.cameras.new('c'); cam.sensor_width=36; o=link(bpy.data.objects.new('c',cam)); tg=Vector((4.1,1.75,0)); loc=Vector((3.9,-2.6,44))
if LONG: tg=Vector((4.65,1.05,0)); loc=Vector((4.45,-3.3,44))
if SP: tg=Vector((0,1.25,0)); loc=Vector((-.1,-2.9,44))
o.location=loc; o.rotation_euler=(tg-loc).to_track_quat('-Z','Y').to_euler(); o.rotation_euler.rotate_axis('Z',math.radians(.9)); cam.lens=36*(tg-loc).length/(12.1 if SP else 11.3 if LONG else 10.0); S.camera=o
cam.dof.use_dof=True; cam.dof.focus_distance=(tg-loc).length; cam.dof.aperture_fstop=1.6
S.render.engine='CYCLES'; S.cycles.samples=SPP; S.cycles.use_denoising=True; S.cycles.max_bounces=6; S.render.resolution_x=1280; S.render.resolution_y=1080; S.render.resolution_percentage=SCALE; S.view_settings.view_transform='Standard'; S.view_settings.exposure=.17; S.render.image_settings.color_depth='16'; S.render.filepath=OUT
bpy.context.view_layer.update()
m={}
for X,Y in (((-5.4,.5),(5.4,.5),(5.4,9.5),(-5.4,9.5)) if SP else ((1,.5),(12,.5),(12,11),(1,11))):
    v=w2c(S,o,Vector((X,TOP-Y,zf(abs(X),TOP-Y)))); m[f'{X},{Y}']=(v.x,1-v.y)
json.dump(m,open('/tmp/nb/'+sys.argv[4]+'.json','w'))
import time;t=time.time();bpy.ops.render.render(write_still=True);print('render',time.time()-t)
