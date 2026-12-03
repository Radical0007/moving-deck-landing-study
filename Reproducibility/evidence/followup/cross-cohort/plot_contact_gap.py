"""Plot closed R03 estimates directly from the exported integer counts."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(ROOT.parent / "plot-cache"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

data = json.loads((ROOT/"LF-R03-A01-J0001"/"metrics.json").read_bytes())
plt.rcParams.update({"font.family":["Microsoft YaHei","DejaVu Sans"],"axes.unicode_minus":False,
                     "font.size":10,"axes.spines.top":False,"axes.spines.right":False})
fig,(left,right)=plt.subplots(1,2,figsize=(9.6,3.85),layout="constrained")
for cohort, color, shape, label in (("C3","#24598a","o","既有 40 个场景"),("R02","#ac5425","s","新 20 个场景")):
    effect=data["full"][cohort]["paired"]["L"]
    values=[100*effect[k]["D"] for k in ("Z","Y")]
    left.plot([0,1],values,marker=shape,color=color,label=label,lw=2.3,ms=7)
    for x,y in enumerate(values):
        left.annotate(f"{y:+g}",(x,y),xytext=(0,7),textcoords="offset points",ha="center",color=color)
left.set(xlim=(-.27,1.27),ylim=(-15,21),xticks=[0,1],xticklabels=["观察期内合格触地","期限内完整着陆"],
         ylabel="匀速预见减完整加速度预见（百分点）",title="同一平台减速条件下")
left.axhline(0,color="0.5",lw=.8);left.grid(axis="y",alpha=.17)
left.legend(loc="lower left",frameon=False,fontsize=8.5)
gap=data["gaps"]["L"];d=data["decomposition"]["Y"]
values=[gap["Y"],gap["Z"],-gap["E"],d["residual"]]
labels=["全体的预见效应差","合格触地的贡献","触地太晚的贡献","匹配后的预见效应差"]
ys=[3,2,1,-.15]
for i,(val,y) in enumerate(zip(values,ys)):
    val*=100
    right.hlines(y,val,0,lw=3,color="#314d63" if i in (0,3) else "#77979d")
    right.plot(val,y,"o",color="#314d63" if i in (0,3) else "#587d84")
    right.annotate(f"{val:+g}",(val,y),xytext=(-7,0),textcoords="offset points",ha="right",va="center")
right.set(yticks=ys,yticklabels=labels,xlim=(-32,1.5),ylim=(-.8,3.65),xlabel="新场景组减既有场景组（百分点）",
          title="两组预见效应的差异")
right.axvline(0,lw=.8,color="0.5");right.axhline(.45,lw=.6,color="0.8");right.tick_params(axis="y",length=0)
right.spines["left"].set_visible(False)
fig.savefig(ROOT/"contact_gap.png",dpi=165,facecolor="white")
plt.close(fig)
