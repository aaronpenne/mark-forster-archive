import bpy,math,sys,random
from mathutils import Vector
SCALE,SPP,OUT=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]; DESK=tuple(float(v) for v in sys.argv[4].split(',')); random.seed(2)
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; C=bpy.context
def mat(n): m=bpy.data.materials.new(n); m.use_nodes=True; return m,m.node_tree.nodes,m.node_tree.links,m.node_tree.nodes['Principled BSDF']
def link(o): S.collection.objects.link(o); return o
# 1 unit is 1 cm. The top left corner of the page is the origin and y goes down the page.
def zf(x,y,k=0): return .10*math.exp(-x/1.3)+.035*math.sin(x*.32+y*.10+k)+.05*math.exp(-((x-13)**2+(y)**2)/9)*(k==0)
def sheet(k,z0,m,dx,rot):
    n,mm=160,140; vs=[];fs=[];uv=[]
    for j in range(mm+1):
        for i in range(n+1): x,y=13*i/n,11*j/mm; vs.append((x+dx+rot*y,-y+rot*x,z0+zf(x,y,k))); uv.append((i/n,1-j/mm))
    for j in range(mm):
        for i in range(n): a=j*(n+1)+i; fs.append((a,a+n+1,a+n+2,a+1))
    me=bpy.data.meshes.new('p'); me.from_pydata(vs,[],fs); l=me.uv_layers.new()
    for p in me.polygons:
        p.use_smooth=True
        for li in p.loop_indices: l.data[li].uv=uv[me.loops[li].vertex_index]
    me.materials.append(m); link(bpy.data.objects.new('p',me))
def noise(n,L,b,parts):
    g=n.new('ShaderNodeNewGeometry'); last=None
    for s,d,a in parts:
        q=n.new('ShaderNodeTexNoise'); q.inputs['Scale'].default_value=s; q.inputs['Detail'].default_value=d; L.new(g.outputs['Position'],q.inputs[0]); m=n.new('ShaderNodeMath'); m.operation='MULTIPLY'; m.inputs[1].default_value=a; L.new(q.outputs[0],m.inputs[0])
        if last: k=n.new('ShaderNodeMath'); L.new(last,k.inputs[0]); L.new(m.outputs[0],k.inputs[1]); last=k.outputs[0]
        else: last=m.outputs[0]
    bu=n.new('ShaderNodeBump'); bu.inputs['Distance'].default_value=1; L.new(last,bu.inputs['Height']); L.new(bu.outputs[0],b.inputs['Normal'])
pm,n,L,b=mat('paper'); t=n.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(__import__('os').path.abspath('page.png')); L.new(t.outputs[0],b.inputs['Base Color']); L.new(t.outputs[1],b.inputs['Alpha']); b.inputs['Roughness'].default_value=.85; b.inputs['Specular IOR Level'].default_value=.2; noise(n,L,b,[(40,5,.0012),(.8,2,.02)])
for k in range(9): sheet(k*1.7,-k*.05,pm,(0 if k==0 else random.uniform(-.02,.03)),random.uniform(-.0015,.0015)*(k>0))
cm,n,L,b=mat('card'); b.inputs['Base Color'].default_value=(.30,.24,.17,1); b.inputs['Roughness'].default_value=.9
bpy.ops.mesh.primitive_cube_add(size=1,location=(6.95,-6,-.50)); o=C.object; o.scale=(14.1,12.16,.09); o.data.materials.append(cm)
wm,_,_,b=mat('wire'); b.inputs['Metallic'].default_value=1; b.inputs['Base Color'].default_value=(.62,.63,.65,1); b.inputs['Roughness'].default_value=.22
cu=bpy.data.curves.new('w','CURVE'); cu.dimensions='3D'; cu.bevel_depth=.042; cu.bevel_resolution=8; sp=cu.splines.new('POLY'); pts=[]; R=.34; cx=.10; cz=-.12; pitch=.635
for i in range(20*48):
    a=i/48*2*math.pi; fr=(i%48)/48; y=-.5+pitch-pitch*(i//48+(fr*.30 if fr<.5 else .15+(fr-.5)*2*.85)); pts.append((cx+R*math.cos(a),y,cz+R*1.05*math.sin(a),1))
sp.points.add(len(pts)-1)
for p,q in zip(sp.points,pts): p.co=q
sp.use_smooth=True; cu.materials.append(wm); link(bpy.data.objects.new('w',cu))
dm,n,L,b=mat('desk'); b.inputs['Base Color'].default_value=(*DESK,1); b.inputs['Roughness'].default_value=.8; b.inputs['Specular IOR Level'].default_value=.25; noise(n,L,b,[(55,6,.0035),(9,3,.004)])
bpy.ops.mesh.primitive_plane_add(size=90,location=(0,0,-.56)); C.object.data.materials.append(dm)
def area(loc,tg,sx,sy,p,c):
    l=bpy.data.lights.new('a','AREA'); l.shape='RECTANGLE'; l.size=sx; l.size_y=sy; l.energy=p; l.color=c; o=link(bpy.data.objects.new('a',l)); o.location=loc; o.rotation_euler=(Vector(tg)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((-24,26,30),(3,-4,0),12,16,15500,(1,.97,.93))
if len(sys.argv)>6:   # low sun through a window: soft bars of light lie across the desk and the page
    l=bpy.data.lights.new('s','SUN'); l.energy=float(sys.argv[6]); l.angle=math.radians(2.6); l.color=(1,.93,.82); o=link(bpy.data.objects.new('s',l)); D=Vector((.62,-.50,-1)).normalized(); o.rotation_euler=D.to_track_quat('-Z','Y').to_euler()
    bm=mat('bar')[0]; h=16
    def bar(x,y,w2,h2,r=-.16):
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x-D.x/-D.z*h,y-D.y/-D.z*h,h)); o=C.object; o.scale=(w2,h2,.05); o.rotation_euler=(0,0,r); o.data.materials.append(bm); o.visible_camera=False
    for x in (-13.5,-.9,11.2): bar(x,-4,5.2 if x==-.9 else 7.5,60)
    for y in (-3.2,7): bar(0,y,70,.9)
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.90,.94,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=.5
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=16; o=link(bpy.data.objects.new('c',cam)); o.location=((960-700)/120,-(540-44)/120,40); S.camera=o
S.render.engine='CYCLES'; S.cycles.samples=SPP; S.cycles.use_denoising=True; S.cycles.max_bounces=5; S.render.resolution_x=1920; S.render.resolution_y=1080; S.render.resolution_percentage=SCALE; S.view_settings.view_transform='Standard'; S.view_settings.exposure=float(sys.argv[5]) if len(sys.argv)>5 else 0; S.render.image_settings.color_depth='16'; S.render.filepath=OUT
bpy.ops.render.render(write_still=True)
