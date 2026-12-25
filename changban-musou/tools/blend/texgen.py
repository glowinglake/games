"""Makes tileable armor maps with numpy. Run in Blender: --python texgen.py -- <out folder>"""
import bpy,sys,os
import numpy as np
OUT=sys.argv[sys.argv.index("--")+1]; os.makedirs(OUT,exist_ok=True)
N=2048
rng=np.random.default_rng(4)
def fbm(n,octs,base,seed,gain=.55):
    r=np.random.default_rng(seed); out=np.zeros((n,n)); a=1.; tot=0
    for o in range(octs):
        k=base*2**o
        if k>n//2: break
        g=r.random((k,k)); x=np.arange(n)*k/n; i=x.astype(int); f=x-i; f=f*f*(3-2*f); j=(i+1)%k
        A=g[np.ix_(i,i)];B=g[np.ix_(i,j)];C=g[np.ix_(j,i)];D=g[np.ix_(j,j)]
        fx=f[None,:];fy=f[:,None]
        out+=a*((A*(1-fx)+B*fx)*(1-fy)+(C*(1-fx)+D*fx)*fy); tot+=a; a*=gain
    return out/tot
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def blur(h,k):
    for _ in range(k): h=(h+np.roll(h,1,0)+np.roll(h,-1,0)+np.roll(h,1,1)+np.roll(h,-1,1))/5
    return h
