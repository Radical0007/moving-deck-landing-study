"""Render the three manuscript figures from fixed evidence objects."""
import os
from pathlib import Path

PALETTE = {"C": "#435d76", "V": "#b35d2b", "K": "#007f77", "ink": "#172e42"}
OUT = Path(__file__).resolve().parents[1] / "build" / "figures"
os.environ.setdefault("MPLCONFIGDIR", str(OUT.parent / "mplconfig"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.titleweight": "bold",
                     "text.color": PALETTE["ink"], "axes.labelcolor": PALETTE["ink"],
                     "axes.edgecolor": "#9aa9b4", "svg.fonttype": "none"})


def save(fig, name):
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=190, facecolor="white")
    plt.close(fig)


def clean(ax, axes="y"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis=axes, color="#dde6ec", linewidth=.7)


def box(ax, x, y, w, h, label, fill="#edf4f7", size=10):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012",
                               facecolor=fill, edgecolor="#b8c7d0", linewidth=.9))
    ax.text(x+w/2, y+h/2, label, va="center", ha="center", fontsize=size)


def arrow(ax, a, b, color="#567486"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=13, color=color, linewidth=1.25))


def figure1(contract):
    fig, axs = plt.subplots(2, 2, figsize=(13, 7.55), layout="constrained")
    titles = ("A  Simulation and measurement", "B  Supervision and recovery",
              "C  Contact and complete-task clock", "D  Interventions from a verified common state")
    for ax, title in zip(axs.ravel(), titles):
        ax.set(xlim=(0, 1), ylim=(0, 1))
        ax.set_axis_off()
        ax.set_title(title, loc="left", pad=12)
    ax = axs[0, 0]
    ax.add_patch(Rectangle((.12,.39),.30,.05,fc="#8fa9b9",ec="#456678",lw=1))
    ax.plot([.07,.63],[.32,.32],lw=3,color="#aac1cd")
    arrow(ax,(.20,.26),(.58,.26))
    ax.text(.37,.18,"Single-axis deck motion (+x)",ha="center",fontsize=9)
    ax.plot([.16,.35],[.71,.71],color=PALETTE["ink"],lw=3)
    ax.scatter([.16,.35],[.71,.71],color="#658997",s=90,zorder=5)
    ax.add_patch(Rectangle((.222,.675),.065,.066,fc="#6b90a1",ec=PALETTE["ink"]))
    ax.text(.255,.84,"CF2X",ha="center",weight="bold")
    arrow(ax,(.255,.66),(.27,.50),PALETTE["K"])
    ax.text(.29,.58,"Relative position",fontsize=9)
    box(ax,.64,.58,.31,.28,f'Physics {contract["rates_Hz"]["physics"]} Hz\nMeasurement opportunities\nat {contract["rates_Hz"]["measurement"]} Hz\nNoise SD 0.015 m per axis',size=9)
    box(ax,.64,.26,.31,.24,f'Inner loop {contract["rates_Hz"]["inner"]} Hz\nOuter MPC {contract["rates_Hz"]["outer"]} Hz\n{contract["MPC_nodes"]} forecast nodes',size=9)
    ax.text(.09,.06,"Prescribed gaps withhold target releases.",fontsize=9)

    ax = axs[0, 1]
    box(ax,.028,.59,.307,.31,"From 3 s\nposition + 2σ ≤ 0.18 m\nspeed ≤ 0.30 m/s\nage ≤ 0.75 s",size=9.5)
    box(ax,.38,.67,.24,.16,"Approach / hold",size=9)
    box(ax,.72,.67,.24,.16,"Descend",size=9)
    arrow(ax,(.33,.75),(.38,.75))
    arrow(ax,(.62,.74),(.72,.74))
    ax.text(.67,.89,"60 valid ticks and",ha="center",fontsize=8.5)
    ax.text(.68,.85,"reference ≥ 0.70 m",ha="center",fontsize=8.5)
    box(ax,.69,.28,.28,.17,"Recovery reference\ntoward 0.70 m",fill="#fff3e7",size=9)
    arrow(ax,(.77,.66),(.77,.46))
    ax.text(.755,.54,"Loss",fontsize=8,ha="right")
    arrow(ax,(.91,.46),(.91,.66))
    ax.text(.892,.548,"Both checks",fontsize=8,ha="right")
    ax.text(.045,.35,"An invalid update clears eligibility time.\nThe reference moves at up to 0.25 m/s.\nActual altitude is a separate physical state.",
            fontsize=9,va="center",linespacing=1.4)

    ax = axs[1, 0]
    ax.text(.035,.87,"Latest sequence that can finish at 12 s",fontsize=10,weight="bold")
    rows = [("State 2724","First raw contact, qualified at this event"),
            ("Commands 2724–2759","36-step spin-down"),
            ("Command 2760","First zero-RPM command"),
            ("State 2761","First counted support state"),
            ("State 2880","120th supported state and task deadline")]
    for i,(clock,event) in enumerate(rows):
        y=.73-i*.125
        ax.plot([.034,.96],[y-.048,y-.048],color="#d3dfe6",lw=.65)
        ax.text(.045,y,clock,fontsize=9,weight="bold",va="center")
        ax.text(.45,y,event,fontsize=8.8,va="center")
    ax.text(.035,.085,"Command at index k produces post-step state k+1.",fontsize=8.7)

    ax = axs[1, 1]
    box(ax,.03,.74,.30,.14,"Measured recovery\nshared prefix",size=9)
    box(ax,.37,.74,.23,.14,"tD: first descent\npre-operator applied",size=9)
    box(ax,.64,.74,.33,.14,"tB: next outer update\nintervention starts",size=9)
    arrow(ax,(.33,.81),(.37,.81))
    arrow(ax,(.60,.81),(.64,.81))
    options = [("R108/R109  Stage","C→C vs C→V, V→V vs V→C","Common within each pre-policy pair"),
               ("R110  Motion","Nominal or transition × C/V","Common across the four-arm block"),
               ("R111  Diagnostic","Nominal or transition × C/V/K","Common across the six-arm block")]
    for y,(label,value,common) in zip((.53,.34,.15),options):
        ax.text(.035,y+.072,label,va="center",weight="bold",fontsize=9)
        box(ax,.39,y,.58,.14,value+"\n"+common,fill="#e9f4f3" if "R111" in label else "#edf4f7",size=8.8)
    ax.text(.035,.028,"K alone has the known drive command.",fontsize=8.7)
    save(fig,"figure1_task_design")


