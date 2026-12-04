from pathlib import Path
import argparse,csv,itertools as it,math
parser=argparse.ArgumentParser()
parser.add_argument('--out-dir',type=Path,required=True,help='New directory; must not exist')
OUT=parser.parse_args().out_dir
OUT.mkdir(parents=True,exist_ok=False)
D=Path(__file__).resolve().parent
def read(p):return list(csv.DictReader((D/'data'/p).open()))
b=next(r for r in read('bus.csv') if r['Bus ID']=='101'); load=float(b['MW Load']); gs=[r for r in read('gen.csv') if r['Bus ID']=='101' and r['Unit Type']!='PV']; cap=[float(r['PMax MW']) for r in gs];assert cap==[20,20,76,76] and load==108
rows=[];states=[];summary=[]
for m,q in it.product([.8,1,1.2],[.25,.5,.75]):
 for mask in range(16):
  vals=[];ps=[];cover=0
  for a,b in it.combinations(range(4),2):
   qa,qb=[q if mask>>i&1 else 0 for i in [a,b]];cover+=bool(qa or qb);p=(1-qa)*(1-qb);v=0
   for u,w in it.product([0,1],repeat=2):
    prob=(qa if u else 1-qa)*(qb if w else 1-qb);v+=prob*max(0,load*m-(sum(cap)-(1-u)*cap[a]-(1-w)*cap[b]))
   if m==1:assert math.isclose(v,p*max(0,load-sum(cap)+cap[a]+cap[b]),abs_tol=1e-10)
   vals.append(v);ps.append(p);states.append([m,q,mask,a,b,p,v])
  rows.append([m,q,mask,mask.bit_count(),cover,max(ps),max(vals)])
 for k in range(5):
  cand=[r for r in rows if r[:2]==[m,q] and r[3]==k];opt=min(r[5] for r in cand);t=[r for r in cand if r[5]==opt];summary.append([m,q,k,len(t),opt,min(r[6] for r in t),max(r[6] for r in t)])
def out(name,keys,rs):
 with (OUT/name).open('x',newline='') as f:w=csv.writer(f);w.writerow(keys.split(','));w.writerows(rs)
out('portfolios.csv','load_factor,q,mask,slots,covered_pairs,worst_route,worst_conditional_MWh',rows);out('scenarios.csv','load_factor,q,mask,unit_index_a,unit_index_b,route,conditional_MWh',states);out('frontier.csv','load_factor,q,slots,route_optimal_ties,route_min,service_min_among_ties,service_max_among_ties',summary)
assert len(states)==864 and len(rows)==144;print([r for r in summary if r[:2]==[1,.5] or r[2]==2])
