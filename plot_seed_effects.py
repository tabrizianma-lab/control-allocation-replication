"""Render Fig. 1 from archived paired estimates without changing the historical driver."""
from pathlib import Path
import argparse,csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('output');out=p.parse_args().output
with (Path(__file__).parent/'primary/reference/paired_seed_effects.csv').open() as f: d=sorted(float(r['improvement']) for r in csv.DictReader(f))
assert len(d)==60
fig,ax=plt.subplots(figsize=(6,3.4));ax.scatter(range(1,61),d,s=17);ax.axhline(0,color='black',lw=.8);ax.set(xlabel='Synthetic instances ranked by paired difference',ylabel='Mean risk: Pair + swap minus Coverage\n(positive favors Coverage)');fig.tight_layout();fig.savefig(out,dpi=350)