def bars_cv(ax, method, label):
    for x,variant in enumerate(("N","L")):
        for model,j in (("C",-.145),("V",.145)):
            d=method[variant+model]
            value=d["success"]/d["n"]
            b=ax.bar(x+j,value,.26,color=PALETTE[model])
            ax.bar_label(b,labels=[f'{d["success"]}/{d["n"]}'],padding=4,fontsize=9)
    ax.set_xticks([0,1],["Nominal N","Transition L"])
    ax.set(ylim=(0,1.04),ylabel="Complete landing fraction",title=label)
    clean(ax)


def figure2(r110,r111):
    fig, ax=plt.subplots(2,2,figsize=(12,7.8),layout="constrained")
    bars_cv(ax[0,0],r110["methods"],"A  Motion experiment")
    bars_cv(ax[0,1],r111["methods"],"B  Diagnostic cohort, legal arms")
    ax[0,0].legend(handles=[Rectangle((0,0),1,1,color=PALETTE[m],label=f"{m} preview") for m in ("C","V")],
        loc="upper center",ncol=2,frameon=False)
    a=ax[1,0]
    a.set_title("C  Individual identity interactions")
    a.axhline(0,color="#81939d",lw=1)
    for rec,key,color,text,offset in ((r110,"Delta","#456677","Motion experiment",-.12),
                                      (r111,"legal_interaction","#008c83","Diagnostic cohort",.12)):
        s=rec["statistics"]
        rows=s["identities"] if key=="Delta" else s["rows"]
        a.scatter([i+offset for i in range(1,11)],[100*r[key] for r in rows],marker="o" if key=="Delta" else "D",
                   c=color,edgecolors="white",linewidths=.65,s=65,alpha=.89,label=text)
    a.set(xticks=list(range(1,11)),xlabel="Index in each cohort's roster",ylabel="(LV − LC) − (NV − NC), pp",ylim=(-8,165))
    a.legend(loc="upper right",frameon=False,fontsize=9)
    clean(a)
    a=ax[1,1]
    a.set_title("D  Identity-average interaction")
    a.axvline(0,color="#81939d",lw=1)
    for at,rec,key,color in ((1,r110,"Delta","#456677"),(0,r111,"legal_interaction","#008c83")):
        s=rec["statistics"]
        d=100*s["mean"][key]
        lo,hi=[100*x for x in s["descriptive_intervals_95"][key]]
        a.errorbar(d,at,xerr=[[d-lo],[hi-d]],fmt="o",color=color,capsize=4,markersize=7,elinewidth=2)
        a.text(hi+2,at,f"{d:.0f} [{lo:.0f}, {hi:.0f}]",va="center",fontsize=9)
    a.set(xlim=(-6,95),ylim=(-.6,1.55),yticks=[0,1],yticklabels=["Diagnostic","Motion"],
           xlabel="Percentage points (frozen 95% descriptive intervals)")
    clean(a)
    save(fig,"figure2_motion_interaction")


