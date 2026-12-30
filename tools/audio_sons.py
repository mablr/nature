# Table des sons ponctuels : nom, source, debut, duree, passe-haut, passe-bas
import numpy as np
O=[ # oiseaux / mammiferes (porte spectrale + rognage automatique)
('rougegorge_1','in:1863415',.5,None,1800,None),('rougegorge_2','in:1388790',.8,2.6,1800,None),('rougegorge_3','in:1388790',6.0,2.9,1800,None),('rougegorge_4','in:1813280',11.7,3.2,1500,None),('rougegorge_5','in:1343077',0,None,2000,None),('rougegorge_6','in:1866401',5.3,3.3,2000,None),('rougegorge_tic_1','in:2170478',2.0,5.4,2500,None),
('troglodyte_1','in:1015151',0,4.9,2200,None),('troglodyte_2','in:1057332',5.9,6.6,2200,None),('troglodyte_3','in:1418497',3.2,5.2,2000,None),('troglodyte_tic_1','in:1711780',40.1,6.2,2200,None),
('merle_1','in:1367408',4.9,3.4,1100,None),('merle_2','in:1488637',0,None,1100,None),('merle_3','in:1539368',5.2,3.4,1100,None),('merle_alarme_1','in:1311542',2.9,2.2,1100,None),('merle_alarme_2','in:2103795',.7,2,1100,None),
('pinson_1','in:1923862',2.2,5,1500,None),('pinson_2','in:973584',2,3,1700,None),('pinson_3','in:1058077',9.4,3.4,1700,None),('pinson_cri_1','in:2210702',8.0,1.2,1800,None),
('mesange_1','in:1326309',0,2.75,2600,None),('mesange_2','in:239019',2.8,6,2600,None),('mesange_3','in:1760431',9.6,3.4,2400,None),('mesange_4','in:1772094',.2,2.2,2000,None),
('sittelle_1','in:529846',4.8,7.3,1100,None),('sittelle_2','in:635973',0,None,1300,None),
('geai_1','in:792420',2.9,1.4,900,None),('geai_2','in:792420',7.4,1.6,900,None),('geai_3','in:677718',0,None,900,None),('geai_4','in:1669257',2.9,3,900,None),('geai_5','in:1814279',0,2.1,1000,None),
('pic_tambour_1','in:429867',15.9,2.4,350,None),('pic_tambour_2','in:919301',10.6,2.2,400,5000),('pic_tambour_3','in:944811',2.6,3.4,350,None),('pic_cri_1','in:1185110',5.0,6.6,1200,None),('pic_cri_2','in:596774',.4,5,1200,None),
('picnoir_1','in:1379263',.8,5.6,700,None),('picnoir_2','in:1230287',0,None,700,None),('picnoir_tambour_1','in:1345591',2.3,3.2,400,3000),
('buse_1','in:1817465',7.5,5.2,900,None),('buse_2','in:360627',.2,6.1,1000,None),('buse_3','in:1820827',5.1,6.4,1000,None),
('corbeau_1','in:1712990',42.9,3.9,450,7000),('corbeau_2','in:1363831',3.6,2.4,400,6000),('corbeau_3','in:1145032',9.4,3.2,400,8000),
('corneille_1','in:1739422',0,None,500,8000),('corneille_2','in:1878847',11.1,2.9,550,9000),('corneille_3','in:376417',0,None,600,9000),
('ramier_1','in:1068488',0,7.8,300,1600),('ramier_2','in:1157086',0,8.8,300,1600),('ramier_3','in:502573',0,None,300,1600),
('hulotte_1','in:881308',.5,11,420,5000),('hulotte_2','in:1693923',16.2,7.9,420,4500),('hulotte_3','in:1666880',16.2,9,420,4500),('hulotte_4','in:593613',.8,9.5,450,5000),('hulotte_cri_1','in:1158066',26.0,1.6,600,6000),
('cerf_1','in:548017',113.6,12,75,4000),('cerf_2','in:2195069',6.4,7.6,110,3500),('cerf_3','in:1663017',20.6,3.0,110,3000),('cerf_4','in:1637658',4.2,9.5,110,3500),('cerf_5','in:2152653',.4,8.4,120,3000)]
T=[('tonnerre_proche_1','ia:19025',4,24,2),('tonnerre_proche_2','ia:19025',56,20,2),('tonnerre_proche_3','ia:19025',116,24,2),('tonnerre_proche_4','fsd:253953',.3,16,1),('tonnerre_proche_5','fsd:321654',.35,7.2,1),('tonnerre_loin_1','ia:36195',150,24,2),('tonnerre_loin_2','ia:36195',449,26,2),('tonnerre_loin_3','fsd:414064',0,15,1),('tonnerre_loin_4','ia:19025',190,17,2)]
B=[('grincement_1','ia:64874',3,8),('grincement_2','ia:64874',20.5,9),('grincement_3','ia:8477',67,9),('grincement_4','ia:9207',34,7),('grincement_5','ia:59012',14,8)]
I=[('insecte_1','fsd:52073',.2,4.6,130),('insecte_2','fsd:52073',5.4,3.6,130),('insecte_3','fsd:204183',.9,3.2,180),('insecte_4','fsd:49140',.2,8.6,130)]
C=[('craque_1','fsd:144890',.9,1.6),('craque_2','fsd:278875',0,None),('craque_3','fsd:164472',0,None),('craque_4','fsd:183453',.9,.7),('craque_5','fsd:109359',.7,1.3)]
CH=[('chute_1',('fsd:415284',1.5,1.0),('fsd:422751',0,.5),.75,('fsd:106130',0,1.1)),('chute_2',('fsd:109359',.2,1.4),('fsd:422751',0,.5),1.25,('fsd:106115',.55,.5)),('chute_3',('fsd:354104',2.1,1.2),('fsd:422751',0,.5),.95,('fsd:106130',0,1.1))]
# pas : nom, n, source, debut, duree, passe-haut, passe-bas, long. tranche
P=[('pas_feuilles',6,'ia:30336',6,70,90,9500,.56),('pas_feuilles',4,'fsd:62591',.5,12,150,10000,.5),('pas_feuilles',4,'fsd:85602',0,8.1,90,10000,.62),
('pas_boue',2,'fsd:85604',0,1.3,50,9000,.5),('pas_boue',5,'fsd:48248',0,5.6,120,9000,.42),('pas_boue',4,'fsd:36362',1,25,70,8000,.5),
('pas_eau',4,'fsd:328168',.3,12.5,120,None,.6),('pas_mousse',5,'fsd:213307',0,7,90,4200,.42),('pas_impact',5,'fsd:264470',.5,9.5,30,900,.3)]
PS=[('pas_eau',i,.8) for i in('fsd:204017','fsd:204035','fsd:204013','fsd:204018')]
PB=[('pas_bois','fsd:319231',.62,.5),('pas_bois','fsd:319230',.6,.5),('pas_bois','fsd:354102',.18,.6),('pas_bois','fsd:322415',.1,.6),('pas_bois','fsd:354095',0,.9),('pas_bois','fsd:378287',.85,.5)]
SONS=[('O',)+o for o in O]+[('T',)+o for o in T]+[('B',)+o for o in B]+[('I',)+o for o in I]+[('C',)+o for o in C]+[('H',)+o for o in CH]+[('P','pas')]+[('G','gland')]
SONS=[(s[1],s) for s in SONS]
def son(a):
  import audio_build as A; from audio_build import load,filt,dn,fade,save,SR,rms,norm,db,smooth
  nm,s=a; k=s[0]
  def env(x,ms=10):
    h=int(SR*ms/1000); n=len(x)//h; return np.sqrt((x[:n*h].reshape(n,-1)**2).mean(1))+1e-9,h
  if k=='O':
    _,n,src,t,d,lo,hi=s; pad=1.5; x=load(src,max(0,t-pad),None if d is None else d+min(t,pad)+pad)
    y=dn(x,lo=lo,hi=hi,floor=-26); 
    if d is not None: y=y[int(min(t,pad)*SR):][:int(d*SR)]
    y=y[:int(12*SR)]
    e,h=env(y,20); e=smooth(e,3); th=e.max()*db(-30); I=np.where(e>th)[0]; a0=max(0,I[0]*h-int(.1*SR)); b0=min(len(y),I[-1]*h+int(.35*SR)); y=y[a0:b0]
    # eclats isoles (micro) : limiteur doux
    e2,h2=env(y,5); c=np.percentile(e2,99.3)*2.2; g=np.minimum(1,c/e2); g=smooth(g,3); y=y*np.interp(np.arange(len(y)),np.arange(len(g))*h2+h2/2,g)[:,None]
    return save(n,fade(y,.06,min(.3,len(y)/SR*.25)),'5',-3)
  if k=='T':
    _,n,src,t,d,ch=s; x=filt(load(src,t,d,ch),22,None if 'proche' in n else 6000); e,h=env(x,50)
    if 'loin' in n and 'ia:36195'==src: # retire la pluie du fond
      x=np.hstack([dn(x[:,[i]],1.5,-22,24,5000,ref=12) for i in range(ch)])
    e,h=env(x,50); i=np.argmax(e>e.max()*db(-26)); x=x[max(0,i*h-int(.12*SR)):]
    return save(n,fade(x,.04,3.5 if d>10 else 2.2),'5',-3)
  if k=='B':
    _,n,src,t,d=s; x=load(src,t,d); x=dn(x,1.4,-22,70 if n[-1] in '45' else 160,None if n[-1] not in '45' else 5000,ref=15); return save(n,fade(x,.4,.8),'5',-3)
  if k=='I':
    _,n,src,t,d,lo=s; return save(n,fade(dn(load(src,t,d),1.3,-22,lo,9000,ref=12),.5,.6),'5',-4)
  if k=='C':
    _,n,src,t,d=s; x=filt(load(src,t,d),60); return save(n,fade(x,.004,.25),'4',-1.5)
  if k=='H':
    _,n,c,im,dt,fr=s; X=np.zeros((int(3.2*SR),1))
    def add(x,t,g): i=int(t*SR); m=min(len(x),len(X)-i); X[i:i+m]+=x[:m]*g/np.abs(x).max()
    r=np.random.default_rng(len(n)+ord(n[-1])); add(fade(filt(load(*c),90),.01,.2),0,.55)
    for j in range(4): add(fade(filt(load(*c),700,6000)[int(r.uniform(0,.5)*SR):],.01,.1),dt*(.3+.2*j),.12+.05*j) # la branche accroche en tombant
    add(fade(filt(load(*im),35),.005,.1),dt+.1,.9); add(fade(filt(load(*fr),120),.01,.3),dt+.08,.55); 
    z=filt(load(*im),35); add(fade(z,.005,.1),dt+.36,.35); return save(n,fade(X,.005,.5),'5',-2)
  if k=='P':
    out=[]; cnt={}
    def put(n,x,pk=-2):
      cnt[n]=cnt.get(n,0)+1; out.append(save(f'{n}_{cnt[n]}',x,'4',pk))
    for n,N,src,t,d,lo,hi,L in P:
      x=filt(load(src,t,d),lo,hi); e,h=env(x,8); es=smooth(e,6); g=int(.3*1000/8); pk=[i for i in range(g//2,len(es)-g) if es[i]==es[max(0,i-g):i+g].max() and es[i]>np.median(es)*1.25]
      sc=[]; 
      for i in pk:
        a=i; lim=max(0,i-int(.16*1000/8))
        while a>lim and es[a]>es[i]*.18: a-=1
        i0=max(0,a*h-int(.012*SR)); sl=x[i0:i0+int(L*SR)]
        if len(sl)<int(L*SR)*.9: continue
        q=np.abs(sl).max()/rms(sl); m=len(sl)//4; tail=rms(sl[-m:])/rms(sl[:2*m]); sc.append((tail+.03*max(0,q-9),i0))
      sc.sort(); 
      if len(sc)<N: out.append(f'!! {n} {src} seulement {len(sc)}')
      for _,i0 in sorted(sc[:N],key=lambda v:v[1]): put(n,fade(x[i0:i0+int(L*SR)],.008,L*.45))
    for n,src,L in PS: put(n,fade(filt(load(src,0,L),50),.002,.3))
    for n,src,t,L in PB: put(n,fade(filt(load(src,t,L),70),.004,L*.5))
    return '\n'.join(out)
  if k=='G':
    x=filt(load('ia:41249',126,9),300); o=[save('chute_4',fade(x[int(1*SR):int(6.5*SR)],.5,1.2),'5',-3)]
    e,h=env(x,6); r=[]; es=e.copy()
    for j in range(4):
      i=int(np.argmax(es[20:-60]))+20; es[max(0,i-60):i+60]=0; r.append(i)
    for j,i in enumerate(sorted(r)): o.append(save(f'gland_{j+1}',fade(x[max(0,i*h-int(.02*SR)):i*h+int(.2*SR)],.004,.17),'4',-3))
    x=filt(load('ia:65279',60,90),350); e,h=env(x,4); es=e.copy(); q=smooth(e,80); r=[]
    while len(r)<10:
      i=int(np.argmax((es/q)[50:-100]))+50; es[max(0,i-90):i+90]=0
      if .02<i*h/SR<89: r.append(i)
    for j,i in enumerate(sorted(r)): o.append(save(f'goutte_{j+1}',fade(x[max(0,i*h-int(.012*SR)):i*h+int(.16*SR)],.004,.14),'4',-3))
    return '\n'.join(o)
