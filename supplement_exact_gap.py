"""Read-only allocation report. Install openpyxl==3.1.5. No optimizer is called."""
import argparse
import csv
import hashlib
import json
import math
import tempfile
from collections import defaultdict
from pathlib import Path
from statistics import mean

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
DEST = ROOT/'supplement/exact-gap'
FILES = ('experiments/cover-cost/out/results.csv', 'experiments/cover-cost/input/instances.json',
         'service/portfolios.csv', 'service/data/gen.csv')
BOOK, FIG = 'allocation_gaps.xlsx', 'coverage_gaps.svg'


def require(test, message):
    if not test:
        raise ValueError(message)


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def selected(mask, names):
    require(0 <= mask < 1 << len(names), 'mask exceeds available decisions')
    return [name for i, name in enumerate(names) if mask >> i & 1]


def draw(points):
    # One horizontal mark per instance; cohorts use separate panels, not color coding.
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="860" height="450" viewBox="0 0 860 450" role="img"><title>Coverage risk minus solver-reference risk by instance</title><g font-family="sans-serif" fill="#182833">', '<text x="20" y="30" font-size="19">Coverage risk minus solver-reference risk (probability units)</text>']
    for panel,n in enumerate((22,32)):
        x0=76+panel*425
        pts=sorted(points[n]); require(len(pts)==12, 'missing large instance')
        svg.append(f'<text x="{x0}" y="61">{n} controls, budget {pts[0][2]}</text>')
        for j in range(5):
            x=x0+j*72
            svg.extend([f'<path d="M{x} 80v307" stroke="#ccd2d4"/>',f'<text x="{x}" y="406" font-size="12" text-anchor="middle">{j/4:g}</text>'])
        for i,(seed,gap,b) in enumerate(pts):
            y=91+i*26; x=x0+288*gap
            svg.append(f'<text x="{x0-9}" y="{y+4}" text-anchor="end" font-size="12">{seed}</text><path d="M{x0} {y}H{x:.4f}" stroke="#465c69"/><circle cx="{x:.4f}" cy="{y}" r="4" fill="#134f67"/>')
    svg.append('<text x="20" y="438" font-size="13">Row labels are synthetic instance seeds. Zero denotes a match to the stored reference.</text></g></svg>')
    return '\n'.join(svg)+'\n'


def generate(root, out):
    paths=[root/f for f in FILES]; wb=Workbook(); summary=wb.active; summary.title='Summary'
    small,large,power=[wb.create_sheet(n) for n in ('Small','Large','Power')]
    header='instance n budget method method_mask method_control_IDs spent method_risk ref_mask ref_control_IDs ref_spent ref_risk abs_gap_probability solver_reported_relative_gap'.split()
    for sheet in (small,large): sheet.append(header)
    summary.append(['Cohort','Method','Decisions','Mean absolute gap (probability)','Max gap','Count > 1e-12'])
    data={v['id']:v['controls'] for v in json.loads(paths[1].read_text())}; seen=set(); points=defaultdict(list); groups=defaultdict(list)
    for r in rows(paths[0]):
        inst=r['instance']; n,b,m,ref=map(int,(r['n'],r['budget'],r['mask'],r['risk_witness'])); method=r['method']; key=(inst,b,method)
        require(key not in seen, f'duplicate {key}'); seen.add(key)
        cs=data[inst]; ids=[c['id'] for c in cs]; require(ids==list(range(n)),inst)
        a,h=selected(m,ids),selected(ref,ids); cost=lambda js: sum(cs[j]['cost'] for j in js)
        w,v,sg,g=map(float,(r['risk'],r['risk_ref'],r['solver_gap'],r['gap'])); require(cost(a)==int(r['cost']) and max(cost(a),cost(h))<=b and abs(w-v-g)<1e-10 and 0<=sg<1e-9,key)
        label=lambda js: ', '.join(map(str,js)) or '(none)'
        (small if n<22 else large).append([inst,n,b,method,m,label(a),cost(a),w,ref,label(h),cost(h),v,g,sg]); groups[('small' if n<22 else str(n),method)].append(g)
        if n>=22 and method=='Coverage': points[n].append((int(inst.split('_S')[-1]),g,b))
    require((small.max_row-1,large.max_row-1)==(2520,120),'synthetic coverage')
    for key,g in sorted(groups.items()): summary.append([*key,len(g),mean(g),max(g),sum(v>1e-12 for v in g)])
    power.append('load_factor q slots mask protected_units worst_route min_route route_gap worst_conditional_MWh min_service_MWh service_gap_MWh'.split()); pr=defaultdict(list)
    units=[r['GEN UID'] for r in rows(paths[3]) if r['Bus ID']=='101' and r['Unit Type']!='PV']; require(len(units)==4,'unit order')
    for r in rows(paths[2]):
        k=(float(r['load_factor']),float(r['q']),int(r['slots'])); pr[k].append((int(r['mask']),float(r['worst_route']),float(r['worst_conditional_MWh'])))
    require(len(pr)==45,'power scenarios')
    for k,values in sorted(pr.items()):
        require(sorted(x[0] for x in values)==[i for i in range(16) if i.bit_count()==k[2]],k)
        route=min(x[1] for x in values); service=min(x[2] for x in values)
        for mask,w,s in sorted(values): power.append([*k,mask,label(selected(mask,units)),w,route,w-route,s,service,s-service])
    summary.append([]); summary.append(['Reading the workbook','Synthetic gaps use equal budget caps, not equal expenditures. One witness is displayed; it need not be unique.']); summary.append(['Small','Stored MILP risk witnesses; reference values cross-checked by enumeration in the original study.']); summary.append(['Large','Stored numerical MILP references; solver relative gap is not the heuristic risk gap. No fresh certificate.']); summary.append(['Power','Service minimum is over ALL portfolios with the same load, q and exact slots. Gaps are conditional one-hour MWh.']); summary.append(['Synthetic control IDs','Local zero-based IDs in bit-mask order. Power identifiers are RTS unit IDs.']); summary.append(['Power base case: 2 slots','Excess conditional MWh over best same-cost portfolio (all six portfolios)', max(s for _,_,s in pr[(1,.5,2)])-min(s for _,_,s in pr[(1,.5,2)] )]); summary.append(['Input path','SHA-256'])
    for name,p in zip(FILES, paths): summary.append([name,hashlib.sha256(p.read_bytes()).hexdigest()])
    for ws in wb:
        ws.freeze_panes='B2'; ws.auto_filter.ref=ws.dimensions if ws!=summary else f'A1:F{1+len(groups)}'
        for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='205668')
        for i,col in enumerate(ws.columns,1): ws.column_dimensions[get_column_letter(i)].width=min(100,max(len(str(c.value or '')) for c in col)+3)
    out.mkdir(parents=True,exist_ok=True); wb.save(out/BOOK); (out/FIG).write_bytes(draw(points).encode())


def verify(root, baseline):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); generate(root,p); a,b=[load_workbook(d/BOOK,read_only=True) for d in (baseline,p)]
        try:
            require(a.sheetnames==b.sheetnames,'sheet list differs')
            for name in a.sheetnames: require(list(a[name].values)==list(b[name].values),f'cell mismatch: {name}')
        finally: a.close(); b.close()
        require((p/FIG).read_bytes()==(baseline/FIG).read_bytes(),'figure mismatch')
    print('PASS: exact-gap workbook cells and vector figure regenerated from frozen inputs.')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--root',type=Path,default=ROOT); ap.add_argument('--out',type=Path,default=DEST); ap.add_argument('--verify',action='store_true'); args=ap.parse_args()
    (verify if args.verify else generate)(args.root,args.out)
