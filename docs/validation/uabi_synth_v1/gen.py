import cv2,numpy as np,json,random,os,hashlib
from shapely.geometry import box,Polygon
from shapely.ops import unary_union
ROOT='/home/claude/ds/uabi_synth_v1'; S=1024; NAMES=['BEDROOM','KITCHEN','LIVING','BATH','DINING','STUDY','HALL','STORE']
CLS={'background':0,'wall':1,'door':2,'window':3,'stair':4,'column':5,'room':6}

def layout(r):
    nx,ny=r.randint(7,10),r.randint(6,9); c=min(760//nx,760//ny)
    g=np.zeros((ny,nx),int); rects=[(0,0,nx,ny)]
    for _ in range(r.randint(2,7)):
        cand=[q for q in rects if q[2]>=4 or q[3]>=4]
        if not cand: break
        q=max(cand,key=lambda q:q[2]*q[3]*r.uniform(.6,1)); rects.remove(q); x,y,w,h=q
        if w>=4 and (w>=h or h<4):
            k=r.randint(2,w-2); rects+=[(x,y,k,h),(x+k,y,w-k,h)]
        else:
            k=r.randint(2,h-2); rects+=[(x,y,w,k),(x,y+k,w,h-k)]
    for i,(x,y,w,h) in enumerate(rects): g[y:y+h,x:x+w]=i+1
    if r.random()<.45:  # irregular footprint: notch one corner
        a,b=r.randint(1,2),r.randint(1,2)
        ys=slice(0,b) if r.random()<.5 else slice(ny-b,ny); xs=slice(0,a) if r.random()<.5 else slice(nx-a,nx)
        g[ys,xs]=0
    return g,c,(S-nx*c)//2,(S-ny*c)//2

def walls_of(g):
    ny,nx=g.shape; P=np.pad(g,1); out=[]
    for vert in (True,False):
        A=P if vert else P.T
        for k in range(A.shape[1]-1):
            run=None
            for j in range(1,A.shape[0]):
                pair=(int(A[j,k]),int(A[j,k+1])) if j<A.shape[0]-1 else (0,0)
                if run and pair!=run[0]:
                    out.append((vert,k,run[1],j-1,run[0])); run=None
                if pair[0]!=pair[1] and not run: run=(pair,j-1)
    return out

def make(i,salt=0):
    r=random.Random(20261223+i+salt); nr=np.random.default_rng(i+salt)
    g,c,ox,oy=layout(r); walls=[]; nodes={}
    def node(p):
        if p not in nodes: nodes[p]=f'n{len(nodes)}'
        return nodes[p]
    for n,(v,k,a,b,rooms) in enumerate(walls_of(g)):
        p=(ox+k*c,oy+a*c) if v else (ox+a*c,oy+k*c); q=(ox+k*c,oy+b*c) if v else (ox+b*c,oy+k*c)
        walls.append(dict(id=f'w{n}',start=list(p),end=list(q),start_node=node(p),end_node=node(q),rooms=[f'r{x}' for x in rooms if x],exterior=0 in rooms))
    rooms=[]
    for x in sorted(set(g.flat)-{0}):
        u=unary_union([box(ox+a*c,oy+b*c,ox+(a+1)*c,oy+(b+1)*c) for b,a in zip(*np.where(g==x))]).simplify(0)
        polys=getattr(u,'geoms',[u])
        assert len(polys)==1
        rooms.append(dict(id=f'r{x}',name=r.choice(NAMES),polygon=[[int(a),int(b)] for a,b in u.exterior.coords[:-1]]))
    openings=[]; used=set(); seen={rooms[0]['id']}; adj=[]
    def place(w,kind):
        p,q=np.array(w['start']),np.array(w['end']); L=np.linalg.norm(q-p); wd=min(int(c*.75),int(L-24))
        t=r.uniform(12+wd/2,L-12-wd/2); d=(q-p)/L
        o=dict(id=f'o{len(openings)}',type=kind,wall_id=w['id'],start=(p+d*(t-wd/2)).round().tolist(),end=(p+d*(t+wd/2)).round().tolist())
        openings.append(o); used.add(w['id']); return o
    inner=[w for w in walls if len(w['rooms'])==2]; r.shuffle(inner)
    grew=True
    while grew:
        grew=False
        for w in inner:
            a,b=w['rooms']
            if (a in seen)!=(b in seen):
                seen|={a,b}; o=place(w,'door'); o['connects']=[a,b]; grew=True
    for w in inner:
        adj.append(dict(rooms=w['rooms'],wall_id=w['id'],door=w['id'] in used))
    ext=[w for w in walls if w['exterior']]; r.shuffle(ext)
    place(ext[0],'door')['connects']=[ext[0]['rooms'][0],'outside']
    for w in ext[1:1+r.randint(2,6)]: place(w,'window')
    img=np.full((S,S),r.randint(225,250),np.uint8); mask=np.zeros((S,S),np.uint8)
    for rm in rooms: cv2.fillPoly(mask,[np.array(rm['polygon'])],CLS['room'])
    ink=r.randint(20,70); th=r.randint(3,6); jit=r.uniform(.5,3.5); faded=r.random()<.2
    if faded: ink=r.randint(120,150)
    def stroke(a,b,t=th,col=ink):
        a,b=np.array(a,float),np.array(b,float); n=max(2,int(np.linalg.norm(b-a)/45)+1)
        pts=np.linspace(a,b,n)+nr.normal(0,jit,(n,2))
        cv2.polylines(img,[pts.round().astype(np.int32)],False,col,t,cv2.LINE_AA)
    defects=[]
    for w in walls:
        p,q=np.array(w['start'],float),np.array(w['end'],float); L=np.linalg.norm(q-p); d=(q-p)/L
        cv2.line(mask,w['start'],w['end'],CLS['wall'],12)
        cuts=[]
        for o in openings:
            if o['wall_id']==w['id']: cuts.append((np.dot(np.array(o['start'])-p,d),np.dot(np.array(o['end'])-p,d)))
        if w['id'] not in used and r.random()<.12 and L>80:
            t=r.uniform(20,L-45); gap=r.uniform(8,24); cuts.append((t,t+gap))
            defects.append(dict(type='broken_line',wall_id=w['id'],start=(p+d*t).tolist(),end=(p+d*(t+gap)).tolist()))
        last=0
        for a,b in sorted(cuts)+[(L,L)]:
            if a-last>2: stroke(p+d*last,p+d*a)
            last=b
        if r.random()<.12:
            off=np.array([-d[1],d[0]])*r.uniform(4,8); stroke(p+off,q+off,max(1,th-2))
            defects.append(dict(type='overlapping_stroke',wall_id=w['id']))
    for o in openings:
        p,q=np.array(o['start']),np.array(o['end']); v=q-p; n=np.array([-v[1],v[0]])/np.linalg.norm(v)
        cv2.line(mask,p.astype(int).tolist(),q.astype(int).tolist(),CLS[o['type']],12)
        if o['type']=='window':
            for s in (-6,0,6): stroke(p+n*s,q+n*s,2)
        else:
            if r.random()<.5: n=-n
            L=np.linalg.norm(v); arc=[p+np.cos(a)*v+np.sin(a)*n*L for a in np.linspace(0,np.pi/2,14)]
            stroke(p,p+n*L,2)
            cv2.polylines(img,[np.array(arc,np.int32)],False,ink,1,cv2.LINE_AA)
    stairs=[];columns=[];labels=[]
    big=max(rooms,key=lambda m:Polygon(m['polygon']).area)
    for rm in rooms:
        pt=Polygon(rm['polygon']).representative_point(); x,y=int(pt.x),int(pt.y)
        if r.random()<.85:
            cv2.putText(img,rm['name'].title(),(x-45,y),cv2.FONT_HERSHEY_SCRIPT_SIMPLEX,.7,ink,1,cv2.LINE_AA)
            labels.append(dict(room_id=rm['id'],text=rm['name'].title(),anchor=[x,y]))
        if rm is big and r.random()<.3 and Polygon(rm['polygon']).buffer(-12).contains(box(x-35,y+12,x+35,y+82)):
            for k in range(8): stroke((x-35,y+12+k*10),(x+35,y+12+k*10),2)
            cv2.rectangle(mask,(x-35,y+12),(x+35,y+82),CLS['stair'],-1); stairs.append(dict(id='s0',room_id=rm['id'],bbox=[x-35,y+12,x+35,y+82]))
    if r.random()<.25:
        for w in ext[:3]:
            x,y=w['start']; cv2.rectangle(img,(x-10,y-10),(x+10,y+10),ink,-1); cv2.rectangle(mask,(x-10,y-10),(x+10,y+10),CLS['column'],-1)
            columns.append(dict(id=f'c{len(columns)}',bbox=[x-10,y-10,x+10,y+10]))
    mmpx=r.choice([8,10,12]); dims=[]
    xs=[p[0] for p in nodes]; ys=[p[1] for p in nodes]
    if r.random()<.75:
        x0,x1,y=min(xs),max(xs),min(ys)-45; true=(x1-x0)*mmpx; wrong=r.random()<.1
        shown=int(true*r.choice([.85,1.15])) if wrong else true
        stroke((x0,y),(x1,y),1)
        cv2.putText(img,f'{shown} mm',((x0+x1)//2-50,y-8),cv2.FONT_HERSHEY_SCRIPT_SIMPLEX,.7,ink,1,cv2.LINE_AA)
        dims.append(dict(start=[x0,y],end=[x1,y],written_mm=shown,geometric_mm=true,contradictory=wrong))
    ang=r.uniform(-6,6) if r.random()<.5 else 0.0; M=cv2.getRotationMatrix2D((S/2,S/2),ang,.97)
    img=cv2.warpAffine(img,M,(S,S),borderValue=int(img[0,0])); mask=cv2.warpAffine(mask,M,(S,S),flags=cv2.INTER_NEAREST)
    T=lambda p:[round(float(v),1) for v in M@[p[0],p[1],1]]
    for w in walls: w['start'],w['end']=T(w['start']),T(w['end'])
    for o in openings+dims+[d for d in defects if 'start' in d]: o['start'],o['end']=T(o['start']),T(o['end'])
    for m in rooms: m['polygon']=[T(p) for p in m['polygon']]
    for o in stairs+columns:
        a,b,cc,d=o.pop('bbox'); o['polygon']=[T(p) for p in [(a,b),(cc,b),(cc,d),(a,d)]]
    for l in labels: l['anchor']=T(l['anchor'])
    sh=np.linspace(0,r.uniform(0,45),S); img=np.clip(img-sh[None,:]+nr.normal(0,r.uniform(2,11),img.shape),0,255).astype(np.uint8)
    low=r.random()<.15
    if low: img=cv2.resize(cv2.resize(img,(480,480),interpolation=cv2.INTER_AREA),(S,S))
    split='train' if i<350 else 'val' if i<425 else 'test'; name=f'plan_{i:04d}'
    for d in ('images','masks','annotations'): os.makedirs(f'{ROOT}/{split}/{d}',exist_ok=True)
    cv2.imwrite(f'{ROOT}/{split}/images/{name}.jpg',img,[1,r.randint(55,92)]); cv2.imwrite(f'{ROOT}/{split}/masks/{name}.png',mask)
    json.dump(dict(id=name,split=split,synthetic=True,generator_version='1.0',seed=20261223+i+salt,image_size=[S,S],mm_per_px=round(mmpx/.97,4),
      nodes=[dict(id=v,point=T(p)) for p,v in nodes.items()],walls=walls,openings=openings,rooms=rooms,adjacency=adj,stairs=stairs,columns=columns,
      labels=labels,dimensions=dims,defects=defects,conditions=dict(skew_deg=round(ang,2),faded=faded,low_res=low)),open(f'{ROOT}/{split}/annotations/{name}.json','w'))
    return hashlib.md5(g.tobytes()+str(c).encode()).hexdigest()

hashes=set();i=0
for i in range(500):
    h=make(i); k=0
    while h in hashes: k+=100000; h=make(i,k)
    hashes.add(h)
json.dump(CLS,open(ROOT+'/classes.json','w'))
print('unique layouts',len(hashes))
