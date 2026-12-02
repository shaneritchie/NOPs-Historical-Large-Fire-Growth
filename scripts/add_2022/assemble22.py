import json, numpy as np, pandas as pd, math
o=pd.read_pickle('fd22.pkl'); W=json.load(open('wx22.json')); EL=json.load(open('el22.json'))
sig=pd.DataFrame(W['sig']); sig=sig[sig.Date.str[:4]=='2022']
lt=pd.DataFrame([l.split(',') for l in W['lt']],columns=['d','lon','lat','n']); lt[['lon','lat','n']]=lt[['lon','lat','n']].astype(float); lt['d']=pd.to_datetime(lt.d)
REPO='/home/claude/repo/data/NOPs_Large_Fire_Growth_Days_2012_2026_SIG_Weather.csv'
c=pd.read_csv(REPO)
o=o.sort_values(['ir','psa','date']).reset_index(drop=True)
o['prev_cum']=o.groupby(['ir','psa']).cum.shift()
rows=[]
def mi(la1,lo1,la2,lo2): return 3958.8*np.hypot(np.radians(la2-la1),np.radians(lo2-lo1)*np.cos(np.radians(la1)))
for _,r in o.iterrows():
    d=pd.Timestamp(r.date); s=sig[(sig.PSA==r.psa)&(sig.Date==r.date)]
    s=s.iloc[0] if len(s) else None
    near=lt[mi(r.lat,r.lon,lt.lat,lt.lon)<=20] if pd.notna(r.lat) else lt.iloc[0:0]
    day=near[near.d==d].n.sum(); p3=near[(near.d>=d-pd.Timedelta(days=3))&(near.d<d)].n.sum(); p7=near[(near.d>=d-pd.Timedelta(days=7))&(near.d<d)].n.sum()
    el=EL.get(r.ir); elf=max(1000,int(round(el/1000.0))*1000) if el is not None else None
    disc_year=r.disc.year if pd.notna(r.disc) else 2022
    row=dict(Fire_ID=f'{disc_year}_{r.ir}', DateText=f'{d.month}/{d.day}/{d.year}', FireName=r['name'], PSANAME=r.PSANAME, GACCUnitID='USCAONCC', PSANationa=r.psa,
             Lat=round(r.lat,6) if pd.notna(r.lat) else None, Long=round(r.lon,6) if pd.notna(r.lon) else None, Elevation_FT=elf,
             Fire_Size=int(round(r['size'])), Fire_Size_Cumulative=int(round(r.cum)), LargeFireFlag=1,
             GrowthPercent=(round(r['size']/r.prev_cum*100) if pd.notna(r.prev_cum) and r.prev_cum>=1 else None),
             LargeGrowthDayFlag=0, LargeGrowthDayFlag_Original=None,
             Lightning_Day=int(day), Lightning_Prior3d=int(p3), Lightning_Prior7d=int(p7), Lightning_Cluster_Flag=int(day>=3))
    if s is not None:
        for k in ['Temp','MaxT','RH','MxRH','Wind','SC','ERC','BI','IC','FFWI','GSpd']: row[k]=round(s[k],1) if pd.notna(s[k]) else None
        for k in ['Rain','F100','F1000']: row[k]=round(s[k],2) if pd.notna(s[k]) else None
        row['RnDr']=round(s.RnDr,1) if pd.notna(s.RnDr) else None
        row['VPDM']=round(s.VPDM) ; row['VPDA']=round(s.VPDA)
        row['WDIR_deg']=s.WDIR_deg; row['GDir']=s.GDir
        wd=s.WDIR_deg
        row['WDIR']=None if pd.isna(wd) else (8 if (wd>=337.5 or wd<22.5) else int((wd-22.5)//45)+1)
    rows.append(row)
n=pd.DataFrame(rows)
n.insert(0,'FID',range(int(c.FID.max())+1,int(c.FID.max())+1+len(n)))
for col in c.columns:
    if col not in n.columns: n[col]=None
n=n[c.columns]
print(n.shape, n[['Temp','ERC','GSpd']].isna().sum().to_dict()); print(n.groupby('PSANationa').size().to_dict())
print(n[['FireName','DateText','PSANationa','Fire_Size','Fire_Size_Cumulative','GrowthPercent','ERC','GSpd','Lightning_Prior3d','Elevation_FT']].head(12).to_string())
n.to_csv('rows2022.csv',index=False)
