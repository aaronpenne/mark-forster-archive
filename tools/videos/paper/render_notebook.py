"""The notebook on the desk. Run ruled_page.py first, then this for each picture, in this folder:
python3 render_notebook.py one 64   (one page), long 64 (one page, moved up for a longer list), two 64 (two pages)."""
import bpy,math,os,sys,random
from mathutils import Vector
HERE=os.path.dirname(os.path.abspath(__file__)); KIND,SPP=sys.argv[1],int(sys.argv[2]); TWO=KIND=='two'; Z,OX,OY={'one':(12,700,44),'long':(12,700,-150),'two':(9.6,1244,44)}[KIND]; DESK=(.020,.085,.078); random.seed(2)
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; C=bpy.context
def mat(n): m=bpy.data.materials.new(n); m.use_nodes=True; return m,m.node_tree.nodes,m.node_tree.links,m.node_tree.nodes['Principled BSDF']
def link(o): S.collection.objects.link(o); return o
# 1 unit is 1 cm. The top left corner of the page is the origin and y goes down the page.
def zf(x,y,k=0): return .10*math.exp(-x/1.3)+.035*math.sin(x*.32+y*.10+k)+.05*math.exp(-((x-13)**2+(y)**2)/9)*(k==0)
def sheet(k,z0,m,dx,rot,side=1):
    n,mm=160,160; w=6.0 if side<0 else 13; vs=[];fs=[];uv=[]
    for j in range(mm+1):
        for i in range(n+1): x,y=w*i/n,15*j/mm; vs.append((side*(x+dx+rot*y+GAP),-y+rot*x,z0+zf(x,y,k))); uv.append((i/n if side>0 else 1-i/n,1-j/mm))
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
GAP=.05 if TWO else 0
def paper(f):
  pm,n,L,b=mat('paper'); t=n.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(os.path.join(HERE,f)); L.new(t.outputs[0],b.inputs['Base Color']); L.new(t.outputs[1],b.inputs['Alpha']); b.inputs['Roughness'].default_value=.85; b.inputs['Specular IOR Level'].default_value=.2; noise(n,L,b,[(40,5,.0012),(.8,2,.02)]); return pm
pm=paper('right.png' if TWO else 'page.png')
for k in range(9): sheet(k*1.7,-k*.05,pm,(0 if k==0 else random.uniform(-.02,.03)),random.uniform(-.0015,.0015)*(k>0))
if TWO:
  pl=paper('left.png')
  for k in range(9): sheet(k*1.3+2,-k*.05,pl,(0 if k==0 else random.uniform(-.02,.03)),random.uniform(-.0015,.0015)*(k>0),-1)
cm,n,L,b=mat('card'); b.inputs['Base Color'].default_value=(.30,.24,.17,1); b.inputs['Roughness'].default_value=.9
bpy.ops.mesh.primitive_cube_add(size=1,location=((3.35,-8,-.50) if TWO else (6.95,-8,-.50))); o=C.object; o.scale=(19.0 if TWO else 14.1,16.16,.09); o.data.materials.append(cm)
wm,_,_,b=mat('wire'); b.inputs['Metallic'].default_value=1; b.inputs['Base Color'].default_value=(.62,.63,.65,1); b.inputs['Roughness'].default_value=.22
cu=bpy.data.curves.new('w','CURVE'); cu.dimensions='3D'; cu.bevel_depth=.042; cu.bevel_resolution=8; sp=cu.splines.new('POLY'); pts=[]; R=.46 if TWO else .34; cx=0 if TWO else .10; cz=-.12; pitch=.635
for i in range(28*48):
    a=i/48*2*math.pi; fr=(i%48)/48; y=-.5+pitch-pitch*(i//48+(fr*.30 if fr<.5 else .15+(fr-.5)*2*.85)); pts.append((cx+R*math.cos(a),y,cz+R*1.05*math.sin(a),1))
sp.points.add(len(pts)-1)
for p,q in zip(sp.points,pts): p.co=q
sp.use_smooth=True; cu.materials.append(wm); link(bpy.data.objects.new('w',cu))
dm,n,L,b=mat('desk'); b.inputs['Base Color'].default_value=(*DESK,1); b.inputs['Roughness'].default_value=.8; b.inputs['Specular IOR Level'].default_value=.25; noise(n,L,b,[(55,6,.0035),(9,3,.004)])
bpy.ops.mesh.primitive_plane_add(size=90,location=(0,0,-.56)); C.object.data.materials.append(dm)
def area(loc,tg,sx,sy,p,c):
    l=bpy.data.lights.new('a','AREA'); l.shape='RECTANGLE'; l.size=sx; l.size_y=sy; l.energy=p; l.color=c; o=link(bpy.data.objects.new('a',l)); o.location=loc; o.rotation_euler=(Vector(tg)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((-24,26,30),(3,-4,0),12,16,15500,(1,.97,.93))
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.90,.94,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=.5
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=192/Z; o=link(bpy.data.objects.new('c',cam)); o.location=((960-OX)/Z/10,-(540-OY)/Z/10,40); S.camera=o
S.render.engine='CYCLES'; S.cycles.samples=SPP; S.cycles.use_denoising=True; S.cycles.max_bounces=5; S.render.resolution_x=1920; S.render.resolution_y=1080; S.view_settings.view_transform='Standard'; S.view_settings.exposure=.22; S.render.image_settings.color_depth='8'; S.render.filepath=os.path.join(HERE,KIND+'.png')
bpy.ops.render.render(write_still=True)
