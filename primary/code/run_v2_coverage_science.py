"""Stage 9. Fixed synthetic protocol. Run beside the two unchanged Stage 8 modules."""
import csv, json, hashlib, math, random, platform, sys, zipfile
from datetime import datetime
from statistics import mean
from pathlib import Path
from time import perf_counter_ns
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import run_v2_multiroute as base
import run_v2_multiroute_compare as comp

EPS=1e-12
METHODS=['Single','Pair','Pair + swap','Nominal (robust tie)','Coverage']
PLAN=dict(primary='Coverage versus Pair + swap: for each independent seed, average baseline risk minus candidate risk over budgets 0..6. Two-sided exact sign test conditional on non-ties; alpha=.05. Tests win/loss balance, not mean improvement.',small='60 distinct seeds: 91000..91059. Independently for each seed draw one size uniformly from (6,3),(8,5),(10,7) with a separate deterministic RNG. Same instance at all seven budgets.',large='Descriptive only: (22,15) and (32,21), 12 distinct seeds per size starting at 92000 and 92100. Budget n//3. No exact or nominal enumeration; report risk, not gaps.',effect='Mean paired improvement and percentile interval (10000 seed-block bootstrap draws, seed 718). Positive favors Coverage. Interpret conditional on this generator. No further significance tests.',algorithm='Single additions only: prioritize positive worst-risk reduction per cost; on ties prefer more newly covered routes per added cost, then cheaper control, then lower ID. Permit zero-risk-gain moves only when they cover new routes. No swaps, no restarts.',scope='Synthetic route-level prevention under fixed box uncertainty only. Timing exploratory, single call per cell, no scalability inference.')
def coverage(i,b,lo):
    q=0; spent=0; routes=[sum(1<<j for j in row) for row in i['routes']]; rr=base.risk(q,i,lo)
    while True:
        opts=[]
        for j,c in enumerate(i['controls']):
            bit=1<<j; d=c['cost']; nxt=q|bit
            if q==nxt or spent+d>b:continue
            nr=base.risk(nxt,i,lo); new=sum(not(q&r) and bool(bit&r) for r in routes); gain=rr-nr
            if gain>EPS or new:opts.append((-round(gain/d,12),-new/d,d,j,nr))
        if not opts:return q
        _,_,d,j,rr=min(opts);q|=1<<j;spent+=d

def signp(w,l):
    n=w+l
    return min(1.,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n)

