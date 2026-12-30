"""Atlas de rameaux de sapin rendu (ortho) depuis la vraie géométrie d'aiguilles Poly Haven -> assets/tex/leaf_sapin_{c,n}.webp + raw/conif/atlas.json"""
import sys,os,json,math;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy,numpy as np
from mathutils import Matrix,Vector,Euler
from conif_lib import *
import conif_rend as R,meshio
BL=RAW+'blend/fir_sapling_medium.blend';SC=.14;TW=['twigs_a','twigs_b','twigs_c','twigs_tips_a','twigs_tips_b','twigs_tips_c','twigs_tips_d'];LEN=dict(twigs_a=.30,twigs_b=.21,twigs_c=.30,twigs_tips_a=.072,twigs_tips_b=.115,twigs_tips_c=.104,twigs_tips_d=.26)
NPZ=RAW+'twigs.npz'
def extract():
    bpy.ops.wm.open_mainfile(filepath=BL,use_scripts=False);dg=bpy.context.evaluated_depsgraph_get();D={}
    for t in TW:
        o=bpy.data.objects['fir_sapling_medium_'+t+'_LOD0'];m=o.evaluated_get(dg).to_mesh();m.calc_loop_triangles();P=np.empty(len(m.vertices)*3,'f4');m.vertices.foreach_get('co',P)
        L=np.empty(len(m.loop_triangles)*3,'i4');m.loop_triangles.foreach_get('loops',L);V=np.empty(len(m.loop_triangles)*3,'i4');m.loop_triangles.foreach_get('vertices',V);u=np.empty(len(m.loops)*2,'f4');m.uv_layers[0].data.foreach_get('uv',u)
        N=np.empty(len(m.loops)*3,'f4');m.corner_normals.foreach_get('vector',N);D[t+'_p']=P.reshape(-1,3)[V]*SC;D[t+'_u']=u.reshape(-1,2)[L];D[t+'_n']=N.reshape(-1,3)[L]
    np.savez(NPZ,**D)
