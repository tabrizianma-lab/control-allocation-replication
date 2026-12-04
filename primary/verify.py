"""Run from any directory. No network or nonstandard packages needed."""
import csv, hashlib, json, math, sys
from pathlib import Path
root = Path(__file__).resolve().parent

def check(ok, message):
    if not ok: raise SystemExit('FAIL: ' + message)

def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))

for name, digest in json.loads((root/'SHA256.json').read_text()).items():
    check(hashlib.sha256((root/name).read_bytes()).hexdigest()==digest, name)
ref = root/'reference'
instances = {i['id']: i for i in json.loads((root/'data/instances.json').read_text())}
a = rows(ref/'allocations.csv')
for r in a:
    i=instances[r['instance']]; mask=int(r['mask']); controls=i['controls']; selected=lambda j: bool(mask & (1<<j))
    check(0<=mask<2**len(controls), 'invalid mask')
    cost=sum(c['cost'] for c in controls if selected(c['id']))
    risk=max(math.prod(1-controls[j]['bounds'][0] for j in route if selected(j)) for route in i['routes'])
    check(cost==int(r['cost']) and cost<=int(r['budget']) and abs(risk-float(r['risk']))<=1e-12, str(r))
print('PASS: file integrity; independently rescored',len(a),'allocations from',len(instances),'frozen instances.')
if len(sys.argv)>1:
    new=Path(sys.argv[1]); check(json.loads((new/'instances.json').read_text())==list(instances.values()),'replayed instances')
    for f in ref.glob('*.csv'):
        expected,actual=rows(f),rows(new/f.name)
        if f.name=='allocations.csv':
            for r in expected+actual: r.pop('solver_ns')
        check(expected==actual,f.name)
    check(json.loads((new/'primary_test.json').read_text())==json.loads((ref/'primary_test.json').read_text()),'primary test')
    print('PASS: replayed instances and scientific tables (timings excluded).')
