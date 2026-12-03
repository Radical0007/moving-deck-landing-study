"""Build the typeset supporting tables from the per-flight and per-scenario exports."""
import argparse, csv, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def rows(name):
    with (ROOT/'statistics'/(name+'.csv')).open(encoding='utf8') as f:return list(csv.DictReader(f))
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,required=True)
out=parser.parse_args().out
out.mkdir(parents=True,exist_ok=True)
shutil.copy2(ROOT/'figures/figS1_control.pdf',out)
arms=rows('extension_arms');effects=rows('extension_effects')
cohorts=list(dict.fromkeys(r['cohort'] for r in arms))
def number(x):return f"{float(x):.2f}".rstrip('0').rstrip('.')
def effect(r):return number(r['mean_pp'])+' ['+number(r['lower_pp'])+', '+number(r['upper_pp'])+']'
def table(head,body,cols):
    result=[r'\begin{center}\small\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}'+cols+r'@{}}\toprule',' & '.join(head)+r' \\\midrule']
    for r in body:result.append(' & '.join(map(str,r))+r' \\')
    result.append(r'\bottomrule\end{tabular*}\end{center}')
    return '\n'.join(result)
parts=[r"""\documentclass[10pt,a4paper]{article}
\usepackage[margin=23mm]{geometry}
\usepackage{booktabs,graphicx,amsmath}
\usepackage[T1]{fontenc}
\usepackage{newpxtext,newpxmath}
\setlength{\parindent}{0pt}\setlength{\parskip}{5pt}
\begin{document}
{\LARGE\bfseries Supporting information\par}
{\large Forecast Accuracy and Landing Completion on a Moving Deck under Intermittent Observations\par}
\section*{S1. Assigned outcomes and paired effects}
C3 includes 40 new scenarios. The reference and sensitivity settings use the first 20 of these scenarios. Each contributes both outage schedules to each arm. N and L denote nominal and transition motion. C and V denote constant-acceleration and constant-velocity preview. A completion includes true qualified contact, rotor spin-down and supported rest by the deadline.

\textbf{Table S1.} Completed flights in each assigned arm. The denominator applies to each of the four columns.""",
table(['Setting','Scenarios','Denominator','NC','NV','LC','LV'],[[c,next(r['scenarios'] for r in arms if r['cohort']==c),next(r['trials'] for r in arms if r['cohort']==c),*[next(r['completed'] for r in arms if r['cohort']==c and r['arm']==a) for a in ('NC','NV','LC','LV')]] for c in cohorts],'lrrrrrr'),
r"""\textbf{Table S2.} Paired differences and whole-scenario 95\% percentile intervals, in percentage points. Signs count positive, negative and tied scenario interactions.""",
table(['Setting',r'$\delta_N$',r'$\delta_L$',r'$\Delta$','Signs'],[[c,*[effect(next(r for r in effects if r['cohort']==c and r['effect']==k)) for k in ('delta_N','delta_L','Delta')],'/'.join(next(r for r in effects if r['cohort']==c and r['effect']=='Delta')[k] for k in ('positive','negative','tied'))] for c in cohorts],'lrrrr'),
r"""S1 and S2 use position gates of 0.16 and 0.20 m. S3 and S4 use deadlines of 11 and 13 s. S5 and S6 use recovery and re-entry heights of 0.60 and 0.80 m. The reference uses a 0.18 m gate, a 12 s deadline and a 0.70 m recovery height. First-descent entry altitude and true contact qualification are fixed in all conditions.
\newpage
\section*{S2. Contact and exposure by arm}
\textbf{Table S3.} No contact and late qualified contact are flight counts. Exits count descent-to-recovery events. Contact time and time margin are means conditional on qualified contact. Margin is the last feasible contact time minus the first qualified contact time. Exposure counts flights in which the assigned preview ran after branching.""",
table(['Setting','Arm','No contact','Late','Exits','Qualified $n$','Contact (s)','Margin (s)','Exposed','F4'],[[r['cohort'],r['arm'],r['no_contact'],r['late'],r['exits'],r['contact_n'],f"{float(r['mean_qualified_contact_s']):.3f}",f"{float(r['mean_contact_margin_s']):+.3f}",r['exposed'],r['F4']] for r in arms],'llrrrrrrrr'),
r"""Additional arm-level columns in the CSV provide denominators, rates, completion intervals, post-branch exits, position/speed tracking errors, time above the margin and solver counts. A blank contact time denotes the absence of a qualified contact. The F4 witness was C3-15, S2, EE, LC. Its first contact was on the top surface at 10.4875 s with true offset 0.181636 m.
\newpage
\section*{S3. Matched control and supervisor updates}
\includegraphics[width=\linewidth]{figS1_control.pdf}

\textbf{Figure S1.} Longitudinal command and estimated position margin for three transition arms. Each column uses the same mission clock. The traces start at or shortly before the branch and end at the final available outer-loop update. The dashed horizontal threshold applies to the position margin. S-04 LL was repaired by command-aware preview. In S-04 EE the command-aware arm left descent and made no contact. S-09 EE contacted late with both acceleration and command-aware preview.

\textbf{Table S4.} Disjoint exit masks within the historical F2 flights. First and last refer to a single exit per flight. A flight can appear under several masks in the final column.""",
table(['Trigger','First','Last','All exits','Distinct flights'],[[{'position':'Position only','speed':'Speed only','position+speed':'Position and speed','age':'Age only'}[r['trigger']],r['first_exits'],r['last_exits'],r['all_events'],r['unique_flights']] for r in rows('historical_F2_counts')[:4]],'lrrrr'),
r"""No event involved age together with another condition. The event table includes the active mask, measurement age, mission time, remaining time, estimated margin, speed, uncertainty, flight ID and event ordinal. Raw rotor commands and post-step vehicle and deck states are available in the trajectory archives.
\end{document}"""]
(out/'Supplement.tex').write_text('\n\n'.join(parts),encoding='utf8')

