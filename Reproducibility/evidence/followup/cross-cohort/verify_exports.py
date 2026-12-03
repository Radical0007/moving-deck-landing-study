"""Check completed exports in integer arithmetic, without opening flight archives."""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
JOB = ROOT / "LF-R03-A01-J0001"


def read(name):
    return json.loads((JOB / name).read_bytes())


def emit(path, obj):
    value = (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf8")
    if path.exists():
        assert path.read_bytes() == value
    else:
        with path.open("xb") as f:
            f.write(value)


def verify():
    events = read("events.json")
    m = read("metrics.json")
    b = read("blind_matching.json")
    assert sha256((JOB/"blind_matching.json").read_bytes()).hexdigest() == read("before_outcomes.json")["matching_sha256"]
    groups = defaultdict(dict)
    for r in events:
        assert r["Y"] == r["Z"] - r["E"] - r["U"]
        groups[r["cohort"], r["base"], r["schedule"]][r["arm"]] = r
    assert len(groups) == 120 and len(events) == 480
    pairs = []
    grid = {}
    symbols = {"TIMELY": "T","LATE":"E","NONE":"-","UNQUALIFIED":"X"}
    for (c, i, s), arms in groups.items():
        line = "".join(symbols[arms[a]["category"]] for a in ("NC","NV","LC","LV"))
        grid.setdefault((c,i), {})[s] = line
        for motion in "NL":
            v, acc = [arms[motion+a] for a in ("V","C")]
            pairs.append(dict(cohort=c,base=i,schedule=s,motion=motion,
                              V=v["case"],C=acc["case"],category=[v["category"],acc["category"]],
                              contact=[v["contact_tick"],acc["contact_tick"]],delta={k:v[k]-acc[k] for k in ("Y","Z","E","U")}))
    def effect(c, k, ids=None):
        diff=[p["delta"][k] for p in pairs if p["cohort"]==c and p["motion"]=="L" and (ids is None or p["base"] in ids)]
        return Fraction(sum(diff),len(diff))
    edges={int(r):{e[2] for e in v} for r,v in b["edges"].items()}
    matched=dict(b["pairs"])
    inv={v:k for k,v in matched.items()}
    assert len(inv)==len(matched)
    for r,c in matched.items():
        assert c in edges[r]
        assert all(abs(b["margins"]["C3"][str(c)][s]["M"]-b["margins"]["R02"][str(r)][s]["M"])<=60 for s in ("EE","LL"))
    # An explicit vertex cover of the same size certifies maximum cardinality.
    seen_r=set(edges)-set(matched)
    seen_c=set()
    pending=list(seen_r)
    while pending:
        r=pending.pop()
        for c in edges[r]-seen_c:
            if matched.get(r)==c:
                continue
            seen_c.add(c)
            if c in inv and inv[c] not in seen_r:
                seen_r.add(inv[c])
                pending.append(inv[c])
    cover_left=set(edges)-seen_r
    assert all(r in cover_left or c in seen_c for r,adj in edges.items() for c in adj)
    assert len(cover_left)+len(seen_c)==len(matched)
    exact={}
    for k in ("Y","Z","E","U"):
        c,r,cm,rm=effect("C3",k),effect("R02",k),effect("C3",k,set(inv)),effect("R02",k,set(matched))
        gap=r-c
        comp=r-rm+cm-c
        residual=rm-cm
        assert gap==comp+residual and abs(m["gaps"]["L"][k]-float(gap))<1e-12
        assert abs(m["decomposition"][k]["composition"]-float(comp))<1e-12
        assert abs(m["decomposition"][k]["residual"]-float(residual))<1e-12
        exact[k]=dict(gap=str(gap),composition=str(comp),residual=str(residual))
    lines={c:[] for c in ("C3","R02")}
    max_distance=0
    for (c,i),ss in sorted(grid.items()):
        mv=b["margins"][c][str(i)]
        row=[str(i),str(mv["EE"]["M"]),str(mv["LL"]["M"]),ss["EE"],ss["LL"]]
        if c=="R02":
            other=matched.get(i)
            row.append(str(other) if other is not None else "-")
            if other is not None:
                cv=b["margins"]["C3"][str(other)]
                max_distance=max(max_distance,*[abs(cv[s]["M"]-mv[s]["M"]) for s in ("EE","LL")])
        lines[c].append(" ".join(row))
    summary=dict(exact_L_effect_gaps=exact,case_matrix=lines,edges=sum(map(len,edges.values())),
                 certified_size=len(matched),cover_R=sorted(cover_left),cover_C=sorted(seen_c),max_distance=max_distance,
                 YZEU_checked=len(events),categories=dict(Counter(r["category"] for r in events)))
    emit(ROOT/"paired_contacts.json",pairs)
    emit(ROOT/"independent_export_check.json",summary)
    print(json.dumps({k:v for k,v in summary.items() if k!="case_matrix"}))


if __name__=="__main__":
    verify()
