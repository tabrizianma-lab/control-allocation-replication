"""Small synthetic multi-route benchmark. Standard library; standalone.
No previous project files are read or modified. Python 3.12 compatible.
This is a route-level prevention model, NOT the temporal detection/response model.
"""
import csv
import hashlib
import itertools
import json
import platform
import random
import time
from datetime import datetime, timezone
from pathlib import Path


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def risk(mask, instance, efficacy):
    values = []
    for controls in instance['routes']:
        survival = 1.0
        for c in controls:
            if mask & (1 << c):
                survival *= 1 - efficacy[c]
        values.append(survival)
    return max(values)


def cost(mask, instance):
    return sum(c['cost'] for i, c in enumerate(instance['controls']) if mask & (1 << i))


def generate(n, routes, seed):
    rng = random.Random(seed)
    controls = []
    for i in range(n):
        nominal = rng.choice([.5, .7, .9])
        lower = max(.05, nominal - rng.choice([.1, .3, .5]))
        controls.append({'id': i, 'cost': rng.choice([1, 2, 3]), 'nominal': nominal,
                         'bounds': [lower, min(.99, nominal+.05)]})
    coverage = [set() for _ in range(routes)]
    # Assign each control to at least one route, then add memberships.
    for c in range(n):
        coverage[rng.randrange(routes)].add(c)
        for r in range(routes):
            if rng.random() < .3:
                coverage[r].add(c)
    for row in coverage:
        if not row:
            row.add(rng.randrange(n))
    # Force control 0 to be shared by two routes, a declared structural rule.
    coverage[0].add(0)
    coverage[1].add(0)
    return {'id': f'C{n}_R{routes}_S{seed}', 'seed': seed, 'controls': controls,
            'routes': [sorted(row) for row in coverage]}


def greedy(instance, budget, efficacy):
    mask = 0
    while True:
        current = risk(mask, instance, efficacy)
        candidates = []
        for i, c in enumerate(instance['controls']):
            nxt = mask | (1 << i)
            if nxt != mask and cost(nxt, instance) <= budget:
                gain = current - risk(nxt, instance, efficacy)
                candidates.append((gain/c['cost'], -c['cost'], -i, nxt, gain))
        if not candidates:
            return mask
        selected = max(candidates)
        # Deliberately no look-ahead or zero-gain additions. Complementarity
        # may make this baseline stop early; report, do not hide, that behavior.
        if selected[4] <= 1e-12:
            return mask
        mask = selected[3]