def main():
    root=Path(__file__).resolve().parent;out=root/'experimental_host_aware'/datetime.now().strftime('v2_science_%Y%m%d_%H%M%S_%f');out.mkdir(parents=True,exist_ok=False)
    def js(name,x):(out/name).write_text(json.dumps(x,indent=2),encoding='utf8')
    def table(name,rows):
        with (out/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in map(Path,[__file__,base.__file__,comp.__file__])};js('protocol.json',dict(plan=PLAN,code_hashes=hashes,python=sys.version,platform=platform.platform(),matplotlib=matplotlib.__version__))
    cases=[(*random.Random(700000+k).choice([(6,3),(8,5),(10,7)]),91000+k) for k in range(60)]+[(n,r,s+k) for n,r,s in [(22,15,92000),(32,21,92100)] for k in range(12)]
    rows=[];blocks=[];instances=[]
    for n,r,s in cases:
        i=base.generate(n,r,s);instances.append(i);small=n<=10;lo=[c['bounds'][0] for c in i['controls']];nom=[c['nominal'] for c in i['controls']]; diff=[]
        if small: enum=[(base.cost(q,i),q,base.risk(q,i,nom),base.risk(q,i,lo)) for q in range(1<<n)]
        for b in (range(7) if small else [n//3]):
            if small:
                f=[x for x in enum if x[0]<=b];opt=min(x[3] for x in f);mn=min(x[2] for x in f);ties=[x for x in f if x[2]<=mn+EPS];mw=min(x[3] for x in ties);qt=min(x for x in ties if x[3]<=mw+EPS)[1]
            scores={}
            for m in METHODS:
                t=perf_counter_ns()
                if m=='Single':q=base.greedy(i,b,lo)
                elif m.startswith('Pair'):q=comp.solve(i,b,lo,m.endswith('swap'))
                elif m=='Coverage':q=coverage(i,b,lo)
                elif small:q=qt
                else:continue
                ns=perf_counter_ns()-t;v=base.risk(q,i,lo);scores[m]=v;cost=base.cost(q,i);assert cost<=b and (not small or v>=opt-EPS)
                rows.append(dict(instance=i['id'],seed=s,n=n,budget=b,method=m,mask=q,cost=cost,risk=v,optimum=opt if small else '',gap=max(0,v-opt) if small else '',solver_ns=ns if m!='Nominal (robust tie)' else ''))
            diff.append(scores['Pair + swap']-scores['Coverage'])
        if small:blocks.append(dict(seed=s,n=n,improvement=mean(diff)))
    assert len(blocks)==60 and len(rows)==2196
    table('allocations',rows);table('paired_seed_effects',blocks);js('instances.json',instances)
    d=[x['improvement'] for x in blocks];w=sum(v>EPS for v in d);l=sum(v< -EPS for v in d);rng=random.Random(718);boot=sorted(mean(rng.choices(d,k=len(d))) for _ in range(10000));stat=dict(seeds=60,wins=w,ties=60-w-l,losses=l,mean_improvement=mean(d),bootstrap_low=boot[249],bootstrap_high=boot[9749],two_sided_sign_p=signp(w,l));table('primary_test',[stat]);js('primary_test.json',stat)
    summary=[];large=[]
    for m in METHODS:
        g=[x['gap'] for x in rows if x['method']==m and x['n']<=10];summary.append(dict(method=m,pairs=len(g),mean_gap=mean(g),max_gap=max(g),nonoptimal=sum(v>EPS for v in g)))
        for n in [22,32]:
            vs=[x['risk'] for x in rows if x['method']==m and x['n']==n];
            if vs:large.append(dict(n=n,method=m,instances=len(vs),mean_risk=mean(vs),risk_below_one=sum(v<1-EPS for v in vs)))
    table('small_quality',summary);table('large_quality',large)
    def save(fig,name):
        for ext in ['pdf','png']:fig.savefig(out/(name+'.'+ext),dpi=350,bbox_inches='tight')
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,3.4));ax.scatter(range(1,61),sorted(d),s=17);ax.axhline(0,color='black',lw=.8);ax.set(xlabel='Synthetic instances ranked by paired improvement',ylabel='Mean risk: Pair + swap minus Coverage');save(fig,'fig1_paired_effect')
    fig,ax=plt.subplots(figsize=(6,3.4));ms=[m for m in METHODS if not m.startswith('Nominal')];
    for k,n in enumerate([22,32]):
        vals=[next(x['risk_below_one'] for x in large if x['method']==m and x['n']==n) for m in ms];ax.bar([j+(k-.5)*.35 for j in range(4)],vals,.35,label=f'{n} controls')
    ax.set_xticks(range(4),ms);ax.set(ylabel='Instances with worst risk < 1 (of 12)',ylim=(0,13));ax.legend();save(fig,'fig2_large_coverage')
    (out/'captions.md').write_text('Figure 1. Paired risk improvement, averaged across seven budgets per synthetic instance. Positive values favor Coverage; sorting is for display only.\n\nFigure 2. Number of fresh large synthetic instances attaining full route coverage within budget. This is a feasibility diagnostic, not evidence of optimality.\n',encoding='utf8')
    with zipfile.ZipFile(out/'science_assets.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if p.suffix!='.zip':z.write(p,p.name)
    print('OK:',out/'science_assets.zip');print(stat)
if __name__=='__main__':main()
