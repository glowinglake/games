"""Dresses a Rocketbox body (MIT) in armor and writes skinned meshes for the game.
Blender --background --python build_char.py -- <hero|soldier_a|soldier_b> <fbx> <out folder>
Blender axes: front is -Y, left is +X, up is +Z. Output axes are Godot's: (x, z, -y)."""
import bpy,bmesh,sys,os,json,math
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
KIND,FBX,OUT=sys.argv[sys.argv.index("--")+1:][:3]
HERO=KIND=="hero"; os.makedirs(OUT,exist_ok=True); rng=np.random.default_rng(3)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
arm=next(o for o in bpy.data.objects if o.type=="ARMATURE"); body=next(o for o in bpy.data.objects if o.type=="MESH")
bpy.context.view_layer.update()

# ---------- skeleton ----------
B="Bip01 "; J={b.name:arm.matrix_world@b.head_local for b in arm.data.bones}
BONES=[("pelvis",None,"Pelvis"),("spine1","pelvis","Spine"),("spine2","spine1","Spine1"),("chest","spine2","Spine2"),("neck","chest","Neck"),("head","neck","Head")]
for s,S in(("l","L "),("r","R ")): BONES+=[("clav_"+s,"chest",S+"Clavicle"),("ua_"+s,"clav_"+s,S+"UpperArm"),("la_"+s,"ua_"+s,S+"Forearm"),("hand_"+s,"la_"+s,S+"Hand")]
for s,S in(("l","L "),("r","R ")): BONES+=[("ul_"+s,"pelvis",S+"Thigh"),("ll_"+s,"ul_"+s,S+"Calf"),("foot_"+s,"ll_"+s,S+"Foot"),("toe_"+s,"foot_"+s,S+"Toe0")]
IDX={b[0]:i for i,b in enumerate(BONES)}; P={b[0]:J[B+b[2]] for b in BONES}
CHILD={"ua":"la","la":"hand","ul":"ll","ll":"foot"}
def g(v): return np.array([v[0],v[2],-v[1]],float)
def limb_basis(d):                      # -Y runs along the limb, Z stays near forward
    y=-d/np.linalg.norm(d); z=np.array([0,0,1.]); z=z-y*(z@y); z/=np.linalg.norm(z); return np.stack([np.cross(y,z),y,z],1)
REST={}
for n,_,_ in BONES:
    k,_,s=n.partition("_"); R=np.eye(3)
    if k in CHILD: R=limb_basis(g(P[CHILD[k]+"_"+s])-g(P[n]))
    elif k=="hand": R=limb_basis(g(J[B+s.upper()+" Finger2"])-g(P[n]))
    REST[n]=(R,g(P[n]))
def group_to_bone(name):
    n=name.replace(B,"")
    for s,S in(("l","L "),("r","R ")):
        if n.startswith(S):
            t=n[2:]
            for a,b in(("Clavicle","clav_"),("UpperArm","ua_"),("Forearm","la_"),("Hand","hand_"),("Finger","hand_"),("Thigh","ul_"),("Calf","ll_"),("Foot","foot_"),("Toe","toe_")):
                if t.startswith(a): return IDX[b+s]
    return IDX.get({"Pelvis":"pelvis","Spine":"spine1","Spine1":"spine2","Spine2":"chest","Neck":"neck"}.get(n,"head"))

# ---------- close the hands around a grip that runs front to back ----------
def curl(side,angles,thumb):
    pb=arm.pose.bones; Winv=arm.matrix_world.inverted(); R=REST["hand_"+side][0]
    ax=V((R[0,2],-R[2,2],R[1,2])).normalized(); sg=-1 if side=="l" else 1       # hand Z axis, in Blender axes
    def rot(name,axis,deg):
        b=pb[name]; m=arm.matrix_world@b.matrix; h=m.to_translation()
        b.matrix=Winv@(Matrix.Translation(h)@Matrix.Rotation(math.radians(deg),4,axis)@Matrix.Translation(-h)@m); bpy.context.view_layer.update()
    for f in range(1,5):
        for j,a in enumerate(angles): rot(f"{B}{side.upper()} Finger{f}{'' if j==0 else j}",ax,a*sg)
    d=V((R[0,1],-R[2,1],R[1,1]))
    rot(f"{B}{side.upper()} Finger0",d,thumb*sg); rot(f"{B}{side.upper()} Finger01",ax,30*sg); rot(f"{B}{side.upper()} Finger02",ax,40*sg)
curl("r",(68,82,48),-38); curl("l",(68,82,48) if not HERO else (28,38,26),-38 if not HERO else -12)

# ---------- read the posed body ----------
ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me=ev.to_mesh(); MW=ev.matrix_world
bv=np.array([MW@v.co for v in me.vertices]); names=[x.name for x in body.vertex_groups]; g2b=[group_to_bone(n) for n in names]
W=np.zeros((len(bv),len(BONES)))
for v in body.data.vertices:
    for q in v.groups: W[v.index,g2b[q.group]]+=q.weight
W/=np.maximum(W.sum(1,keepdims=True),1e-6); dom=W.argmax(1)
uvl=me.uv_layers[0].data; faces=[(list(p.vertices),[tuple(uvl[l].uv) for l in p.loop_indices],p.material_index) for p in me.polygons]
matn=[m.name for m in body.data.materials]
def sets(*ns): return {IDX[n] for n in ns}
TORSO=sets("pelvis","spine1","spine2","chest","clav_l","clav_r","neck"); HEAD=sets("head","neck")
def bvh(sel,mat=None):
    fs=[f for f,_,m in faces if all(dom[i] in sel for i in f) and (mat is None or matn[m].endswith(mat))]; return BVHTree.FromPolygons([V(p) for p in bv],fs),fs
T_torso,_=bvh(TORSO); T_head,_=bvh(HEAD,"head"); T_all=BVHTree.FromPolygons([V(p) for p in bv],[f for f,_,_ in faces])
def near_weights(p,sel=None):
    # Smooth transfer: inverse-distance mean of the closest vertices.
    d=np.linalg.norm(bv-np.asarray(p),axis=1)
    if sel is not None: d=np.where(np.isin(dom,list(sel)),d,9.)
    k=np.argsort(d)[:14]; w=1/(d[k]+.012)**2; r=(W[k]*w[:,None]).sum(0); return r/r.sum()
