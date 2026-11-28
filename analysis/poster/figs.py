"""Poster figures: hexagon map, R-6 side-yard histogram, lot schematic, QR code. Writes to poster/out/.
Needs the Carlito font for the poster look (falls back to the default font) and qrcode."""
import json, math, pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Polygon as MPoly, Rectangle, FancyArrowPatch
from shapely.geometry import shape
from shapely.ops import unary_union
for f in fm.findSystemFonts():
    if 'Carlito' in f: fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':'Carlito','font.size':20,'axes.edgecolor':'#555','axes.linewidth':1})
import os, pathlib
Z=str(pathlib.Path(__file__).resolve().parents[1])+'/'   # analysis/
OUTD = pathlib.Path(__file__).resolve().parent / 'out'; OUTD.mkdir(exist_ok=True); os.chdir(OUTD)  # figures are written to analysis/poster/out/
INK='#1F2D3A'; MUTED='#5B6670'; NAVY='#173E5C'; ORANGE='#D9741C'
def js(p): return json.loads(open(Z+p).read().split('=',1)[1].strip().rstrip(';'))
k=math.cos(math.radians(40.35))
def poly(ax,g,**kw):
    gs=[g] if g.geom_type=='Polygon' else list(g.geoms)
    for q in gs:
        xy=np.array(q.exterior.coords); xy[:,0]*=k
        ax.add_patch(MPoly(xy,closed=True,**kw))

# ---- hex map
zones=js('app/data/zones.js'); hexes=js('app/data/hexes.js')
allz=unary_union([shape(f['geometry']).buffer(0) for f in zones['features']])
boro=unary_union([shape(f['geometry']).buffer(0) for f in zones['features'] if f['properties']['zone'].endswith(' B')]).buffer(0.0004).buffer(-0.0004)
bins=[0,.05,.15,.30,.45,1.01]; cols=['#F4EFE6','#EBCB9E','#DE9A5B','#C0602B','#8A3416']
labels=['under 5%','5–15%','15–30%','30–45%','45% or more']
fig,ax=plt.subplots(figsize=(9,9.4),dpi=300)
for f in hexes['features']:
    p=f['properties']; g=shape(f['geometry'])
    if p.get('n'):
        c=cols[np.digitize(p['bld'],bins)-1]; poly(ax,g,fc=c,ec='white',lw=1.2)
    else:
        pass
poly(ax,allz.buffer(0.0002),fc='none',ec=INK,lw=1.6)
poly(ax,boro,fc='none',ec=INK,lw=2.2,ls=(0,(4,2)))
b=allz.bounds; ax.set_xlim(b[0]*k-0.002,b[2]*k+0.002); ax.set_ylim(b[1]-0.002,b[3]+0.002)
ax.set_aspect('equal'); ax.axis('off')
# borough label
c=boro.representative_point(); ax.annotate('Former\nBorough',(c.x*k,c.y),xytext=(b[2]*k-0.035,c.y-0.035),fontsize=22,color=INK,ha='left',
    arrowprops=dict(arrowstyle='-',color=INK,lw=1.2))
# scale bar 1 mile
mi=1/69.0/ (1)  # deg lat per mile ~ 1/69; x already scaled by cos
x0=b[0]*k+0.004; y0=b[1]+0.002
ax.plot([x0,x0+mi],[y0,y0],color=INK,lw=3); ax.text(x0+mi/2,y0+0.0025,'1 mile',ha='center',fontsize=22,color=INK)
from matplotlib.patches import Patch
h=[Patch(fc=c,ec='#999',lw=.5,label=l) for c,l in zip(cols,labels)]+[Patch(fc='white',ec='#999',lw=.5,label='blank: under 10 homes')]
ax.legend(handles=h,loc='upper center',bbox_to_anchor=(0.5,0.0),ncol=3,frameon=False,fontsize=22,columnspacing=1.2,handlelength=1.6)
fig.savefig('fig_hexmap.png',bbox_inches='tight',pad_inches=0.05,facecolor='white'); plt.close(fig)

