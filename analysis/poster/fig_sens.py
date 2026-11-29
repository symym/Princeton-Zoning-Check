"""Poster figure fig_r6sens.png from out/r6_sweep.json (run sweep.js first)."""
import json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
for f in fm.findSystemFonts():
    if 'Carlito' in f: fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':'Carlito'})
INK='#1F2D3A'; MUTED='#5B6670'; NAVY='#173E5C'; ORANGE='#C8601A'
import os, pathlib; os.chdir(pathlib.Path(__file__).resolve().parent / 'out')
d=json.load(open('r6_sweep.json'))
x=[o['sy'] for o in d]; b=[100*o['bld'] for o in d]; s=[100*o['side'] for o in d]
fig,ax=plt.subplots(figsize=(9,5.2),dpi=300)
ax.plot(x,b,color=NAVY,lw=4,label='Any building standard')
ax.plot(x,s,color='#9AA6B0',lw=3,ls='--',label='Side-yard standard only')
for sy,lab,dy in [(15,'Current 15 ft: 29%',3),(11,'Scenario 11 ft: 13%',3)]:
    o=[q for q in d if q['sy']==sy][0]; v=100*o['bld']
    ax.plot([sy],[v],'o',ms=16,color=ORANGE if sy==11 else NAVY,zorder=5)
    ax.annotate(lab,(sy,v),xytext=(sy+0.6,v-1.5),ha='left',va='top',fontsize=24,color=INK)
ax.set_xlim(5,20); ax.set_ylim(0,60); ax.set_xticks([5,10,15,20])
ax.set_xlabel('Required minimum side yard (ft)',fontsize=26,color=MUTED)
ax.set_ylabel('R-6 parcels flagged (%)',fontsize=26,color=MUTED)
ax.tick_params(colors=MUTED,labelsize=24)
for sp in ['top','right']: ax.spines[sp].set_visible(False)
ax.legend(frameon=False,fontsize=22,loc='upper left')
fig.savefig('fig_r6sens.png',bbox_inches='tight',pad_inches=0.05,facecolor='white')