def ss(a,b,x): t=min(max((x-a)/(b-a),0),1); return t*t*(3-2*t)
def one(n):
    w=np.zeros(len(BONES)); w[IDX[n]]=1; return w

# ---------- output buffers ----------
VS=[];FS=[];WS=[];UV1=[];UV2=[];MT=[];MATS=[]
def mat(n):
    if n not in MATS: MATS.append(n)
    return MATS.index(n)
def push(vs,fs,ws,uv1,uv2,m):
    o=len(VS); VS.extend(map(tuple,vs)); WS.extend(ws); FS.extend([[o+i for i in f] for f in fs]); UV1.extend(uv1); UV2.extend(uv2); MT.extend([mat(m)]*len(fs))
def grid(Pt,uv,weight,m,closed=False,flip=False,ref=None):
    """Pt: [rows][cols] points. Winding makes the normal point away from the body when u runs from right to left."""
    nv,nu=len(Pt),len(Pt[0]); vs=[p for r in Pt for p in r]
    if ref is not None:
        s=0.
        for a in range(0,nv-1):
            for b in range(0,nu-1,2):
                p=V(Pt[a][b]); n_=(V(Pt[a][b+1])-p).cross(V(Pt[a+1][b])-p); s+=n_.dot(p-(ref(p) if callable(ref) else V(ref)))
        flip=s<0
    ws=[weight(p,i//nu,i%nu) for i,p in enumerate(vs)]; fs=[]
    for a in range(nv-1):
        for b in range(nu-1):
            q=[a*nu+b,a*nu+b+1,(a+1)*nu+b+1,(a+1)*nu+b]; fs.append(q[::-1] if flip else q)
    o=len(VS); VS.extend(tuple(p) for p in vs); WS.extend(ws); MT.extend([mat(m)]*len(fs)); FS.extend([[o+i for i in f] for f in fs])
    fl=[u for r in uv for u in r]; 
    for f in fs: UV1.append([fl[i] for i in f]); UV2.append([fl[i] for i in f])
def push_faces(vs,fs,ws,fuv,fuv2,m):
    o=len(VS); VS.extend(tuple(p) for p in vs); WS.extend(ws); FS.extend([[o+i for i in f] for f in fs]); MT.extend([mat(m)]*len(fs)); UV1.extend(fuv); UV2.extend(fuv2)
def metric(Pt,su=1,sv=1):
    P_=np.array(Pt); nv,nu=P_.shape[:2]; mid=P_[nv//2]; u=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(mid,axis=0),axis=1))])
    c=P_[:,nu//2]; v=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))])
    return [[(u[j]*su,v[i]*sv) for j in range(nu)] for i in range(nv)]
def tube(path,rad,m,weight,seg=8,flat=(1,1),closed=False,up=None,uvs=1.):
    path=[V(p) for p in path]; n=len(path); rows=[]
    for i,p in enumerate(path):
        a=path[(i-1)%n] if closed or i else path[0]; b=path[(i+1)%n] if closed or i<n-1 else path[-1]
        t=(b-a).normalized(); nn=(V(up[i]) if up else V((0,0,1))); nn=(nn-t*nn.dot(t))
        nn=nn.normalized() if nn.length>1e-5 else t.orthogonal().normalized(); bb=t.cross(nn)
        r=rad[i] if hasattr(rad,"__len__") else rad
        rows.append([p+(nn*math.cos(q)*flat[0]+bb*math.sin(q)*flat[1])*r for q in np.linspace(0,2*math.pi,seg+1)])
    if closed: rows.append(rows[0])
    L=np.concatenate([[0],np.cumsum([(V(rows[i+1][0])-V(rows[i][0])).length for i in range(len(rows)-1)])])
    uv=[[(L[i]*uvs,j/seg*2*math.pi*(rad if not hasattr(rad,"__len__") else np.mean(rad))*uvs) for j in range(seg+1)] for i in range(len(rows))]
    grid(rows,uv,lambda p,i,j:weight(p),m)
def lathe(prof,c,axis,xd,m,weight,seg=24,sx=1,uvs=1.):
    axis=V(axis).normalized(); xd=V(xd); xd=(xd-axis*xd.dot(axis)).normalized(); yd=axis.cross(xd); rows=[]
    for r,h in prof: rows.append([V(c)+axis*h+(xd*math.cos(q)*sx+yd*math.sin(q))*r for q in np.linspace(0,2*math.pi,seg+1)])
    R=max(p[0] for p in prof); L=np.concatenate([[0],np.cumsum([math.dist(prof[i],prof[i+1]) for i in range(len(prof)-1)])])
    grid(rows,[[(j/seg*2*math.pi*R*uvs,L[i]*uvs) for j in range(seg+1)] for i in range(len(prof))],lambda p,i,j:weight(p),m)
def ray(tree,c,th,z,default):
    d=V((math.sin(th),-math.cos(th),0)); o=V((c[0],c[1],z))+d*.6; h=tree.ray_cast(o,-d,.6)
    return (V((h[0].x-c[0],h[0].y-c[1],0))).length if h[0] else default
def smooth2(a,k,wrap=True):
    for _ in range(k):
        a=(a*2+(np.roll(a,1,1)+np.roll(a,-1,1) if wrap else np.pad(a,((0,0),(1,1)),"edge")[:,:-2]+np.pad(a,((0,0),(1,1)),"edge")[:,2:]))/4
        q=np.pad(a,((1,1),(0,0)),"edge"); a=(a*2+q[:-2]+q[2:])/4
    return a

SEG=72 if HERO else 40
# ---------- body: keep skin, turn modern clothes into sleeves and trousers ----------
nrm=np.zeros_like(bv)
for f,_,_ in faces:
    a,b,c=bv[f[0]],bv[f[1]],bv[f[2]]; n=np.cross(b-a,c-a)
    for i in f: nrm[i]+=n
nrm/=np.maximum(np.linalg.norm(nrm,axis=1,keepdims=True),1e-9)
hand=sets("hand_l","hand_r"); feet=sets("foot_l","foot_r","toe_l","toe_r"); legs=sets("ul_l","ul_r","ll_l","ll_r"); arms=sets("ua_l","ua_r","la_l","la_r","clav_l","clav_r")
def region(f):
    c=np.bincount([dom[i] for i in f]).argmax()
    return "hand" if c in hand else "boot" if c in feet else "trousers" if c in legs or c==IDX["pelvis"] else "sleeve" if c in arms else "torso"
infl=np.zeros(len(bv)); 
for i in range(len(bv)):
    armw=W[i][[IDX[x] for x in("ua_l","ua_r")]].sum()+.5*W[i][[IDX[x] for x in("la_l","la_r")]].sum(); legw=W[i][[IDX[x] for x in("ul_l","ul_r")]].sum()
    infl[i]=.013*armw+.012*legw
groups={}
for f,uv,m in faces:
    mn=matn[m].split("_")[-1]
    if mn=="opacity":
        if not HERO: continue
        k="hair"
    elif mn=="head": k="face"
    else:
        r=region(f)
        if r=="torso": continue      # replaced by the robe and the cuirass
        k={"hand":"skin","boot":"boot","trousers":"trousers","sleeve":"sleeve","torso":"sleeve"}[r]
    groups.setdefault(k,[]).append((f,uv))
for k,fl in groups.items():
    used=sorted({i for f,_ in fl for i in f}); mp={i:n for n,i in enumerate(used)}
    off=infl if k in("sleeve","trousers") else np.zeros(len(bv))+(.004 if k=="boot" else 0)
    vs=[bv[i]+nrm[i]*off[i] for i in used]
    fuv2=[]
    for f,_ in fl:
        q=[]
        for i in f:
            b=dom[i]; p=bv[i]; o=np.array(P[BONES[b][0]]); q.append(((math.atan2(p[0]-o[0],-(p[1]-o[1]))*.09),p[2]))
        us=[a[0] for a in q]
        if max(us)-min(us)>.25: q=[(a[0]+(.5655 if a[0]<0 else 0),a[1]) for a in q]
        fuv2.append(q)
    push_faces(vs,[[mp[i] for i in f] for f,_ in fl],[W[i] for i in used],[u for _,u in fl],fuv2,k)

# ---------- inner robe with a crossed collar ----------
T_up,_=bvh(TORSO); ut=np.linspace(-math.pi,math.pi,49); uz=np.linspace(1.24,1.535,16)
Ru=np.array([[ray(T_up,(0,.012),t,z,np.nan) for t in ut[:-1]] for z in uz])
for i in range(len(uz)):
    Ru[i][Ru[i]>.24]=np.nan
    if i: Ru[i]=np.where(np.isnan(Ru[i]),Ru[i-1],Ru[i])
Ru=np.where(np.isnan(Ru),.15,Ru); Ru=smooth2(Ru,2)
def Rup(z,t): return float(np.interp(z,uz,[np.interp(t,ut,np.append(r,r[0]),period=2*math.pi) for r in Ru]))
def on_up(z,t,o): r=Rup(z,t)+o; return V((math.sin(t)*r,.012-math.cos(t)*r,z))
cwt=lambda p,*_:near_weights(p,TORSO)
rows=[[on_up(z,t,.013) for t in ut] for z in uz]; grid(rows,[[(t*.13,z) for t in ut] for z in uz],cwt,"robe",ref=lambda p:V((0,.012,p[2])))
for s,o in((1,.020),(-1,.026)):                   # the wearer's left side lies on top
    cl=[]
    for k in np.linspace(0,1,22):
        t=s*(2.9*(1-k)**1.15-.30*k**2); z=1.522-.012*math.cos(t)-.125*ss(.38,1,k)*k; cl.append((t,z))
    band=[[on_up(z+dz*(1 if True else 0),t+dt_*s,o+e) for t,z in cl] for dz,dt_,e in((-.020,-.05,-.004),(-.012,-.03,.003),(.004,.02,.004),(.014,.05,-.003))]
    grid(band,metric(band),cwt,"scarf",ref=lambda p:V((0,.012,p[2])))

# ---------- cuirass ----------
cy=.012; ths=np.linspace(-math.pi,math.pi,SEG+1); zs=np.linspace(.96,1.44,25)
R=np.array([[ray(T_torso,(0,cy),t,z,np.nan) for t in ths[:-1]] for z in zs])
for i in range(len(zs)):                       # fill missed rays from the row below
    bad=np.isnan(R[i])|(R[i]>.235); R[i][bad]=np.nan
    if i and np.isnan(R[i]).any(): R[i]=np.where(np.isnan(R[i]),R[i-1],R[i])
R=np.where(np.isnan(R),.15,R); R=smooth2(R,5)
def Rt(z,t):
    a=np.clip((z-zs[0])/(zs[-1]-zs[0])*(len(zs)-1),0,len(zs)-1.001); i=int(a); fa=a-i; b=((t+math.pi)/(2*math.pi)*SEG)%SEG; j=int(b)%SEG; fb=b-int(b); k=(j+1)%SEG
    return (R[i,j]*(1-fb)+R[i,k]*fb)*(1-fa)+(R[i+1,j]*(1-fb)+R[i+1,k]*fb)*fa
def on_torso(z,t,off): r=Rt(z,t)+off; return V((math.sin(t)*r,cy-math.cos(t)*r,z))
OFF=.020 if HERO else .017
def ztop(t):
    s=abs(math.sin(t)); return 1.405-.085*ss(.55,1.0,s)
tw=sets("pelvis","spine1","spine2","chest")
def torso_w(p,*_): 
    w=near_weights(p,tw); return w
NV=22 if HERO else 12; rows=[];uv=[]
circ=.96
for a in range(NV+1):
    k=a/NV; rows.append([on_torso(1.0+(ztop(t)-1.0)*k,t,OFF+.010*math.sin(k*math.pi)*max(math.cos(t),0)) for t in ths]); uv.append([((t+math.pi)/(2*math.pi)*circ,rows[-1][j].z) for j,t in enumerate(ths)])
grid(rows,uv,torso_w,"plate_main")
edge=.0085 if HERO else .007
tube([p+(p-V((0,cy,p.z))).normalized()*.002 for p in rows[-1][:-1]],edge,"trim",torso_w,8,(1,.75),True,uvs=1)
# Shoulder straps join the front and the back.
for s in(1,-1):
    path=[]
    for k in np.linspace(0,1,15):
        x=s*(.118+.012*math.sin(k*math.pi)); y=-.13+.27*k; h=T_all.ray_cast(V((x,y,1.75)),V((0,0,-1)),.6)
        z=h[0].z if h[0] else 1.42; path.append(V((x,y,max(z,1.36)+.022)))
    f=on_torso(ztop(s*.72)-.02,s*.72,OFF+.012); b=on_torso(ztop(s*2.42)-.02,s*2.42,OFF+.012); path[0]=f; path[-1]=b
    q=np.array(path); 
    for _ in range(3): q[1:-1]=(q[:-2]+2*q[1:-1]+q[2:])/4
    rr=[[V(p)+V((d,0,0))+V((0,0,-abs(d)*.12)) for d in np.linspace(-.032,.032,5)] for p in q]
    if s>0 or True: grid(rr,metric(rr),lambda p,*_:near_weights(p,sets("chest","clav_l","clav_r")),"leather",ref=(0,.012,1.25))
    for d in(-.032,.032): tube([V(p)+V((d,0,.001)) for p in q],.0045,"trim",lambda p:near_weights(p,sets("chest","clav_l","clav_r")),6)
if HERO:
    for s in(1,-1):                            # heart-protecting mirrors
        t=s*.60; c=on_torso(1.285,t,OFF+.012); n=(on_torso(1.285,t,.1)-V((0,cy,1.285))).normalized(); n=(n+V((0,0,.05))).normalized()
        lathe([(.071,-.008),(.074,.004),(.070,.010),(.063,.009),(.060,.004)],c,n,V((0,0,1)),"trim",torso_w,36)
        lathe([(.060,.005),(.050,.012),(.030,.019),(.012,.022),(.0005,.0225)],c,n,V((0,0,1)),"mirror",torso_w,36)
        for q in range(12):
            a=q/12*2*math.pi; u=n.cross(V((0,0,1))).normalized(); w=n.cross(u); lathe([(.0052,0),(.0045,.003),(.0004,.005)],c+n*.010+(u*math.cos(a)+w*math.sin(a))*.067,n,u,"trim",torso_w,8)
    for z,t in((1.36,0),(1.2,0),(1.10,0)): lathe([(.017,0),(.018,.005),(.013,.009),(.0005,.011)],on_torso(z,t,OFF+.008),V((0,-1,.05)),V((0,0,1)),"trim",torso_w,16)
    tube([on_torso(z,0,OFF+.012) for z in np.linspace(1.385,1.04,16)],.007,"cord",torso_w,8)
    for s in(1,-1): tube([on_torso(1.25-.13*k,s*(.45-.45*k),OFF+.012) for k in np.linspace(0,1,12)],.0065,"cord",torso_w,8)
# Belt and buckle.
bw=lambda p,*_:near_weights(p,sets("pelvis","spine1"))
bz=[(1.000,.026),(1.003,.031),(1.030,.034),(1.057,.031),(1.060,.024)]
rows=[[on_torso(z,t,o+(.004 if HERO else 0)) for t in ths] for z,o in bz]; grid(rows,[[((t+math.pi)*.15,z) for t in ths] for z,_ in bz],bw,"leather" if not HERO else "sash")
for z in((1.0,1.06) if HERO else ()): tube([on_torso(z,t,.036) for t in ths[:-1]],.0055,"trim",bw,8,closed=True)
bc=on_torso(1.03,0,.036); lathe([(.040,-.004),(.042,.006),(.034,.012),(.030,.009),(.020,.015),(.0005,.019)] if HERO else [(.026,-.002),(.027,.005),(.018,.009),(.0005,.010)],bc,V((0,-1,0)),V((0,0,1)),"trim",bw,28)
if not HERO:
    for q in range(-5,6):
        if q: lathe([(.008,0),(.007,.004),(.0005,.005)],on_torso(1.03,q*.30,.034),on_torso(1.03,q*.30,.1)-V((0,cy,1.03)),V((0,0,1)),"trim",bw,8)

# ---------- robe and armored skirt ----------
def leg_w(p,*_):
    p=V(p); back=ss(-.02,.10,p.y); k=ss(1.0,.60,p.z)*(.92-.42*back); s=ss(-.085,.085,p.x); w=np.zeros(len(BONES)); w[IDX["ul_l"]]=k*s; w[IDX["ul_r"]]=k*(1-s); w[IDX["pelvis"]]=1-k; return w
hem=.42 if HERO else .44; NR=22 if HERO else 13; US=132 if HERO else 84; tr=np.linspace(-math.pi,math.pi,US+1)
ph=rng.random(6)*6.28
def skirt_r(t,k,extra=0):
    fold=sum(a*math.sin(n*t+q) for a,n,q in((.35,9,ph[0]),(.3,14,ph[1]),(.2,23,ph[2]),(.15,5,ph[3])))
    base=Rt(1.0,t)+.012; tgt=1/math.sqrt((math.sin(t)/.300)**2+(math.cos(t)/.272)**2); e=k**.8
    return base*(1-e)+tgt*e+extra+fold*.034*k**.7*(0 if extra else 1)
rows=[];uv=[]
for a in range(NR+1):
    k=a/NR; z=1.02+(hem-1.02)*k; rows.append([V((math.sin(t)*skirt_r(t,k),cy-math.cos(t)*skirt_r(t,k),z+.012*math.sin(3*t+1)*k)) for t in tr]); uv.append([(t*.25,z) for t in tr])
grid(rows[::-1],uv[::-1],leg_w,"robe")
if not HERO:
    # Cloak: gathered at the shoulders, wide and pleated at the hem. The game's shader moves it.
    def cloak_w(p,*_):
        z=V(p).z; a=ss(1.36,1.05,z); w=np.zeros(len(BONES)); w[IDX["chest"]]=(1-a); w[IDX["spine1"]]=a*.45; w[IDX["pelvis"]]=a*.55; return w
    ct=np.linspace(-1,1,33); rows=[]; NC=13
    for a in range(NC+1):
        k=a/NC; z=1.452-(1.452-.50)*k; row=[]
        for u in ct:
            t=math.pi+u*(1.02+.34*k); base=(.165+.030*k if a<2 else max(Rt(min(max(z,.97),1.43),t)+.050,.17))
            if z<1.02: base=max(base,skirt_r(t,(1.02-z)/(1.02-hem),.050))
            pl=(math.sin(u*17+ph[0])+.55*math.sin(u*29+ph[1])+.3*math.sin(u*9+ph[2])); r=base+.018+.10*k**1.5+pl*(.006+.030*k**.8)
            row.append(V((math.sin(t)*r*(1.02 if a else 1.0),cy-math.cos(t)*r,z+.020*(1-abs(u))*(1-k)-.012*math.sin(u*7)*k)))
        rows.append(row)
    rows=rows[::-1]; grid(rows,metric(rows),cloak_w,"cloak",ref=lambda p:V((0,cy,p[2])))
    tube(rows[-1],.010,"scarf",cloak_w,6)
def panel(t0,t1,z0,z1,ex,m,rowsn,cols):
    rr=[]
    for a in range(rowsn+1):
        k=a/rowsn; z=z0+(z1-z0)*k; kk=(1.02-z)/(1.02-hem); rr.append([V((math.sin(t)*skirt_r(t,kk,ex),cy-math.cos(t)*skirt_r(t,kk,ex),z)) for t in np.linspace(t0,t1,cols+1)])
    rr=rr[::-1]; grid(rr,metric(rr),leg_w,m)
    e=[p for p in rr[0]]; L=[r[0] for r in rr]; Rr=[r[-1] for r in rr]
    tube(L[::-1]+e[1:]+Rr[1:],.0065 if HERO else .005,"trim" if HERO else "leather",leg_w,6)
if HERO:
    for a,b,z in((.10,.92,.60),(-.92,-.10,.60),(.98,2.05,.63),(-2.05,-.98,.63),(2.12,3.10,.64),(-3.10,-2.12,.64)): panel(a,b,1.015,z,.030,"plate_skirt",10,14)
    panel(-.30,.30,1.01,.50,.046,"brocade",12,8)
else:
    for a,b,z in((.06,1.05,.70),(-1.05,-.06,.70),(1.10,2.15,.72),(-2.15,-1.10,.72),(2.2,4.08,.74)): panel(a,b,1.01,z,.028,"plate_skirt",6,8)

# ---------- shoulder guards, bracers, greaves ----------
for s,sg in(("l",1),("r",-1)):
    S=P["ua_"+s];E_=P["la_"+s];H=P["hand_"+s]; d=(E_-S).normalized(); f=V((0,-1,0)); f=(f-d*f.dot(d)).normalized(); o=(d.cross(f))*(1 if (d.cross(f)).z>0 else -1)
    def arm_w(p,s=s,S=S,d=d):
        t=(V(p)-S).dot(d); k=ss(-.09,.05,t); w=np.zeros(len(BONES)); w[IDX["ua_"+s]]=k; w[IDX["clav_"+s]]=1-k; return w
    n=5 if HERO else 4; LEN=.21 if HERO else .18; A=2.05 if HERO else 1.8
    for q in range(n):
        t0=-.075+q*LEN/n; h=LEN/n*1.42; r0=.084+.0035*q-(.022 if q==0 else 0); rr=[]
        for a in range(5):
            k=a/4; rad=r0+.012*k+(.022*math.sin(k*1.57) if q==0 else 0)
            rr.append([S+d*(t0+h*k)+(o*math.cos(x)*(1.0)+f*math.sin(x)*1.04)*rad for x in np.linspace(-A,A,(29 if HERO else 15))])
        fl=sg<0
        grid(rr[::-1] ,metric(rr[::-1]),lambda p,*_:arm_w(p),"steel" if q==0 else "plate_arm",ref=lambda p,S=S,d=d:S+d*(V(p)-S).dot(d))
        tube(rr[-1],.0062 if HERO else .0045,"trim" if HERO else "leather",arm_w,6)
    if HERO:
        for x in(-.75,0,.75): lathe([(.013,0),(.013,.004),(.008,.008),(.0005,.009)],S+d*(-.03)+(o*math.cos(x)+f*math.sin(x))*.092,o*math.cos(x)+f*math.sin(x),d,"trim",arm_w,12)
    # Tubes that follow a limb: radius comes from rays toward the bone axis.
    def limb(A_,B_,t0,t1,off,m,w,arc=math.pi,nv=8,nu=(28 if HERO else 14),ridge=0.,trim=True):
        ax=(B_-A_).normalized(); ff=V((0,-1,0)); ff=(ff-ax*ff.dot(ax)).normalized(); oo=ax.cross(ff); rr=[]; L=(B_-A_).length
        for a in range(nv+1):
            c=A_+ax*L*(t0+(t1-t0)*a/nv); row=[]
            for x in np.linspace(-arc,arc,nu+1):
                dd=ff*math.cos(x)+oo*math.sin(x); h=T_all.ray_cast(c+dd*.13,-dd,.13); r=(h[0]-c).length if h[0] else .045; row.append(r)
            rr.append(row)
        rr=smooth2(np.array(rr),3,arc>3.1); pts=[]
        for a in range(nv+1):
            c=A_+ax*L*(t0+(t1-t0)*a/nv); pts.append([c+(ff*math.cos(x)+oo*math.sin(x))*(rr[a][b]+off+ridge*max(0,1-abs(x)*2.2)) for b,x in enumerate(np.linspace(-arc,arc,nu+1))])
        grid(pts[::-1],metric(pts[::-1]),lambda p,*_:w(p),m,ref=lambda p:A_+ax*(V(p)-A_).dot(ax))
        if trim:
            for e in(pts[0],pts[-1]): tube(e if arc<3.1 else e[:-1],.0045,trim if isinstance(trim,str) else "trim",w,6,closed=arc>3.1)
    law=lambda p,s=s:one("la_"+s)
    limb(E_,H,.22,.93,.019,"steel" if HERO else "leather",law,ridge=.006 if HERO else 0,trim="trim" if HERO else "leather")
    if HERO: limb(E_,H,.40,.72,.0235,"plate_arm",law,arc=1.25,nu=14)
    K=P["ll_"+s];F=P["foot_"+s]; llw=lambda p,s=s:one("ll_"+s)
    limb(K,F,.16,1.02,.014,"boot2",llw,trim=False,nv=8)
    limb(K,F,.08,.86,.024,"steel" if HERO else "plate_arm",llw,arc=1.45,ridge=.010 if HERO else .004,nu=16 if HERO else 9)
    if HERO:
        kc=K+V((0,-.068,.012)); lathe([(.058,-.012),(.056,.004),(.040,.020),(.016,.029),(.0005,.031)],kc,V((0,-1,.12)),V((0,0,1)),"steel",llw,24); lathe([(.060,-.012),(.062,-.004),(.057,.004)],kc,V((0,-1,.12)),V((0,0,1)),"trim",llw,24); lathe([(.016,.028),(.012,.036),(.0005,.040)],kc,V((0,-1,.12)),V((0,0,1)),"trim",llw,12)

# ---------- neck cloth ----------
nw=lambda p,*_:near_weights(p,sets("chest","neck"))
rows=[];nt=np.linspace(-math.pi,math.pi,(56 if HERO else 28)+1)
for a,(z,o) in enumerate([(1.452,.016),(1.462,.034),(1.482,.041),(1.500,.036),(1.506,.026),(1.512,.036),(1.527,.036),(1.538,.024),(1.536,.012)]):
    rows.append([on_up(min(z,1.533),t,o*(1+.22*math.sin(5*t+a*.8)+.14*math.sin(11*t-a)))+V((0,0,z-min(z,1.533)-.030*max(math.cos(t),0)+.004*math.sin(7*t+a))) for t in nt])
grid(rows,[[(t*.1,r_[0].z) for t in nt] for r_ in rows],nw,"scarf",ref=lambda p:V((0,.012,p[2])))

# ---------- head ----------
hw=lambda p,*_:one("head"); hc=(0,-.018)
def Rh(z,t):
    h=ray(T_head,hc,t,z,.08); return h
if HERO:
    # Forehead band, topknot, and silver-gold crown. The cloth tails are simulated in the game.
    tt=np.linspace(-math.pi,math.pi,49); zb=lambda t:1.752+.012*(-math.cos(t))
    Rb=np.array([[Rh(zb(t),t) for t in tt[:-1]]]); Rb=smooth2(np.repeat(Rb,3,0),1)[1]
    bp=lambda t,o,dz:V((hc[0]+math.sin(t)*(np.interp(t,tt[:-1],Rb,period=2*math.pi)+o),hc[1]-math.cos(t)*(np.interp(t,tt[:-1],Rb,period=2*math.pi)+o),zb(t)+dz))
    rows=[[bp(t,o,dz) for t in tt] for o,dz in((.002,-.013),(.006,-.011),(.0075,0),(.006,.011),(.002,.013))]; grid(rows,[[(t*.1,r[0].z) for t in tt] for r in rows],hw,"sash")
    lathe([(.0165,0),(.017,.003),(.012,.006),(.0005,.008)],bp(0,.006,0),V((0,-1,.12)),V((0,0,1)),"trim",hw,20)
    top=T_head.ray_cast(V((0,.035,2.1)),V((0,0,-1)),.6)[0]; top=top if top else V((0,.035,1.80)); ax=V((0,.42,1)).normalized()
    lathe([(.030,-.012),(.026,.004),(.030,.018),(.034,.034),(.031,.052),(.020,.066),(.0005,.071)],top,ax,V((1,0,0)),"hair_solid",hw,28)
    lathe([(.033,.002),(.0345,.006),(.036,.018),(.037,.030),(.0385,.034),(.036,.036)],top,ax,V((1,0,0)),"trim",hw,32)
    for q in range(7):
        a=(q-3)/3*1.1-math.pi/2; u=V((math.cos(a),math.sin(a),0)); u=(u-ax*u.dot(ax)).normalized(); b=top+ax*.034+u*.036; hgt=.034-.006*abs(q-3); tube([b,b+ax*hgt*.5+u*.004,b+ax*hgt+u*.001],[.0062,.0045,.0006],"trim",hw,6,(1,.6))
    tube([top+ax*.024+V((-.075,0,0)),top+ax*.024+V((.075,0,0))],[.0028,.0028],"trim",hw,8); 
    for s in(1,-1): lathe([(.0005,-.006),(.006,0),(.0005,.007)],top+ax*.024+V((s*.076,0,0)),V((s,0,0)),V((0,0,1)),"trim",hw,10)
else:
    zz=[1.700,1.715,1.735,1.760,1.785,1.808,1.828,1.846,1.858,1.864]; tt=np.linspace(-math.pi,math.pi,33); rows=[]
    rb=np.array([[max(Rh(1.715,t),.082) for t in tt[:-1]]]); rb=smooth2(np.repeat(rb,3,0),4)[1]; rb=np.append(rb,rb[0])
    for a,z in enumerate(zz):
        k=(z-zz[0])/(zz[-1]-zz[0]); sc=math.sqrt(max(1-k**2.3,0)); rows.append([V((hc[0]+math.sin(t)*(rb[j]+.017+.0022*(j%4==0))*sc,hc[1]-math.cos(t)*(rb[j]+.017+.0022*(j%4==0))*sc,z)) for j,t in enumerate(tt)])
    grid(rows,[[(t*.11,r[0].z) for t in tt] for r in rows],hw,"steel")
    ring=lambda z,o:[V((hc[0]+math.sin(t)*(rb[j]+o),hc[1]-math.cos(t)*(rb[j]+o),z)) for j,t in enumerate(tt)]
    band=[ring(1.698,.017),ring(1.700,.022),ring(1.722,.022),ring(1.726,.017)]; grid(band,[[(t*.11,r[0].z) for t in tt] for r in band],hw,"trim")
    # Peak above the eyes, and a curtain of plates around the neck.
    pk=[[V((hc[0]+math.sin(t)*(np.interp(t,tt,rb)+.018+e),hc[1]-math.cos(t)*(np.interp(t,tt,rb)+.018+e*1.3),1.704-e*.45)) for t in np.linspace(-.85,.85,13)] for e in(0,.012,.024)]; grid(pk[::-1],metric(pk[::-1]),hw,"steel")
    cur=[]
    for a in range(7):
        k=a/6; z=1.708-.205*k; cur.append([V((hc[0]+math.sin(t)*(np.interp(t,tt,rb,period=2*math.pi)+.016+.052*k**1.3),hc[1]+.010*k-math.cos(t)*(np.interp(t,tt,rb,period=2*math.pi)+.016+.045*k**1.3),z)) for t in np.linspace(.86,2*math.pi-.86,25)])
    cw=lambda p,*_:(lambda k:one("head")*(1-k)+one("neck")*k)(.35*ss(1.62,1.50,V(p).z)); cur=cur[::-1]; grid(cur,metric(cur),cw,"plate_arm")
    tube([r[0] for r in cur],.004,"leather",cw,6); tube([r[-1] for r in cur],.004,"leather",cw,6); tube(cur[0],.0045,"leather",cw,6)
    lathe([(.017,-.004),(.015,.006),(.008,.012),(.0065,.034),(.009,.038),(.0005,.042)],V((hc[0],hc[1],1.862)),V((0,0,1)),V((1,0,0)),"trim",hw,14)
    for q in range(26):                                   # horsehair tuft
        a=rng.random()*6.28; r=rng.uniform(.3,1); u=V((math.cos(a),math.sin(a),0)); b=V((hc[0],hc[1],1.897)); L=rng.uniform(.07,.115)
        tube([b+u*.004,b+u*.022*r+V((0,0,.022)),b+u*.045*r+V((0,.012,.010)),b+u*.058*r+V((0,.024,-L*.6)),b+u*.056*r+V((0,.030,-L))],[.004,.0055,.0055,.004,.0008],"plume",hw,4)
if not HERO:
    # Spear along the grip axis of the right hand.
    R_,o_=REST["hand_r"]; toB=lambda q:V((q[0],-q[2],q[1])); D=(toB(R_[:,2])).normalized(); g0=toB(o_-R_[:,1]*.088+R_[:,0]*.022); rw=lambda p,*_:one("hand_r")
    path=[g0+D*t for t in np.linspace(-.95,1.05,9)]; tube(path,.0145,"wood",rw,8); up=D.orthogonal().normalized(); h0=g0+D*1.05
    lathe([(.0175,-.05),(.0185,.03),(.014,.07),(.011,.085)],h0,D,up,"trim",rw,10)
    sd=D.cross(up); blade=[(.0,.010,.006),(.03,.013,.006),(.07,.030,.0055),(.12,.026,.005),(.20,.014,.004),(.265,.0006,.0006)]; rr=[]
    for t,w_,th in blade: c=h0+D*(.085+t); rr.append([c+up*w_,c+sd*th,c-up*w_,c-sd*th,c+up*w_])
    grid(rr,[[(j*.02,.1*i) for j in range(5)] for i in range(len(rr))],rw,"blade")
    for q in range(30):
        a=rng.random()*6.28; u=(up*math.cos(a)+sd*math.sin(a)); L=rng.uniform(.10,.16); b=h0+D*.055; dn=V((0,0,-1)); tube([b+u*.015,b+u*.034-D*.02,b+u*.036-D*.06+dn*.02,b+u*.030-D*L*.7+dn*.05],[.003,.0045,.004,.0007],"plume",rw,4)
json.dump({"n":len(VS)},open(OUT+"/dbg.json","w"))

# ---------- mesh, ambient occlusion, export ----------
def make_mesh(name):
    m=bpy.data.meshes.new(name); m.from_pydata(VS,[],FS); u1=m.uv_layers.new(name="a"); u2=m.uv_layers.new(name="b"); k=0
    for p,a,b in zip(m.polygons,UV1,UV2):
        for l,x,y in zip(p.loop_indices,a,b): u1.data[l].uv=x; u2.data[l].uv=y
    m.polygons.foreach_set("material_index",MT); [m.materials.append(bpy.data.materials.new(n)) for n in MATS]
    ob=bpy.data.objects.new(name,m); bpy.context.collection.objects.link(ob); ob["w"]=0; return ob
for o in(body,arm): o.hide_render=True
for o in bpy.data.objects: o.select_set(False)
def groups_of(ob):
    Wm=np.array(WS)
    for i,b in enumerate(BONES):
        vg=ob.vertex_groups.new(name=b[0])
        for v in np.nonzero(Wm[:,i]>1e-4)[0]: vg.add([int(v)],float(Wm[v,i]),"REPLACE")
def bake(ob):
    for o in bpy.data.objects: o.select_set(False); o.hide_render=True
    ob.hide_render=False
    bpy.context.view_layer.objects.active=ob; ob.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(48)) if hasattr(bpy.ops.object,"shade_smooth_by_angle") else bpy.ops.object.shade_smooth()
    sc=bpy.context.scene; sc.render.engine="CYCLES"; sc.cycles.samples=48; sc.cycles.device="CPU"; sc.world=bpy.data.worlds.new("w"); sc.world.light_settings.distance=.35
    ob.data.color_attributes.new("ao","FLOAT_COLOR","POINT"); ob.data.color_attributes.active_color_index=0
    sc.render.bake.target="VERTEX_COLORS"; bpy.ops.object.bake(type="AO")
ob=make_mesh(KIND); groups_of(ob); bake(ob)
def export(ob,path):
    m=ob.data; m.calc_loop_triangles(); nl=len(m.loops); vi=np.zeros(nl,int); m.loops.foreach_get("vertex_index",vi)
    co=np.zeros(len(m.vertices)*3); m.vertices.foreach_get("co",co); co=co.reshape(-1,3); cn=np.zeros(nl*3); m.corner_normals.foreach_get("vector",cn); cn=cn.reshape(-1,3)
    a=np.zeros(nl*2); m.uv_layers[0].data.foreach_get("uv",a); b=np.zeros(nl*2); m.uv_layers[1].data.foreach_get("uv",b); a=a.reshape(-1,2); b=b.reshape(-1,2)
    ao=np.zeros(len(m.vertices)*4); m.color_attributes[0].data.foreach_get("color",ao); ao=ao.reshape(-1,4)[:,0]
    w=np.zeros((len(m.vertices),len(BONES)))
    gi={q.index:IDX[q.name] for q in ob.vertex_groups}
    for v in m.vertices:
        for q in v.groups: w[v.index,gi[q.group]]=q.weight
    top=np.argsort(-w,1)[:,:4]; tw_=np.take_along_axis(w,top,1); tw_/=np.maximum(tw_.sum(1,keepdims=True),1e-9)
    tri=np.array([t.loops for t in m.loop_triangles]); tm=np.array([t.material_index for t in m.loop_triangles]); buf=bytearray(); surf=[]
    for k,n in enumerate(MATS):
        T=tri[tm==k]
        if not len(T): continue
        L=T.ravel(); rec=np.concatenate([co[vi[L]][:,[0,2,1]]*[1,1,-1],cn[L][:,[0,2,1]]*[1,1,-1],np.stack([a[L][:,0],1-a[L][:,1]],1),np.stack([b[L][:,0],-b[L][:,1]],1),ao[vi[L]][:,None],top[vi[L]],tw_[vi[L]]],1).astype(np.float32)
        q,inv=np.unique(np.round(rec,5),axis=0,return_inverse=True); inv=inv.ravel().reshape(-1,3)[:,::-1]       # Godot uses clockwise front faces
        surf.append({"mat":n,"verts":len(q),"tris":len(T),"off":len(buf)}); buf+=q.astype("<f4").tobytes()+inv.astype("<i4").tobytes()
    open(path+".bin","wb").write(buf)
    bones=[{"name":n,"parent":IDX[p] if p else -1,"basis":REST[n][0].T.ravel().tolist(),"pos":REST[n][1].tolist()} for n,p,_ in BONES]
    json.dump({"stride":19,"surfaces":surf,"bones":bones},open(path+".json","w")); print("EXPORT",os.path.basename(path),"tris",sum(s["tris"] for s in surf),[(s["mat"],s["tris"]) for s in surf])
export(ob,f"{OUT}/{KIND}")
if not HERO:
    for tag,ratio in(("mid",.34),("far",.10)):
        o2=ob.copy(); o2.data=ob.data.copy(); bpy.context.collection.objects.link(o2); md=o2.modifiers.new("d","DECIMATE"); md.ratio=ratio; md.use_collapse_triangulate=True
        dg=bpy.context.evaluated_depsgraph_get(); m2=bpy.data.meshes.new_from_object(o2.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg); o3=bpy.data.objects.new(tag,m2); bpy.context.collection.objects.link(o3)
        for q in ob.vertex_groups:
            if q.name not in o3.vertex_groups: o3.vertex_groups.new(name=q.name)
        export(o3,f"{OUT}/{KIND}_{tag}")

if HERO:
    # The jian: a straight two-edged sword. Origin at the grip, blade along Godot +Z (Blender -Y).
    for q in(VS,FS,WS,UV1,UV2,MT,MATS): q.clear()
    rw=lambda p,*_:one("hand_r"); F=V((0,-1,0)); X=V((1,0,0)); Z=V((0,0,1))
    lathe([(.0135,-.105),(.0145,-.06),(.0132,-.02),(.0145,.03),(.0135,.075)],V((0,0,0)),F,X,"cord",rw,14,sx=.8)
    for y in np.linspace(-.10,.07,18): tube([F*y+(X*math.cos(q)*.8+Z*math.sin(q))*.0150 for q in np.linspace(0,2*math.pi,13)[:-1]],.0022,"cord",rw,5,closed=True)
    lathe([(.0005,-.150),(.016,-.146),(.024,-.132),(.021,-.118),(.014,-.108),(.0150,-.100)],V((0,0,0)),F,X,"trim",rw,20,sx=.62)
    lathe([(.015,.072),(.018,.078),(.015,.084)],V((0,0,0)),F,X,"trim",rw,20,sx=.8)
    # Guard: swept wings with a boss.
    gr=[]
    for k in np.linspace(-1,1,17):
        w_=.011*(1-abs(k)**3*.55)+.004; y=.094+.026*abs(k)**2.2; c_=Z*(k*.062)+F*y; gr.append([c_+F*w_*math.cos(q)+X*.0095*(1-.35*abs(k))*math.sin(q) for q in np.linspace(0,2*math.pi,13)])
    grid(gr,metric(gr),rw,"trim",ref=lambda p:Z*p[2]+F*(.094+.026*abs(p[2]/.062)**2.2))
    lathe([(.024,.080),(.026,.094),(.022,.108),(.012,.114)],V((0,0,0)),F,X,"trim",rw,20,sx=.5)
    L=.96; rr=[]
    for k in np.linspace(0,1,40):
        y=.105+L*k; tip=1-ss(.93,1.0,k)**1.4; w_=(.0215-.0055*k)*max(tip,.02); th=(.0044-.0016*k)*max(tip,.05); fu=.45 if k<.70 else .45*(1-ss(.70,.76,k))
        # Diamond section with a shallow fuller.
        rr.append([F*y+Z*(w_*a)+X*(th*b) for a,b in((1,0),(.62,.62),(.22,1-.0*fu),(0,1-fu),(-.22,1),(-.62,.62),(-1,0),(-.62,-.62),(-.22,-1),(0,-1+fu),(.22,-1),(.62,-.62),(1,0))])
    grid(rr,[[(j*.006,.105+L*i/39) for j in range(13)] for i in range(40)],rw,"blade",ref=lambda p:F*(-p[1]))
    sw=make_mesh("sword"); groups_of(sw); bake(sw); export(sw,f"{OUT}/sword")
