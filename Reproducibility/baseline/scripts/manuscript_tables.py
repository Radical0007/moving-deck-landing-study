"""Regenerate the English and Chinese manuscript table sources from frozen data."""
import argparse, csv, json
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,default=repo/'results'/'manuscript_tables')
out=parser.parse_args().out
(out/'tables').mkdir(parents=True,exist_ok=True)
langs=('en','zh')
res={l:[] for l in langs}
def textrows(name):
    with (repo/'statistics'/name).open(encoding='utf8') as f:return list(csv.DictReader(f))
def table(name,cap1,cap2,head1,head2,body,formats,wide=True):
    for lang,cap,head in zip(langs,[cap1,cap2],[head1,head2]):
        rows=[r[0] if lang=='en' else r[1] for r in body]
        b=['\\begin{table}[!htbp]','\\caption{'+cap+'\\label{tab:'+name+'}}']
        if wide:b+=['\\begin{adjustwidth}{-\\extralength}{0cm}']
        b+=['\\centering\\small','\\setlength{\\tabcolsep}{4pt}','\\begin{tabular*}{\\linewidth}{@{\\extracolsep{\\fill}}'+formats+'@{}}','\\toprule',head+r' \\','\\midrule']
        b+=[' & '.join(r)+r' \\' for r in rows]
        b+=['\\bottomrule','\\end{tabular*}']
        if wide:b+=['\\end{adjustwidth}']
        b+=['\\end{table}']
        f='tables/'+name+('_zh' if lang=='zh' else '')+'.tex'
        (out/f).write_text('\n'.join(b)+'\n',encoding='utf8')
        res[lang].append('\\input{'+f+'}\n')
def tables(name):
    if name=='design':
        history=json.loads((repo/'data/archived/trace_manifest.json').read_text(encoding='utf8'))
        new=textrows('extension_trials.csv')
        def historical(round_id,diagnostic=False):
            return [r for r in history if r['round']==round_id and
                    (round_id!='R111' or r['method'].endswith('K')==diagnostic)]
        def ids(rows):return len({r['base'] for r in rows})
        def combined(round1,round2,measure):return f"{measure(historical(round1))} / {measure(historical(round2))}"
        count_a,flights_a=(combined('R88','R91',m) for m in (ids,len))
        count_b,flights_b=(combined('R108','R109',m) for m in (ids,len))
        count_c,flights_c=(combined('R110','R111',m) for m in (ids,len))
        add_d=f"+{len(historical('R111',True))}"
        reference=[r for r in new if r['config']=='Baseline']
        c3,flights3=str(ids(reference)),str(len(reference))
        sensitivity=f"+{len(new)-len(reference)}"
        rows=[
        (['A1 / A2',count_a,flights_a,r'$t_R$','Fit history / propagation'],['A1 / A2',count_a,flights_a,r'$t_R$','拟合历史 / 预测传播']),
        (['B0 / B1',count_b,flights_b,r'$t_B$','Approach and descent policies'],['B0 / B1',count_b,flights_b,r'$t_B$','进近与下降预测策略']),
        (['C1 / C2',count_c,flights_c,r'$t_B$','Motion by preview'],['C1 / C2',count_c,flights_c,r'$t_B$','运动与预测策略交互']),
        (['D','(C2)',add_d,r'$t_B$','Future drive command'],['D','(C2)',add_d,r'$t_B$','未来驱动指令']),
        (['C3',c3,flights3,r'$t_B$','Independent confirmation'],['C3',c3,flights3,r'$t_B$','独立确认']),
        (['S1--S6','(C3 subset)',sensitivity,r'$t_B$','Supervisor sensitivity'],['S1--S6','(C3 子集)',sensitivity,r'$t_B$','监督参数敏感性'])]
        table(name,'Allocation of simulated flights. Parentheses identify reused scenarios.','仿真航次分配。括号标出复用场景。','Study & Scenarios & Flights & Branch & Intervention','实验 & 场景数 & 航次数 & 分支 & 干预因素',rows,'lrrll')
    elif name=='confirmation':
        effects={r['effect']:r for r in textrows('extension_effects.csv') if r['cohort']=='C3'}
        rows=[]
        for key,lab in [('delta_N',r'$\delta_N$'),('delta_L',r'$\delta_L$'),('Delta',r'$\Delta$')]:
            r=effects[key]
            f=lambda field: ('%.2f'%float(r[field])).rstrip('0').rstrip('.')
            arr=[lab,f('mean_pp'),f"[{f('lower_pp')}, {f('upper_pp')}]",'/'.join(r[k] for k in ['positive','negative','tied']),f"[{f('loo_lo_pp')}, {f('loo_hi_pp')}]"]
            rows.append((arr,arr))
        table(name,'Paired C3 estimates in percentage points. Leave-one-out limits span all scenario deletions.','C3 配对效应（百分点）。最后一列为逐一删除场景后的估计范围。','Effect & Mean & 95\\% interval & Positive / negative / tied & Leave-one-out','效应 & 均值 & 95\\% 区间 & 正 / 负 / 持平 & 留一范围',rows,'lrrrr')
    elif name=='f2':
        rows=[]
        for r,a,b in zip(textrows('historical_F2_counts.csv')[:4],['Position margin only','Speed only','Position and speed','Age only'],['仅位置裕量','仅速度','位置与速度','仅观测年龄']):
            n=[r[k] for k in ('first_exits','last_exits','all_events','unique_flights')]
            rows.append(([a,*n],[b,*n]))
        table(name,'Descent exits in the 378 historical F2 flights. A flight may contribute to several rows in the last column. No exit involved observation age.','历史 378 次 F2 航次中的下降退出。同一航次可计入末列的不同行。所有退出均未触发观测年龄条件。','Trigger & First exit & Last exit & All exits & Flights with trigger','触发条件 & 首次退出 & 末次退出 & 全部退出 & 涉及航次',rows,'lrrrr')
    else:raise ValueError(name)

for name in ('design','confirmation','f2'):
    tables(name)
