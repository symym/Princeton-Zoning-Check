"""Poster claim: hexagon size 15-100 acres keeps the neighbourhood ranking (Spearman vs the 38-acre grid)."""
import json, math, numpy as np, pandas as pd
from shapely.geometry import shape
import pathlib
g=json.load(open(pathlib.Path(__file__).resolve().parents[1] / 'data/processed/screening_parcels.geojson'))
rows=[]
for f in g['features']:
    p=f['properties']
    if p.get('has_rules') not in (True,'True',1): continue
    c=shape(f['geometry']).centroid
    rows.append((c.x,c.y,p['building_status']=='may_conflict',str(p['zone']).endswith(' B')))
d=pd.DataFrame(rows,columns=['x','y','flag','boro'])
if abs(d.x.mean())<200:  # degrees -> feet
    lat0=d.y.mean(); d['X']=(d.x-d.x.mean())*364000*math.cos(math.radians(lat0)); d['Y']=(d.y-d.y.mean())*364000
else: d['X']=d.x; d['Y']=d.y
print(len(d), d.flag.mean().round(3))
def hexid(X,Y,R,ox=0,oy=0):
    # flat-topped axial coords
    X=X-ox; Y=Y-oy
    q=(2/3*X)/R; r=(-1/3*X+math.sqrt(3)/3*Y)/R
    x=q; z=r; y=-x-z
    rx,ry,rz=np.round(x),np.round(y),np.round(z)
    dx,dy,dz=abs(rx-x),abs(ry-y),abs(rz-z)
    m1=(dx>dy)&(dx>dz); rx=np.where(m1,-ry-rz,rx)
    m2=~m1&(dy>dz); ry=np.where(m2,-rx-rz,ry); rz=np.where(~m1&~m2,-rx-ry,rz)
    return rx.astype(int).astype(str)+'_'+rz.astype(int).astype(str)
def per_parcel(R,ox=0,oy=0):
    h=hexid(d.X.values,d.Y.values,R,ox,oy)
    t=pd.DataFrame({'h':h,'f':d.flag,'b':d.boro})
    agg=t.groupby('h').agg(n=('f','size'),s=('f','mean'),b=('b','mean'))
    v=t.h.map(agg.s.where(agg.n>=10))
    return v, agg[agg.n>=10]
base,_=per_parcel(800)
print('acres  shown  spearman_vs_38ac  share_of_>=30%_hexes_in_Borough  top-quintile-hex share in Borough')
for R,lab in [(500,'15'),(650,'25'),(800,'38'),(800,'38 shifted'),(1000,'60'),(1300,'100')]:
    ox=oy=0
    if 'shift' in lab: ox,oy=400,300
    v,agg=per_parcel(R,ox,oy)
    ok=v.notna()&base.notna()
    rho=pd.Series(v[ok]).rank().corr(pd.Series(base[ok]).rank())
    hi=agg[agg.s>=0.30]
    print(f"{lab:>10} {len(agg):5d} {rho:6.2f} {len(hi):4d} hexes>=30%, {np.mean(hi.b>0.5) if len(hi) else float('nan'):.2f} mostly-Borough")