def loadtw(mats):
    Z=np.load(NPZ);o={}
    for t in TW:
        P=Z[t+'_p'];me=bpy.data.meshes.new('n_'+t);n=len(P);me.vertices.add(n);me.vertices.foreach_set('co',P.ravel());me.loops.add(n);me.loops.foreach_set('vertex_index',np.arange(n,dtype='i4'));me.polygons.add(n//3);me.polygons.foreach_set('loop_start',np.arange(0,n,3,dtype='i4'))
        me.uv_layers.new(name='UVMap').data.foreach_set('uv',Z[t+'_u'].ravel());me.update(calc_edges=True);me.normals_split_custom_set(Z[t+'_n'].tolist());me.materials.append(mats[0]);o[t]=me
    return o
def inst(me,M,j=0.,dbl=True):
    # le scan est clairsemé : seconde nappe d'aiguilles tournée autour de l'axe du rameau
    if dbl and not me.name.startswith('t'): inst(me,M@Matrix.Rotation(math.pi+.35,4,'Y')@Matrix.Diagonal((.93,.97,.8,1)),j,False)
    o=bpy.data.objects.new('i',me);o.matrix_world=M;o.color=(j,j,j,1);bpy.context.scene.collection.objects.link(o)
def tube(pts,rad,mat,k=7):
    pts=np.asarray(pts,'f8');n=len(pts);T=norm(np.gradient(pts,axis=0));up=np.array([0,0,1.]);X=norm(np.cross(T,up)+1e-6);Y=np.cross(X,T);a=np.linspace(0,2*np.pi,k,endpoint=False)
    V=(pts[:,None]+(X[:,None]*np.cos(a)[None,:,None]+Y[:,None]*np.sin(a)[None,:,None])*np.asarray(rad)[:,None,None]).reshape(-1,3);F=[(i*k+j,i*k+(j+1)%k,(i+1)*k+(j+1)%k,(i+1)*k+j) for i in range(n-1) for j in range(k)]
    me=bpy.data.meshes.new('t');me.from_pydata(V.tolist(),[],F);me.polygons.foreach_set('use_smooth',[True]*len(F));me.materials.append(mat);o=bpy.data.objects.new('t',me);bpy.context.scene.collection.objects.link(o);return o
def basis(o,d,up,roll=0.):
    y=Vector(d).normalized();x=y.cross(Vector(up)).normalized();z=x.cross(y);M=Matrix((x,y,z)).transposed().to_4x4();return Matrix.Translation(o)@M@Matrix.Rotation(roll,4,'Y')
def spray(tw,mat,M0,L,rg,sag=.1,dens=1.,wood=.0032,wide=1.,twigdroop=0.):
    """rameau plat : axe +Y local de M0, longueur L"""
    n=24;s=np.linspace(0,1,n);bx=rg.uniform(-.05,.05);pts=np.stack([bx*L*np.sin(s*3),s*L,-sag*L*s**2+.02*L*np.sin(s*5+rg.uniform(0,6))],1)
    W=np.array([M0@Vector(p) for p in pts]);tube(W,wood*(1-.75*s)+.0006,mat)
    R3=np.array(M0.to_3x3());d=.052/dens;y=.10*L;side=1
    def at(t): i=min(int(t*(n-1)),n-2);f=t*(n-1)-i;return pts[i]*(1-f)+pts[i+1]*f,norm(pts[i+1]-pts[i])
    while y<L*.93:
        t=y/L;p,dr=at(t)
        for sd in (1,-1):
            if rg.random()<.06: continue
            lw=wide*L*.46*min(1,t/.22+.35)*(1-t)**.62*rg.uniform(.75,1.15)
            c=sorted(TW,key=lambda k:abs(LEN[k]-lw)+rg.uniform(0,.03))[0];sc=np.clip(lw/LEN[c],.78,1.28);a=math.radians(rg.uniform(46,62)-14*t)
            v=np.array([sd*math.sin(a),math.cos(a),dr[2]*.6+rg.uniform(-.16,.12)-twigdroop*(1-t)]);inst(tw[c],M0@basis(p+np.array([0,rg.uniform(-.01,.01),0]),v,(rg.uniform(-.25,.25),0,1),rg.uniform(-.35,.35))@Matrix.Scale(sc,4),rg.random())
        y+=d*rg.uniform(.8,1.2)
    p,dr=at(.86);inst(tw['twigs_tips_d' if L>.5 else 'twigs_b'],M0@basis(p,dr,(0,0,1))@Matrix.Scale(.8,4),rg.random())
    # petites pousses le long de l'axe
    for t in np.arange(.12,.9,.045/L*1.3):
        p,dr=at(t);an=rg.uniform(0,6.28);v=dr*.9+np.array([math.cos(an),0,abs(math.sin(an))])*.8;inst(tw[rg.choice(['twigs_tips_a','twigs_tips_c'])],M0@basis(p,v,(0,1,0) if abs(v[1])<.5 else (0,0,1),an)@Matrix.Scale(rg.uniform(.6,.95),4),rg.random())
def deadtwig(mat,mat2,L,rg):
    """rameau mort de sapin : ramifications opposées très fines, brindilles cassées, lichens en croûte et barbes d'usnée"""
    def rec(p,d,l,r,lv):
        n=max(4,int(l/.022));P=[p];dd=np.array(d,'f8');bow=rg.uniform(-.5,.5)*(lv>0)
        for i in range(n): dd=norm(dd*(1-.10)+.10*norm(np.array(d)+np.array([d[1],-d[0],0])*bow*i/n)+rg.normal(0,.10 if lv else .055,3)*np.array([1,1,.5]));P.append(P[-1]+dd*l/n)
        P=np.array(P);rr=r*(1-.62*np.linspace(0,1,len(P))**1.2);rr=rr*(1+.22*rg.uniform(-1,1,len(P)));tube(P,np.maximum(rr,.00062),mat,6)
        for i in range(1,len(P)):
            u=rg.random()
            if u<(.16 if lv<2 else .10):   # touffe foliacée
                li=P[i];[tube(np.array([li,li+norm(rg.normal(0,1,3))*rg.uniform(.002,.006)]),[.0011,.0004],mat2,4) for _ in range(int(rg.integers(2,6)))]
            elif u<(.24 if lv<2 else .15): # usnée pendante
                li=P[i]
                for _ in range(int(rg.integers(1,4))):
                    m=int(rg.integers(4,9));q=[li];v=norm(rg.normal(0,1,3)*[1,1,.4])
                    for _k in range(m): v=norm(v*.7+rg.normal(0,.35,3));q.append(q[-1]+v*.0042)
                    tube(np.array(q),np.linspace(.0006,.0003,m+1),mat2,4)
        if lv<3:
            k=max(1,int(l/(.040 if lv==0 else .030)))
            for j in range(k):
                t=.07+.90*(j+rg.uniform(.15,.85))/k;i=int(t*(len(P)-1));q=norm(P[min(i+1,len(P)-1)]-P[i])
                for sd in (1,-1):
                    if rg.random()<(.30 if lv else .16): continue
                    pp=np.array([q[1],-q[0],0])*sd;a=math.radians(rg.uniform(40,72));l2=l*rg.uniform(.13,.30)*(1.15-.75*t)*(1.45 if lv else 1.12)
                    if rg.random()<.30: l2*=.3
                    rec(P[i],q*math.cos(a)+pp*math.sin(a)+np.array([0,0,rg.uniform(-.35,.35)]),max(l2,.006),max(r*.50*(1-.4*t),.0008),lv+1)
    rec(np.zeros(3),(0,1,0),L,.0040,0)
# atlas carré 2048² = résolution réellement utilisée par le moteur (tableau de textures carré)
CELLS=dict(T0=(0,0,512,512),T1=(512,0,512,512),T2=(0,512,512,512),T3=(512,512,512,512),S0=(1024,0,1024,1024),S1=(1024,1024,1024,1024),D0=(0,1024,512,1024),D1=(512,1024,512,1024));AW,AH=2048,2048;SS=dict(T0=4,T1=4,T2=4,T3=4)
def matset(kind,tex=True,passe='c'):
    m=bpy.data.materials.new(kind+passe);m.use_nodes=True;N=m.node_tree.nodes;L=m.node_tree.links;N.clear();o=N.new('ShaderNodeOutputMaterial');e=N.new('ShaderNodeEmission');L.new(e.outputs[0],o.inputs[0])
    if passe=='n':
        g=N.new('ShaderNodeNewGeometry');mu=N.new('ShaderNodeVectorMath');mu.operation='MULTIPLY_ADD';mu.inputs[1].default_value=(.5,)*3;mu.inputs[2].default_value=(.5,)*3
        # normale face caméra
        bf=N.new('ShaderNodeVectorMath');bf.operation='SCALE';ma=N.new('ShaderNodeMath');ma.operation='SIGN';dt=N.new('ShaderNodeVectorMath');dt.operation='DOT_PRODUCT';L.new(g.outputs['Normal'],dt.inputs[0]);L.new(g.outputs['Incoming'],dt.inputs[1]);L.new(dt.outputs['Value'],ma.inputs[0]);L.new(g.outputs['Normal'],bf.inputs[0]);L.new(ma.outputs[0],bf.inputs['Scale']);L.new(bf.outputs[0],mu.inputs[0]);L.new(mu.outputs[0],e.inputs[0])
    elif passe=='m':
        # R : bois(0)/aiguille(1), G : AO
        ao=N.new('ShaderNodeAmbientOcclusion');ao.inputs['Distance'].default_value=.03;ao.samples=8;c=N.new('ShaderNodeCombineColor');L.new(ao.outputs['AO'],c.inputs[1]);c.inputs[0].default_value=1. if kind=='needle' else 0.;oi=N.new('ShaderNodeObjectInfo');L.new(oi.outputs['Random'],c.inputs[2]);L.new(c.outputs[0],e.inputs[0])
        if kind=='needle':
            t=N.new('ShaderNodeTexImage');t.image=R.img(RAW+'fir_sapling_medium/textures/fir_sapling_medium_twigs_diff_2k.jpg',True);s=N.new('ShaderNodeSeparateColor');L.new(t.outputs[0],s.inputs[0]);d=N.new('ShaderNodeMath');d.operation='SUBTRACT';L.new(s.outputs[1],d.inputs[0]);L.new(s.outputs[0],d.inputs[1]);q=N.new('ShaderNodeMath');q.operation='GREATER_THAN';q.inputs[1].default_value=.02;L.new(d.outputs[0],q.inputs[0]);L.new(q.outputs[0],c.inputs[0])
    elif kind=='needle':
        t=N.new('ShaderNodeTexImage');t.image=R.img(RAW+'fir_sapling_medium/textures/fir_sapling_medium_twigs_diff_2k.jpg');L.new(t.outputs[0],e.inputs[0])
    else:
        n=N.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=140;n.inputs['Detail'].default_value=4;r=N.new('ShaderNodeValToRGB');tc=N.new('ShaderNodeTexCoord');L.new(tc.outputs['Object'],n.inputs[0]);L.new(n.outputs[0],r.inputs[0]);L.new(r.outputs[0],e.inputs[0]);E=r.color_ramp.elements;E[0].position=.36;E[1].position=.66
        E[0].color,E[1].color={'wood':((.045,.030,.018,1),(.11,.080,.052,1)),'dead':((.055,.046,.037,1),(.155,.145,.115,1)),'lichen':((.16,.175,.12,1),(.27,.29,.21,1))}[kind]
    return m
def scene(cell,passe,ss_):
    x,y,w,h=CELLS[cell];s=R.reset(w*ss_,h*ss_,9 if passe!='m' else 6,False,True,world=False);s.view_settings.view_transform='Raw';s.sequencer_colorspace_settings.name;s.cycles.filter_width=1.2;s.render.threads=3
    ms=matset('needle',passe=passe),matset('wood',passe=passe),matset('dead',passe=passe),matset('lichen',passe=passe);rg=np.random.default_rng(sum(map(ord,cell))*7);side=False
    tw=loadtw(ms) if cell[0]!='D' else None;I=Matrix.Identity(4)
    if cell=='T0': inst(tw['twigs_a'],I);sz=(.32,.32)
    elif cell=='T1': inst(tw['twigs_c'],I);sz=(.32,.32)
    elif cell=='T2': inst(tw['twigs_tips_d'],I@Matrix.Rotation(.25,4,'Y'));sz=(.28,.28)
    elif cell=='T3': inst(tw['twigs_b'],I);inst(tw['twigs_tips_b'],Matrix.Translation((0,.10,.01))@Matrix.Rotation(-.1,4,'Z'));sz=(.24,.24)
    elif cell=='S0': spray(tw,ms[1],I,.665,rg,sag=.04,wide=1.22);sz=(.80,.80)
    elif cell=='S1': spray(tw,ms[1],I,.665,rg,sag=.10,dens=.88,wide=1.3);sz=(.80,.80)
    else: deadtwig(ms[2],ms[3],.84,rg);sz=(.48,.96)
    c=bpy.data.cameras.new('c');c.type='ORTHO';c.ortho_scale=max(sz);o=bpy.data.objects.new('c',c);s.collection.objects.link(o);s.camera=o;c.clip_end=20
    m0=.012*sz[1]
    if side: o.matrix_world=Matrix(((0,0,1,5),(0,1,0,sz[1]/2-m0),(-1,0,0,-.35),(0,0,0,1)))  # x image = -z monde
    else: o.location=(0,sz[1]/2-m0,5)
    s.render.image_settings.file_format='OPEN_EXR';s.render.image_settings.color_mode='RGBA';s.render.image_settings.color_depth='16';f=f'{RAW}atlas_{cell}_{passe}.exr';s.render.filepath=f;bpy.ops.render.render(write_still=True)
    i=bpy.data.images.load(f);a=np.empty(w*h*ss_*ss_*4,'f4');i.pixels.foreach_get(a);a=a.reshape(h*ss_,w*ss_,4)[::-1];np.save(f'{RAW}atlas_{cell}_{passe}.npy',a.astype('f2'));os.remove(f);json.dump(dict(size=sz,m0=m0),open(f'{RAW}atlas_{cell}.json','w'))
def down(a,k): h,w=a.shape[:2];return a.reshape(h//k,k,w//k,k,-1).mean((1,3))
def compose():
    C=np.zeros((AH,AW,4),'f4');D=np.zeros((AH,AW,4),'f4');MK=np.zeros((AH,AW),bool);meta={}
    for c,(x,y,w,h) in CELLS.items():
        A={p:down(np.load(f'{RAW}atlas_{c}_{p}.npy').astype('f4'),SS.get(c,2)) for p in 'cnm'};a=A['c'][...,3];ia=1/np.maximum(a,.02)[...,None];col=A['c'][...,:3]*ia;n=A['n'][...,:3]*ia*2-1;m=np.clip(A['m'][...,:3]*ia,0,1)
        n=norm(np.concatenate([n[...,:2],np.maximum(n[...,2:],.25)],-1));nd=m[...,0:1];ao=m[...,1:2]
        if c[0]!='D':
            from scipy.ndimage import gaussian_filter as GF
            g0=(col@np.array([.21,.72,.07]));w0=(a>.3).astype('f4');loc=GF(g0*w0,6)/np.maximum(GF(w0,6),1e-3);col=col*(np.maximum(g0,.72*loc)/np.maximum(g0,1e-4))[...,None].clip(0,6)
            cl_=np.stack([GF(col[...,q]*w0,6)/np.maximum(GF(w0,6),1e-3) for q in range(3)],-1);bad=ss(.6,.3,g0/np.maximum(loc,1e-4))[...,None];col=col*(1-bad)+cl_*bad
            g=(col@np.array([.21,.72,.07]))[...,None];cn=(g*.42+col*.58)*np.array([.90,1.0,1.02]);cn*=.43*np.array([.98,1.02,.82]);yy,xx=np.mgrid[0:h,0:w]/float(w if c[0]!='D' else 1024);P=np.stack([xx*6+x,yy*6+y,m[...,2]*3],-1);v=fbm(P,1.6,3,4)[...,None]
            cn=cn*(.72+.56*v);old=ss(.62,.8,v)*.35;cn=cn*(1-old)+old*np.array([.040,.032,.012]);col=cn*nd+col*(1-nd)
        col=col*(.50+.50*ao)
        if c[0]=='D':
            from scipy.ndimage import gaussian_filter as GF
            ok=a>.45;col=dilate(col,ok);n=dilate(n,ok);nd=dilate(nd,ok);ao=dilate(ao,ok);a=np.clip(GF(a,.8)*2.2,0,1)   # couleur franche sous l'alpha élargi
        k=a>.35
        # couverture alpha légèrement renforcée pour tenir les mips
        C[y:y+h,x:x+w,:3]=col;C[y:y+h,x:x+w,3]=np.clip(a*1.15,0,1);MK[y:y+h,x:x+w]=a>.5;D[y:y+h,x:x+w]=np.concatenate([n[...,:2]*.5+.5,np.where(nd>.5,.58,.85),np.where(nd>.5,.42+.3*(1-ao)*0+.12*ao,.03)],-1)
        J=json.load(open(f'{RAW}atlas_{c}.json'));W,H=J['size'];rows=48;pr=[]
        for r in range(rows):
            b=k[h-(r+1)*h//rows:h-r*h//rows].any(0);q=np.nonzero(b)[0];pr.append([float(q[0]/w),float((q[-1]+1)/w)] if len(q) else [.48,.52])
        top=1-np.nonzero(k.any(1))[0][0]/h
        meta[c]=dict(rect=[x/AW,1-(y+h)/AH,w/AW,h/AH],size=[W,H],base=J['m0']/H,top=float(top),prof=pr,cover=float(k.mean()));print(c,'alb',col[k].mean(0).round(4),'couv',round(float(k.mean()),3),'top',round(float(top),2))
    # dilatation dans chaque cellule
    for c,(x,y,w,h) in CELLS.items():
        s=np.s_[y:y+h,x:x+w];C[s][...,:3]=dilate(C[s][...,:3],MK[s]);D[s]=dilate(D[s],MK[s])
    # mousse des couleurs dilatées loin du trait : moyenne pour bien compresser
    from scipy.ndimage import distance_transform_edt as E,gaussian_filter
    far=ss(6,40,E(~MK))[...,None]
    for T in (C[...,:3],D):
        for c,(x,y,w,h) in CELLS.items():
            s=np.s_[y:y+h,x:x+w];f=far[s];T[s]=T[s]*(1-f)+f*T[s][MK[s]].mean(0)
    os.makedirs(ROOT+'/assets/tex',exist_ok=True);meshio.tex('assets/tex/leaf_sapin_c.webp',u8(np.concatenate([srgb(C[...,:3]),C[...,3:]],-1)),88);meshio.tex('assets/tex/leaf_sapin_n.webp',u8(D),90);json.dump(meta,open(RAW+'atlas.json','w'));print([os.path.getsize(ROOT+f'/assets/tex/leaf_sapin_{k}.webp')//1024 for k in 'cn'])
if __name__=='__main__':
    a=sys.argv[1]
    if a=='extract': extract()
    elif a=='compose': compose()
    else:
        for c in a.split(','):
            for p in 'cnm': scene(c,p,SS.get(c,2))
