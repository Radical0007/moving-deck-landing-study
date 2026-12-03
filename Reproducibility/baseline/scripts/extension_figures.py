"""Render the paired sensitivity estimates and archived control/guard witnesses."""
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

import generate_figures as g

STATS = g.REPRO / "statistics"
g.FILENAMES.extend(["fig6_sensitivity", "figS1_control"])
SETTINGS = ["Baseline", "S1", "S2", "S3", "S4", "S5", "S6"]
LABELS = ["Reference", "Gate 0.16 m", "Gate 0.20 m", "Deadline 11 s", "Deadline 13 s",
          "Recovery 0.60 m", "Recovery 0.80 m"]


def rows(name):
    with (STATS / name).open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def forest():
    data = {(r["cohort"], r["effect"]): r for r in rows("extension_effects.csv")}
    fig, axes = plt.subplots(1, 3, figsize=(7.30, 3.14), sharey=True)
    fig.subplots_adjust(left=.162, right=.98, top=.85, bottom=.22, wspace=.12)
    specs = [("delta_N", "Nominal", "s", g.COLOR["C"]),
             ("delta_L", "Phase transition", "^", g.COLOR["V"]),
             ("Delta", "Interaction", "D", g.INK)]
    for i, (ax, (effect, title, marker, color)) in enumerate(zip(axes, specs)):
        g.style(ax, grid="x")
        ax.axvline(0, c=g.ALERT, lw=.75, ls=(0,(3,3)), zorder=1)
        ax.set_title(f"({chr(97+i)})  {title}", loc="left", fontsize=10, fontfamily="STIXGeneral", fontweight="bold", pad=10)
        for y, setting in enumerate(SETTINGS):
            r = data[setting, effect]
            m, lo, hi = map(float, (r["mean_pp"], r["lower_pp"], r["upper_pp"]))
            ax.errorbar(m,y,xerr=[[m-lo],[hi-m]],fmt=marker,color=color,
                        ms=4.1,lw=1.25,capsize=2.7,mfc="white" if y==0 else color, zorder=2)
        ax.set(xlim=(-62.5,65), xticks=[-50,-25,0,25,50], ylim=(6.6,-.6))
        ax.set_yticks(range(len(SETTINGS)),LABELS)
        ax.tick_params(axis="y",length=0)
        ax.spines["left"].set_visible(False)
        ax.axhline(.5,c=g.RULE,lw=.55,zorder=0)
    fig.supxlabel("Paired change in completion (percentage points)",y=.04,fontsize=8)
    g.save(fig,6)


def witnesses():
    data=rows("historical_control_timeseries.csv")
    fig, axs=plt.subplots(2,3,figsize=(7.30,3.85), sharex="col")
    fig.subplots_adjust(left=.09,right=.985,top=.81,bottom=.14,wspace=.22,hspace=.25)
    for col,(base,sched,title) in enumerate([("111204","LL","S-04 LL"),("111204","EE","S-04 EE"),("111209","EE","S-09 EE")]):
        for suffix,style,color in [("C","-",g.COLOR["C"]),("V",(0,(4,2)),g.COLOR["V"]),("K",(0,(1.5,1.5)),g.COLOR["K"])]:
            sub=[r for r in data if r["base"]==base and r["schedule"]==sched and r["arm"]=="L"+suffix]
            assert sub, (base,sched,suffix)
            t=np.array([float(r["tick"])/240 for r in sub])
            for row,field in enumerate(["ux","margin"]):
                ax=axs[row,col]
                ax.plot(t,[float(r[field]) for r in sub],c=color,ls=style,lw=1.05)
        for row,ax in enumerate(axs[:,col]):
            g.style(ax); ax.set_xlim(7,12)
            if col: ax.tick_params(labelleft=False)
            if row==0: ax.set_title(f"({chr(97+col)})  {title}",loc="left",fontsize=10,fontfamily="STIXGeneral",fontweight="bold",pad=4)
            else: ax.axhline(.18,color=g.ALERT,ls=(0,(5,3)),lw=.8)
    for row in range(2):
        lo=min(ax.get_ylim()[0] for ax in axs[row]);hi=max(ax.get_ylim()[1] for ax in axs[row])
        for ax in axs[row]: ax.set_ylim(lo,hi)
    axs[0,0].set_ylabel("Command $u_x$ (m/s²)")
    axs[1,0].set_ylabel("Position margin (m)")
    fig.supxlabel("Mission time (s)",y=.03,fontsize=8)
    handles=[Line2D([],[],c=g.COLOR[k],ls=l,label=g.P[k],lw=1.4) for k,l in [("C","-"),("V","--"),("K",":")]]
    handles.append(Line2D([],[],c=g.ALERT,ls="--",label="Entry / exit threshold",lw=.85))
    fig.legend(handles=handles,loc="upper center",bbox_to_anchor=(.5,1.01),frameon=False,ncol=4,fontsize=8)
    g.save(fig,7)


if __name__ == "__main__":
    forest()
    witnesses()
