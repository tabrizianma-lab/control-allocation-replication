"""Stage 8B: diagnostic on frozen synthetic instances, not an independent test."""
import csv
import json
import sys
from datetime import datetime
from itertools import combinations
from pathlib import Path
from time import perf_counter_ns
from run_v2_multiroute import risk, cost, digest, greedy

EPS = 1e-12
EXPECTED = '29bdbf857c124612f6c524c41da812512653e3eaad674bb35aae443637e2d4f6'
ROOT = Path(__file__).resolve().parent / 'experimental_host_aware'


def solve(i, b, lo, swap):
    # Add 1 or 2 at once: maximum positive risk reduction per added cost,
    # then lower added cost and lower resulting mask. On a plateau, optionally
    # take the best strictly improving one-for-one swap, then resume addition.
    m = 0
    while True:
        r = risk(m, i, lo)
        ids = range(len(lo)); unused = [j for j in ids if not m >> j & 1]
        options = []
        for k in (1, 2):
            for group in combinations(unused, k):
                q = m | sum(1 << j for j in group); c = cost(q, i)
                if c <= b:
                    g = r - risk(q, i, lo); d = c - cost(m, i)
                    if g > EPS: options.append((-g/d, d, q))
        if not options and swap:
            for j in ids:
                if not m >> j & 1: continue
                for h in unused:
                    q = m ^ (1 << j) ^ (1 << h); c = cost(q, i)
                    if c <= b:
                        g = r - risk(q, i, lo)
                        if g > EPS: options.append((-g, c, q))
        if not options: return m
        m = min(options)[2]


def main():
    paths = ([Path(sys.argv[1]) / 'multiroute_instances.json'] if len(sys.argv)>1 else
             sorted(ROOT.glob('v2_multiroute_*/multiroute_instances.json'), reverse=True))
    for p in paths:
        instances = json.loads(p.read_text(encoding='utf-8'))
        if digest(instances) == EXPECTED: break
    else: sys.exit('No matching frozen instances file under '+str(ROOT))
    old = list(csv.DictReader((p.parent/'multiroute_allocations.csv').open(encoding='utf-8-sig')))
    ref = {(r['instance'], int(r['budget']), r['method']):r for r in old}
    rows=[]
    for i in instances:
        name=i['id']; lo=[c['bounds'][0] for c in i['controls']]; nom=[c['nominal'] for c in i['controls']]
        for b in range(7):
            t=perf_counter_ns()
            feasible=[(q,cost(q,i),risk(q,i,nom),risk(q,i,lo)) for q in range(1<<len(lo)) if cost(q,i)<=b]
            nr=min(x[2] for x in feasible); wr=min(x[3] for x in feasible)
            ties=[x for x in feasible if abs(x[2]-nr)<EPS]; tw=min(x[3] for x in ties)
            qtie=min((x for x in ties if abs(x[3]-tw)<EPS),key=lambda x:(x[1],x[0]))[0]
            exact_time=perf_counter_ns()-t
            assert abs(wr-float(ref[name,b,'exact_robust']['worst_risk']))<EPS
            for method in ('nominal_robust_tie','greedy_single','greedy_pair','greedy_pair_swap'):
                t=perf_counter_ns()
                if method=='nominal_robust_tie': q=qtie
                elif method=='greedy_single': q=greedy(i,b,lo)
                else: q=solve(i,b,lo,method=='greedy_pair_swap')
                elapsed=exact_time if method=='nominal_robust_tie' else perf_counter_ns()-t
                if method=='greedy_single': assert q==int(ref[name,b,'greedy_robust']['mask'])
                w=risk(q,i,lo); assert cost(q,i)<=b and w>=wr-EPS
                rows.append(dict(instance=name,budget=b,method=method,mask=q,cost=cost(q,i),nominal=risk(q,i,nom),worst=w,exact_worst=wr,gap=w-wr,local_time_ns=elapsed))
    assert len(rows)==252
    counts={m:sum(r['method']==m and r['gap']>EPS for r in rows) for m in sorted({r['method'] for r in rows})}
    out=ROOT/datetime.now().strftime('v2_multiroute_compare_%Y%m%d_%H%M%S_%f'); out.mkdir(exist_ok=False)
    with (out/'comparison.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summary=dict(instances_sha256=EXPECTED,rows=len(rows),positive_gap_counts=counts,selection_digest=digest([{k:v for k,v in r.items() if k!='local_time_ns'} for r in rows]),scope='Diagnostic reuse of nine synthetic instances; timings single-run only.')
    (out/'comparison_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8'); print('OK:',len(rows),'rows'); print(out)


if __name__=='__main__': main()