# ---- R-6 histogram
d=pd.read_csv(Z+'data/processed/screening_parcels.csv',low_memory=False)
r6=d[(d.zone=='R-6 T')&(d.has_rules==True)&d.side_min_ft.notna()].side_min_ft.clip(upper=40)
fig,ax=plt.subplots(figsize=(9,4.6),dpi=300)
edges=np.arange(0,41,1)
n,_=np.histogram(r6,edges)
for i,v in enumerate(n):
    lo=edges[i]; c='#B9C2CA' if lo<11 else (ORANGE if lo<15 else NAVY)
    ax.bar(lo+0.5,v,width=0.9,color=c)
for x,t,yy in [(15,'Today: 15 ft',1.0),(11,'What-if: 11 ft',1.0)]:
    ax.axvline(x,color=INK,lw=1.6,ls='--'); 
ax.text(15.3,max(n)*1.0,'Today: 15 ft',fontsize=24,color=INK,va='top')
ax.text(10.7,max(n)*1.0,'What-if: 11 ft',fontsize=24,color=INK,va='top',ha='right')
ax.set_xlim(0,40.5); ax.set_xticks([0,5,10,15,20,25,30,35,40]); ax.set_xticklabels(['0','5','10','15','20','25','30','35','40+'])
ax.set_xlabel('Measured side yard, R-6 homes (ft)',color=MUTED,fontsize=24); ax.set_ylabel('Homes',color=MUTED,fontsize=24)
for s in ['top','right']: ax.spines[s].set_visible(False)
ax.tick_params(colors=MUTED,labelsize=22)
fig.savefig('fig_r6.png',bbox_inches='tight',pad_inches=0.05,facecolor='white'); plt.close(fig)
print('R6 n',len(r6), 'between 11 and 15:',((r6>=11)&(r6<15)).sum())

# ---- schematic lot
fig,ax=plt.subplots(figsize=(9,8),dpi=300)
ax.add_patch(Rectangle((-6,-14),112,12,fc='#E3E6E9',ec='none'))
ax.text(50,-8,'STREET',ha='center',va='center',fontsize=36,color=MUTED)
ax.add_patch(Rectangle((0,0),100,100,fc='white',ec=INK,lw=2.5))
ax.add_patch(Rectangle((10,30),80,40,fc='none',ec='#2E7D4F',lw=2,ls=(0,(5,3))))
ax.add_patch(Rectangle((22,38),36,28,fc='#6E7B85',ec=INK,lw=2))
ax.text(40,52,'House',ha='center',va='center',color='white',fontsize=40,fontweight='bold')
ax.text(89,31,'Buildable',ha='right',va='bottom',color='#2E7D4F',fontsize=34)
def dim(x1,y1,x2,y2,t,tx,ty,ha='center'):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle='<|-|>',mutation_scale=18,color=ORANGE,lw=2.6))
    ax.text(tx,ty,t,fontsize=38,color=INK,ha=ha,va='center',bbox=dict(fc='white',ec='none',pad=1.5))
dim(40,0,40,38,'Front',43,17,'left')
dim(40,66,40,100,'Rear',43,85,'left')
dim(0,42,22,42,'Side',11,57)
dim(58,42,100,42,'Side',79,57)
ax.plot([0,100],[0,0],color=ORANGE,lw=5,solid_capstyle='butt')
ax.set_xlim(-6,106); ax.set_ylim(-15,103); ax.set_aspect('equal'); ax.axis('off')
fig.savefig('fig_lot.png',bbox_inches='tight',pad_inches=0.05,facecolor='white'); plt.close(fig)

import qrcode
q=qrcode.QRCode(border=1,box_size=20,error_correction=qrcode.constants.ERROR_CORRECT_M); q.add_data('https://symym.github.io/Princeton-Zoning-Check/'); q.make()
q.make_image(fill_color=INK,back_color='white').save('qr.png')
