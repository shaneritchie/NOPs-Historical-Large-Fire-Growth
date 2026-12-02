import json, numpy as np, pandas as pd, math
from collections import defaultdict
t=json.load(open('ras_raw.txt'))[0]['text']; t=t[:t.rindex('\n\n(captured')]; D=json.loads(json.loads(t))
t2=json.load(open('ras2_raw.txt'))[0]['text']; t2=t2[:t2.rindex('\n\n(captured')]; R2=json.loads(json.loads(t2))['ras2']
rows=pd.DataFrame(R2,columns=['ir','psa','day','fp_acres','interval_growth','prev_day','union_cum'])
rows['fp_acres']=rows.fp_acres.astype(float); rows['interval_growth']=pd.to_numeric(rows.interval_growth)
wf=pd.DataFrame(D['wf']); wf['ir']=wf.IrwinID.str.upper().str.strip('{}')
wf=wf.set_index('ir')
PSANAME=D['psaname']
MINLF={'NC01':50,'NC02':75,'NC03A':50,'NC03B':150,'NC04':75,'NC05':150,'NC06':150,'NC07':50,'NC08':400}
# VIIRS points (NOAA-20) for 2022 near footprints
v=pd.read_pickle('viirs_j1.pkl'); v=v[v.ACQ_DATE.str[:4]=='2022'].copy()
v['lat']=v.LATITUDE.astype(float); v['lon']=v.LONGITUDE.astype(float); v['frp']=pd.to_numeric(v.FRP,errors='coerce').fillna(0).clip(lower=0)
v['w']=v.CONFIDENCE.map({'l':0.5,'n':1.0,'h':1.5}).fillna(1.0)*(1+0.1*v.frp)
v['day']=pd.to_datetime(v.ACQ_DATE).dt.strftime('%Y-%m-%d')
G=json.load(open('/home/claude/dash/psa_geo.json'))['features']
def inside(x,y,rings):
    c=False
    for r in rings:
        r=np.array(r); xi,yi=r[:,0],r[:,1]; xj,yj=np.roll(xi,1),np.roll(yi,1)
        m=((yi>y)!=(yj>y))&(x<(xj-xi)*(y-yi)/(yj-yi+1e-12)+xi); c^=bool(m.sum()%2)
    return c
def psa_of(x,y):
    for f in G:
        if inside(x,y,f['geometry']['rings']): return f['attributes']['PSANationalCode']
viirs=defaultdict(lambda: defaultdict(float))   # (ir,psa) -> day -> weight
for ir,cells in D['cells'].items():
    if not cells: continue
    c=np.array([[float(a) for a in s.split()] for s in cells])
    lo0,lo1,la0,la1=c[:,0].min()-.01,c[:,0].max()+.01,c[:,1].min()-.01,c[:,1].max()+.01
    p=v[(v.lon.between(lo0,lo1))&(v.lat.between(la0,la1))]
    if p.empty: continue
    kx=math.cos(math.radians(c[:,1].mean()))*111.32
    for _,q in p.iterrows():
        dmin=np.min(np.hypot((c[:,0]-q.lon)*kx,(c[:,1]-q.lat)*110.57))
        if dmin>0.5: continue
        w=wf.loc[ir] if ir in wf.index else None
        disc=pd.to_datetime(w.FireDiscoveryDateTime,unit='ms') if w is not None and pd.notna(w.FireDiscoveryDateTime) else None
        out=pd.to_datetime(w.FireOutDateTime,unit='ms') if w is not None and pd.notna(w.FireOutDateTime) else None
        con=pd.to_datetime(w.ContainmentDateTime,unit='ms') if w is not None and pd.notna(w.ContainmentDateTime) else None
        d=pd.Timestamp(q.day)
        if disc is not None and d<disc.normalize(): continue
        if out is not None and d>out.normalize(): continue
        if out is None and con is not None and d>con.normalize(): continue
        ps=psa_of(q.lon,q.lat)
        if ps: viirs[(ir,ps)][q.day]+=q.w
out=[]
for (ir,ps),g in rows.groupby(['ir','psa']):
    g=g.sort_values('day'); cum=0; prev=None
    for _,r in g.iterrows():
        if prev is None:
            cum=r.fp_acres; out.append(dict(ir=ir,psa=ps,date=r.day,size=r.fp_acres,cum=cum,observed=1,imputed=0)); prev=r.day; continue
        dates=pd.date_range(pd.Timestamp(prev)+pd.Timedelta(days=1),r.day).strftime('%Y-%m-%d').tolist()
        act=[(d,viirs[(ir,ps)].get(d,0)) for d in dates if viirs[(ir,ps)].get(d,0)>0]
        alloc={d:0.0 for d in sorted(set([a for a,_ in act]+[r.day]))}
        tw=sum(w for _,w in act)
        if act and tw>0:
            for d,w in act: alloc[d]=r.interval_growth*w/tw
        else: alloc[r.day]=r.interval_growth
        for d in sorted(alloc):
            a=alloc[d]; obs=int(d==r.day)
            if not obs and a<=1e-6: continue
            out.append(dict(ir=ir,psa=ps,date=d,size=a,cum=cum+a,observed=obs,imputed=int(not obs)))
            cum+=a
        prev=r.day
o=pd.DataFrame(out)
fin=o.groupby(['ir','psa']).cum.max().reset_index(); fin['large']=fin.apply(lambda r: r.cum>=MINLF[r.psa],axis=1)
o=o.merge(fin[['ir','psa','large']],on=['ir','psa']); o=o[o.large]
o['name']=o.ir.map(lambda i: wf.loc[i].IncidentName.strip().title() if i in wf.index else i)
o['disc']=o.ir.map(lambda i: pd.to_datetime(wf.loc[i].FireDiscoveryDateTime,unit='ms') if i in wf.index else pd.NaT)
o['lat']=o.ir.map(lambda i: wf.loc[i].gy if i in wf.index else np.nan); o['lon']=o.ir.map(lambda i: wf.loc[i].gx if i in wf.index else np.nan)
o['PSANAME']=o.psa.map(PSANAME)
o.to_pickle('fd22.pkl')
s=o.groupby(['name','psa']).agg(days=('date','size'),imp=('imputed','sum'),final=('cum','max'),first=('date','min'),last=('date','max'),disc=('disc','first'))
print(len(o),'fire-days', o.imputed.sum(),'imputed'); print(s.sort_values('final',ascending=False).round(0).to_string())