def figure3(r111,opportunities,traces):
    fig=plt.figure(figsize=(14,9.8),layout="constrained")
    grid=fig.add_gridspec(2,2,height_ratios=[1,2.05])
    a,b=(fig.add_subplot(grid[0,j]) for j in (0,1))
    left=grid[1,0].subgridspec(2,2,width_ratios=[5.2,1],height_ratios=[5,1.25])
    c=fig.add_subplot(left[0,0])
    verdict=fig.add_subplot(left[0,1],sharey=c)
    legend=fig.add_subplot(left[1,:])
    legend.axis("off")
    verdict.axis("off")
    a.set_title("A  Fixed same-input prediction loss",loc="left")
    b.set_title("B  Complete tasks",loc="left")
    for x,variant in enumerate(("NC","NK","LC","LK")):
        for i,m in enumerate(("C","V","K")):
            loss=r111["prediction"][variant]["120"]["model_metrics"][m]["normalized"]
            point=x+(i-1)*.22
            a.scatter(point,loss,color=PALETTE[m],s=48,marker="D" if m=="K" else "o",zorder=3)
            a.annotate(f"{loss:.4f}",(point,loss),xytext=(0,6),textcoords="offset points",ha="center",fontsize=7)
    a.set(yscale="log",ylim=(.001,.6),ylabel="Normalized loss at 0.5 s",xticks=list(range(4)),
          xticklabels=["Nominal C\ninput","Nominal K\ninput","Transition C\ninput","Transition K\ninput"])
    a.text(.98,.95,"115 common landmarks per source",transform=a.transAxes,ha="right",va="top",fontsize=8)
    for x,variant in enumerate(("N","L")):
        for i,m in enumerate(("C","V","K")):
            tot=r111["methods"][variant+m]
            h=b.bar(x+(i-1)*.23,tot["success"],.20,color=PALETTE[m],hatch="//" if m=="K" else None)
            b.bar_label(h,labels=[f'{tot["success"]}/{tot["n"]}'],padding=3,fontsize=9)
    b.set(xticks=[0,1],xticklabels=["Nominal","Transition"],ylim=(0,20.5),yticks=[0,5,10,15,20],ylabel="Successful landings")
    b.legend(handles=[Rectangle((0,0),1,1,color=PALETTE[m],label=label,hatch="//" if m=="K" else None)
                       for m,label in (("C","C: acceleration"),("V","V: velocity"),("K","K: privileged command"))],
             loc="upper center",fontsize=8,frameon=False,ncol=3)
    for axis in (a,b):
        clean(axis)

    c.set_title("C  Five observed repair opportunities",loc="left")
    for i,row in enumerate(opportunities):
        c.scatter(row["tB"]/240,i,marker="s",c="#788a99",s=25)
        for model,dy in (("C",-.17),("V",0.),("K",.17)):
            m=row["actual"]["L"+model]
            for t in m["exits"]:
                if t>=row["tB"]:
                    c.scatter(t/240,i+dy,marker="x",c=PALETTE[model],s=35)
            tick=m["score"]["contact_tick"]
            if tick is not None:
                c.scatter(tick/240,i+dy,marker="o",edgecolors=PALETTE[model],
                       facecolors=PALETTE[model] if m["score"]["success"] else "white",s=37)
        verdict.text(.02,i,"Repaired" if row["actual"]["LK"]["score"]["success"] else "Persistent",
                     transform=verdict.get_yaxis_transform(),va="center",fontsize=8.5)
    c.set(yticks=list(range(len(opportunities))),yticklabels=[f'{r["base"]} {r["contract"]}' for r in opportunities],
          xlabel="Time (s)",xlim=(7,12.04),ylim=(-.85,len(opportunities)-.4),xticks=list(range(7,13)))
    c.axvline(2724/240,color="#768793",ls="--",lw=.9)
    c.axvline(12,color="#263f54",lw=.95)
    c.annotate("11.35 s",xy=(2724/240,-.60),xytext=(-3,0),textcoords="offset points",
               ha="right",va="center",fontsize=8,color="#486375")
    c.annotate("12 s",xy=(12,-.60),xytext=(-2,0),textcoords="offset points",ha="right",va="center",fontsize=8)
    c.invert_yaxis()
    verdict.set_title("K result",fontsize=9,loc="left")
    legend.legend(handles=[Line2D([0],[0],marker="o",ls="",color=PALETTE[m],label=m) for m in ("C","V","K")],
                  loc="upper left",ncol=3,fontsize=8.5,frameon=False)
    legend.text(0,.42,"Square: switch. Cross: exit after switch. Circles: actual contact.\nFilled: task completed. Open: late contact.",
                fontsize=8.5,linespacing=1.4)
    clean(c)

    right=grid[1,1].subgridspec(2,1)
    for j,contract in enumerate(("EE","LL")):
        section=right[j].subgridspec(2,1,height_ratios=[3.4,1])
        a,z=fig.add_subplot(section[0,0]),fig.add_subplot(section[1,0])
        source=traces[contract]
        a.set_title(f"D{j+1}  Identity 111204, {contract} contract",loc="left")
        for i,m in enumerate(("C","V","K")):
            trace=source[m]
            a.plot(trace["physical_tick"]/240,trace["actual_z"],color=PALETTE[m],lw=1.55,
                   marker="D" if m=="K" else None,markevery=(75,275),ms=2.3)
            a.plot(trace["inner_tick"]/240,trace["reference_z"],color=PALETTE[m],lw=.9,ls="--",alpha=.85)
            z.step(trace["outer_tick"]/240,.55*trace["eligible"]+i,where="post",color=PALETTE[m],linewidth=1.25)
            for field,marker in (("first_contact","o"),("completion","*")):
                tick=trace[field]
                if tick is not None:
                    a.scatter(tick/240,trace["actual_z"][tick],marker=marker,s=46,color=PALETTE[m],zorder=3)
        tB=source["C"]["tB"]
        for axis in (a,z):
            axis.set_xlim(7.3,12.01)
            axis.axvline(tB/240,color="#697c8c",ls=":",lw=.9)
            axis.axvline(2724/240,color="#9ca8b0",ls=":",lw=.9)
            clean(axis)
        a.set(ylim=(.2,1.12),ylabel="Altitude (m)",xticklabels=[])
        z.set(yticks=[.25,1.25,2.25],yticklabels=["C","V","K"],xlabel="Time (s)",ylabel="Eligible")
        if j==0:
            a.legend(handles=[Line2D([0],[0],color="#345d73",ls="-",label="Actual Z"),
                Line2D([0],[0],color="#345d73",ls="--",label="Reference Z"),
                Line2D([0],[0],color="#345d73",marker="o",ls="",label="Contact"),
                Line2D([0],[0],color="#345d73",marker="*",ls="",label="Complete")],
                ncol=2,fontsize=7,loc="upper right",frameon=True)
    save(fig,"figure3_repair_persistence")