def normal(h,sx,sy):
    dx=(np.roll(h,-1,1)-np.roll(h,1,1))*sx; dy=(np.roll(h,-1,0)-np.roll(h,1,0))*sy
    n=np.stack([-dx,-dy,np.ones_like(h)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True); return n*.5+.5
def save(name,rgb,alpha=None):
    h,w=rgb.shape[:2]; im=bpy.data.images.new(name,w,h,alpha=alpha is not None)
    im.colorspace_settings.name="Non-Color"
    px=np.ones((h,w,4),np.float32); px[...,:3]=np.clip(rgb,0,1)
    if alpha is not None: px[...,3]=np.clip(alpha,0,1)
    im.pixels.foreach_set(px[::1].ravel()); im.filepath_raw=os.path.join(OUT,name+".png"); im.file_format="PNG"; im.save()
    print("saved",name)
yy,xx=np.mgrid[0:N,0:N]/N          # row 0 is the bottom of the image (Blender order), so y points up
fine=fbm(N,7,16,1); big=fbm(N,6,4,2); scratch=np.roll(fbm(N,4,256,9),3,0)

def plates(cols,rows,kind):
    """Rows overlap: an upper row hangs over the row below it."""
    H=np.full((N,N),-1.); idx=np.zeros((N,N)); U=np.zeros((N,N)); V=np.zeros((N,N))
    for layer in range(-1,2):
        r=np.floor(yy*rows)+layer; off=(r%2)*.5 if kind=="scale" else (r%2)*0
        cx=xx*cols-off; c=np.floor(cx); u=cx-c-.5            # -.5 .. .5
        v=yy*rows-r                                          # 0 bottom edge .. 1 top edge of its cell
        ext=.42 if kind=="scale" else .30
        v2=v+ext                                             # plate hangs below its cell by ext
        L=1+ext
        if kind=="scale":
            d=np.where(v2<.55,np.hypot(u/.5,(v2-.55)/.55)-1,np.abs(u)/.5-1)
        else:
            q=np.maximum(np.abs(u)/.485,0); rad=.22
            bx=np.maximum(np.abs(u)-(.485-rad),0); by=np.maximum((rad*.7)-v2,0)
            d=np.maximum(np.hypot(bx/rad,by/(rad*.7))-1, np.abs(u)/.485-1)
        inside=(d<0)&(v2>0)&(v2<L)
        dome=1-np.clip(1+d,0,1)**6                           # flat face and rounded edge
        crown=.25*(1-(u/.5)**2) if kind=="scale" else .16*(1-(u/.5)**2)
        h=1.1-(v2/L)*.85+dome*.22+crown                      # bottom edge stands out most
        rr=(r%rows); key=rr*977+(c%cols)*131
        t=inside&(h>H)
        H=np.where(t,h,H); idx=np.where(t,key,idx); U=np.where(t,u,U); V=np.where(t,v2,V)
    gap=H<0; H=np.where(gap,.05,H)
    return H,idx,U,V,gap
def make(name,cols,rows,kind,cords):
    H,idx,U,V,gap=plates(cols,rows,kind)
    rnd=np.random.default_rng(8).random(200000)[(idx.astype(int))%200000]
    cord=np.zeros((N,N))
    if cords:
        for u0 in(-.2,.2):                                    # two vertical laces on each plate
            for v0 in(.50,.78):
                d=np.maximum(np.abs(U-u0)/.055,np.abs(V-v0)/.10); m=1-ss(.7,1,d); cord=np.maximum(cord,m*(~gap))
        d=np.maximum(np.abs(V-.40)/.028,0); cord=np.maximum(cord,(1-ss(.6,1,d))*(~gap)*(.75+.25*np.sin(U*60)))
    else:
        d=np.hypot(U/.075*1.,(V-.95)/.06); cord=np.maximum(cord,(1-ss(.6,1,d))*(~gap)*0)
    dents=(fine-.5)*.10+(big-.5)*.10
    h=H+rnd*.10+dents*.55+cord*.16
    h=blur(h,2)
    ref=blur(h,60); cav=np.clip((ref-h)*2.2,0,1)              # low places
    edge=np.clip((h-ref)*2.2,0,1)                             # raised edges
    ao=np.clip(1-cav*.95,.12,1)*np.where(gap,.35,1)
    wear=ss(.18,.55,edge*(.55+fine*.9))
    grime=np.clip(cav*1.1+ss(.52,.75,big)*.45,0,1)*(1-wear*.8)
    rust=ss(.56,.72,fbm(N,7,8,21))*(.35+cav)*(1-wear)
    base=.42+rnd*.16+(fine-.5)*.22+wear*.38-grime*.24
    col=np.stack([base,base*(1-.02),base*(1-.03)],-1)
    col=col*(1-rust[...,None]*.75)+np.array([.30,.15,.075])*rust[...,None]*.75
    rough=np.clip(.40+(fine-.5)*.30+grime*.36+rust*.35-wear*.17+rnd*.07,.12,1)
    metal=np.clip(1-rust*.75-grime*.25,0,1)
    col=np.where(cord[...,None]>.5,np.array([.62,.62,.62])*(.75+.5*fine[...,None]),col)
    rough=np.where(cord>.5,.88,rough); metal=np.where(cord>.5,0,metal)
    save(name+"_col",col,cord); save(name+"_nrm",normal(h,N/cols*.028,N/rows*.028*rows/cols)); save(name+"_orm",np.stack([ao,rough,metal],-1))
make("lamellar",8,5,"lamellar",True)
make("scale",10,12,"scale",False)

# Cloud-scroll trim (yunwen): spirals with tails, for gold borders and bronze parts.
def spiral(cx,cy,s,flip,turns=2.1):
    best=np.full((N,N),9.)
    for ox in(-1,0,1):
        for oy in(-1,0,1):
            dx=(xx-cx+ox)/s*flip; dy=(yy-cy+oy)/s; r=np.hypot(dx,dy); a=np.arctan2(dy,dx)/(2*np.pi)
            k=np.round(r*turns-a); rr=(k+a)/turns; ok=(rr>.02)&(rr<1.02)
            best=np.minimum(best,np.where(ok,np.abs(r-rr),9.))
    return best*s
d=np.full((N,N),9.)
for i in range(4):
    for j in range(4):
        f=1 if (i+j)%2 else -1; d=np.minimum(d,spiral((i+.5)/4,(j+.5)/4,.115,f))
        d=np.minimum(d,spiral((i+.98)/4,(j+.02)/4,.055,-f,1.4))
line=1-ss(.006,.012,d); h=line*.6+(fine-.5)*.10+ss(.02,.0,d)*.1
h=blur(h,2); ref=blur(h,40); cav=np.clip((ref-h)*3,0,1); wear=ss(.1,.5,(h-ref)*2*(.5+fine))
base=.60+(fine-.5)*.2+wear*.3-cav*.42; grime=np.clip(cav+ss(.55,.8,big)*.35,0,1)
save("trim_col",np.stack([base]*3,-1)); save("trim_nrm",normal(h,34,34)); save("trim_orm",np.stack([1-cav*.8,np.clip(.33+grime*.4-wear*.12+(fine-.5)*.2,.1,1),1-grime*.25],-1))

# Hammered steel with scratches, for helmets, blades, and greaves.
r=np.random.default_rng(3); h=np.zeros((N,N))
for k in range(900):
    cx,cy,s=r.random(),r.random(),r.uniform(.012,.03)
    dx=(xx-cx+.5)%1-.5; dy=(yy-cy+.5)%1-.5
    if k%1==0:
        q=(dx*dx+dy*dy)/s**2; h-=np.exp(-q)*.12
h+=(fine-.5)*.10; sc=np.zeros((N,N))
for k in range(260):
    cx,cy,a,l=r.random(),r.random(),r.random()*np.pi,r.uniform(.03,.16)
    dx=(xx-cx+.5)%1-.5; dy=(yy-cy+.5)%1-.5; p=dx*np.cos(a)+dy*np.sin(a); q=-dx*np.sin(a)+dy*np.cos(a)
    sc=np.maximum(sc,(1-ss(.0004,.0011,np.abs(q)))*(1-ss(.6,1,np.abs(p)/l*2))*r.uniform(.3,1))
h=blur(h,1)-sc*.05; ref=blur(h,50); cav=np.clip((ref-h)*3,0,1); rust=ss(.58,.74,fbm(N,7,8,31))
base=.55+(fine-.5)*.18-cav*.2+sc*.25; col=np.stack([base,base*.985,base*.975],-1)*(1-rust[...,None]*.6)+np.array([.27,.14,.07])*rust[...,None]*.6
save("steel_col",col); save("steel_nrm",normal(h,30,30)); save("steel_orm",np.stack([1-cav*.5,np.clip(.36+(fine-.5)*.35+cav*.2+rust*.4-sc*.1,.1,1),1-rust*.7],-1))
