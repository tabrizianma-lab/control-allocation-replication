"""Development only. Extract reference function without running its file-writing driver."""
from pathlib import Path
import ast,csv,json,platform
from math import prod
from gate import solve
p=Path(__file__).resolve().parent.parent/'neutral-moves'; tree=ast.parse((p/'analyze.py').read_text()); ref={'prod':prod,'EPS':1e-12}; tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='solve']; exec(compile(tree,'reference','exec'),ref)
arch={(r['instance'],int(r['budget'])):r for r in csv.DictReader((p/'cases.csv').open())}; instances=json.loads((p/'instances.json').read_text()); checked=0; maxerr=0.; seen=set()
for i in instances:
 n=len(i['controls'])
 for b in range(7) if n<=10 else [n//3]:
  seen.add((i['id'],b)); row=arch[i['id'],b]
  for allow,prefix in [(True,'on_'),(False,'off_')]:
   actual=solve(i,b,allow); expected=ref['solve'](i,b,allow)
   for k,v in actual.items():
    old=row[prefix+k]; errors=[abs(v-expected[k]),abs(v-(float(old) if k=='risk' else int(old)))]; assert max(errors)<=(1e-12 if k=='risk' else 0),(i['id'],b,allow,k,v,expected[k],old)
    if k=='risk': maxerr=max(maxerr,*errors)
   checked+=1
assert len(instances)==84 and seen==set(arch) and checked==888
print('PASS',platform.python_version(),'instances',len(instances),'caps x instances',len(seen),'arm comparisons',checked,'max risk discrepancy',maxerr)
