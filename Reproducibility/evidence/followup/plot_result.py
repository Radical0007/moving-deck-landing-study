"""Draw the frozen event staircase directly from the exported R01 tick table."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parent
with (ROOT/"LF-R01-A01-J0001"/"interaction_by_tick.csv").open(encoding="utf8") as stream:
    rows=list(csv.DictReader(stream))
t=np.array([int(r["tick"]) for r in rows])/240
plt.rcParams.update({"font.family":["Microsoft YaHei","DejaVu Sans"],"axes.unicode_minus":False,
                     "axes.spines.top":False,"axes.spines.right":False,"font.size":10})
fig,(top,bottom)=plt.subplots(2,1,figsize=(8,6),sharex=True,layout="constrained")
for arm,color,ls,label in (("NC","#205c91","-","名义运动 · 加速度预见"),("NV","#205c91","--","名义运动 · 速度预见"),
                           ("LC","#a54e25","-","减速运动 · 加速度预见"),("LV","#a54e25","--","减速运动 · 速度预见")):
    top.step(t,[int(r[arm]) for r in rows],where="post",color=color,lw=1.8,ls=ls,label=label)
top.set(ylabel="累计完整着陆数（每臂 40 条）",ylim=(0,40))
top.legend(frameon=False,ncol=2,loc="upper left",fontsize=9)
curve=np.array([float(r["B"]) for r in rows])*100
bottom.step(t,curve,where="post",color="#413b72",lw=1.8)
for x,y in ((11,5),(12,32.5),(13,40)):
    bottom.plot(x,y,"o",ms=5,color="#413b72")
    bottom.annotate(f"{y:g}",(x,y),xytext=(3 if x<13 else -4,7),
                    textcoords="offset points",ha="left" if x<13 else "right")
bottom.set(ylabel="运动与预见方式的交互（百分点）",xlabel="在同一条 13 秒原始飞行上采用的评分截止（秒）",
           xticks=np.arange(11,13.01,.25),xlim=(10.98,13.025),ylim=(min(0,curve.min())-3,curve.max()+10))
for ax in (top,bottom):
    ax.grid(axis="y",alpha=.2)
    ax.axvline(12,color="0.7",lw=.8,zorder=0)
fig.savefig(ROOT/"deadline_evidence.png",dpi=170,facecolor="white")
plt.close(fig)
