"""Manual one-hour base-case expectations, specified for the new replay only."""
import csv, sys
with open(sys.argv[1]) as f:
    rows={(int(r['mask']),int(r['unit_index_a']),int(r['unit_index_b'])):float(r['conditional_MWh']) for r in csv.DictReader(f) if float(r['load_factor'])==1 and float(r['q'])==0.5}
# Capacities left: 152 or 40 MW. In the last case both protections fail with probability 1/4.
for key,expected in {(0,0,1):0.,(0,2,3):68.,(12,2,3):17.}.items():
    if rows[key]!=expected: raise ValueError((key,expected,rows[key]))
print('PASS: three manual scenario expectations')