def main():
    design = {'sizes': [[6, 3], [8, 5], [10, 7]], 'seeds': [17, 43, 97],
              'budgets': list(range(7)), 'heldout_count_per_instance': 200,
              'heldout_seed_offset': 100000,
              'methods': ['exact_nominal', 'exact_robust', 'greedy_robust'],
              'assumptions': [
                  'All parameters and route memberships are synthetic; no CVEs or empirical calibration.',
                  'Route-level prevention abstraction only. No detection, response timing, AND graph, adaptive or simultaneous attacks.',
                  'Attacker chooses one fixed route knowing parameters and allocation before random outcomes.',
                  'Each deployed control blocks with the specified probability conditional on reaching it after all prior controls failed.',
                  'These conditional efficacies are stipulated invariant across route and upstream deployed subsets; this is a strong model restriction.',
                  'Route success is the product of residual conditional probabilities in ascending control-ID order; risk is maximum route success.',
                  'Shared controls cost once and use the same efficacy coordinate on every covered route. Joint outcomes across routes are not needed for one-route attacks.',
                  'Uncertainty is a Cartesian box; risk is coordinatewise nonincreasing in efficacy, so all lower bounds attain the exact box maximum.',
                  'Held-out points are independent uniform draws inside the box, not real-world operating probabilities.',
                  'Exact ties within 1e-12 are broken by minimum cost then mask ID; all primary minimizers are recorded.',
                  'Greedy uses current worst-case risk reduction per cost, breaks ties by lower cost then ID, stops at no positive gain. No look-ahead.',
                  'Zero-gain stopping can fail under route complementarity; this weak baseline is not representative of all heuristics.',
                  'Grid sizes/seeds are fixed before execution; no instances are removed based on results.',
                  'Only small-instance exactness and baseline behavior are evaluated; no scalability or general security superiority claim.'
              ]}
    instances = [generate(n, r, seed) for n, r in design['sizes'] for seed in design['seeds']]
    tests, rows, timing, all_evaluations = [], [], [], []
    def check(name, condition):
        tests.append({'test': name, 'passed': bool(condition)})
    fixture = {'routes': [[0,1],[1]], 'controls': [{'cost':1},{'cost':2}]}
    check('hand_route_product', abs(risk(3, fixture, [.5,.8])-.2)<1e-12)
    check('shared_cost_once', cost(3, fixture)==3)
    for instance in instances:
        iid = instance['id']; n = len(instance['controls'])
        nominal = [c['nominal'] for c in instance['controls']]
        lower = [c['bounds'][0] for c in instance['controls']]
        check(iid+'_shared_control', sum(0 in route for route in instance['routes']) >= 2)
        start = time.perf_counter()
        table = [{'mask': m, 'cost': cost(m, instance), 'nominal': risk(m, instance, nominal),
                  'worst': risk(m, instance, lower)} for m in range(1 << n)]
        timing.append({'instance': iid, 'operation': 'enumerate_all_portfolios_both_objectives',
                       'seconds': time.perf_counter()-start, 'count': len(table)})
        for row in table:
            check(iid+f'_bounds_{row["mask"]}', 0 <= row['nominal'] <= row['worst']+1e-12 and row['worst']<=1)
        # Full corner cross-check on all 64 portfolios of each six-control instance.
        if n == 6:
            corners = list(itertools.product(*(c['bounds'] for c in instance['controls'])))
            for row in table:
                enumerated = max(risk(row['mask'], instance, s) for s in corners)
                check(iid+f'_corners_{row["mask"]}', abs(enumerated-row['worst'])<1e-12)
        frozen = []
        prev_n = prev_r = 1.0
        for budget in design['budgets']:
            feasible = [t for t in table if t['cost'] <= budget]
            def exact(field):
                value = min(t[field] for t in feasible)
                tied = [t for t in feasible if abs(t[field]-value)<1e-12]
                return min(tied, key=lambda t:(t['cost'],t['mask'])), [t['mask'] for t in tied]
            nom, nom_ties = exact('nominal'); rob, rob_ties = exact('worst')
            start = time.perf_counter()
            gm = greedy(instance, budget, lower)
            timing.append({'instance': iid, 'operation': f'greedy_budget_{budget}',
                           'seconds': time.perf_counter()-start, 'count': 1})
            check(iid+f'_budget_monotone_{budget}', nom['nominal']<=prev_n+1e-12 and rob['worst']<=prev_r+1e-12)
            prev_n, prev_r = nom['nominal'], rob['worst']
            for method, selected, ties in [('exact_nominal',nom,nom_ties),('exact_robust',rob,rob_ties),('greedy_robust',table[gm],[])]:
                row = {'instance': iid, 'budget': budget, 'method': method, 'mask': selected['mask'],
                       'selected_control_ids': '|'.join(str(i) for i in range(n) if selected['mask'] & (1<<i)),
                       'cost': selected['cost'], 'nominal_risk': selected['nominal'], 'worst_risk': selected['worst'],
                       'robust_optimality_gap': selected['worst']-rob['worst'],
                       'primary_optimal_masks': '|'.join(map(str,ties))}
                check(iid+f'_{budget}_{method}_feasible_gap', row['cost']<=budget and row['robust_optimality_gap']>=-1e-12)
                frozen.append(row)
        # Freeze every allocation before generating held-out scenarios.
        rng = random.Random(design['heldout_seed_offset']+instance['seed']+1000*n)
        scenarios = [[rng.uniform(*c['bounds']) for c in instance['controls']] for _ in range(design['heldout_count_per_instance'])]
        all_evaluations.append({'instance': iid, 'scenarios': scenarios})
        for row in frozen:
            values = [risk(row['mask'], instance, s) for s in scenarios]
            check(iid+f'_{row["budget"]}_{row["method"]}_heldout_bound', max(values)<=row['worst_risk']+1e-12)
            row.update(heldout_mean=sum(values)/len(values), heldout_max=max(values))
            rows.append(row)
    check('instance_count', len(instances)==9)
    check('allocation_count', len(rows)==189)
    counts = {'allocations': len(rows), 'instance_budget_pairs': 63,
              'greedy_strict_gap_count': sum(r['method']=='greedy_robust' and r['robust_optimality_gap']>1e-12 for r in rows),
              'nominal_strict_gap_count': sum(r['method']=='exact_nominal' and r['robust_optimality_gap']>1e-12 for r in rows)}
    report = {'stage': 'small_synthetic_multiroute_exact_benchmark', 'created_utc': datetime.now(timezone.utc).isoformat(),
              'python': platform.python_version(), 'platform': platform.platform(),
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'design_sha256': digest(design), 'instances_sha256': digest(instances),
              'heldout_scenarios_sha256': digest(all_evaluations),
              'selection_sha256': digest([{k:v for k,v in r.items() if not k.startswith('heldout_')} for r in rows]),
              'test_count':len(tests), 'all_passed': all(t['passed'] for t in tests), 'tests': tests,
              'counts_descriptive_only':counts, 'limitations':design['assumptions'],
              'timing_warning':'Single local wall-clock runs, not repeated performance measurements. Enumeration is shared across budgets; greedy timings are per budget and not directly comparable.'}
    out = Path('experimental_host_aware')/datetime.now().strftime('v2_multiroute_%Y%m%d_%H%M%S_%f')
    out.mkdir(parents=True, exist_ok=False)
    for name,obj in [('multiroute_summary.json',report),('multiroute_design.json',design),
                     ('multiroute_instances.json',instances),('heldout_scenarios.json',all_evaluations)]:
        with (out/name).open('w',encoding='utf-8',newline='\n') as f: json.dump(obj,f,indent=2)
    for name,data in [('multiroute_allocations.csv',rows),('execution_timings.csv',timing)]:
        with (out/name).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    print('Tests:', len(tests), '| all_passed:', report['all_passed'])
    print('Descriptive counts:',counts)
    print('Output:',out.resolve())
    if not report['all_passed']: raise SystemExit(1)


if __name__=='__main__':
    main()
