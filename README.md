# Control allocation under route uncertainty

**A frozen reproducibility repository** for a synthetic, budget-constrained control-allocation experiment. The unit of analysis is a generated instance: controls have costs and assumed blocking probabilities, and each route lists the controls that can affect it. The objective is to minimize the largest modelled route-success probability subject to a budget. These are not measurements of real vulnerabilities, outages or control effectiveness.

## Verify the snapshot

From the repository root, with Python 3.11 and assertions enabled:

```bash
python -m pip install -r requirements.txt
python verify.py
```

Only integrity-only mode needs no packages. The default command regenerates the workbook and SVG (it requires openpyxl). It checks SHA-256 for the listed code and frozen input files, not generated artifacts, independently recomputes cost and risk for **2,196 allocations on 84 frozen instances**, regenerates the three service-case tables and tests selected cases against hand-derived expectations. It also checks the external benchmark matrices, compares the neutral-move solver against frozen synthetic cases, and rescores the archived external allocations. Success ends with `PASS: all requested checks completed`; failures exit nonzero. Regenerated files live in a temporary directory, not in the checkout.

## Regenerate the primary experiment

The quick check scores stored decisions. To **generate the instances again and rerun the allocation algorithms**, use the reference Python version (3.11.16) in an isolated environment:

```bash
python -m pip install -r requirements.txt
python verify.py --replay-primary
```

The replay compares instance definitions, allocation decisions, scientific CSV fields and the primary test statistic with their frozen references. Solver timings, platform metadata, rendered images and ZIP timestamps are not equality criteria. For integrity checks alone, run `python verify.py --integrity-only`.

## Read the data

| Location | Contents and interpretation |
| --- | --- |
| [`primary/data/`](primary/data/) | `instances.json` stores controls, route membership and seeds. `cohort_flow.csv` maps the planned seeds to the executed instances. |
| [`primary/code/`](primary/code/) | Primary experiment driver, synthetic generator and comparison algorithms. |
| [`primary/reference/`](primary/reference/) | Allocation decisions, seed-level contrasts, quality summaries, primary test and generation metadata. |
| [`experiments/`](experiments/) | Cover-cost, route-overlap and neutral-move experiments; OR-Library inputs, solver, frozen decisions and independent rescoring code. |
| [`service/`](service/) | RTS-GMLC source snapshot, conditional service-loss enumerator, reference CSVs and an independent base-case test. |
| [`input_manifest.csv`](input_manifest.csv) | File-level provenance, source links and original use terms for third-party data. |

**Synthetic data dictionary.** Join `reference/allocations.csv` (under `primary/`) to `data/instances.json` on `instance = id`. The allocation key is `(instance, budget, method)`. Bit `j` of `mask` selects control `j`; costs and budgets are in abstract units. Each route is a list of zero-based control IDs. For each route, multiply `1 − lower_bound` over its selected controls (empty product = 1); `risk` is the largest such product over routes. Blank optimum/gap fields mean not computed. In `paired_seed_effects.csv`, the sign is **Pair + swap risk minus Coverage risk**: positive favors Coverage. The primary contrast uses 60 small instances; 24 additional large instances are descriptive.

**Service case.** For bus 101, the enumerator uses snapshot demand and non-PV nameplate capacities, then considers every simultaneous pair of unit challenges. It assumes isolated local supply, one hour of constant demand and independent conditional protection outcomes. `scenarios.csv` is indexed by load multiplier, assumed protection probability, portfolio mask and unit pair; `portfolios.csv` aggregates over pairs, and `frontier.csv` compares portfolios at equal expenditure. `conditional_MWh` is unserved energy *conditional on the specified challenge*, not an annual reliability estimate.

## Rerun individual analyses

The following are independent entry points. **Use a disposable copy for these commands**: some original analysis scripts write results beside their input files. To inspect primary replay outputs instead of discarding them, run `python primary/code/run_v2_coverage_science.py` in that copy and pass the newly printed ZIP's **parent directory** to `python primary/verify.py`.

| Analysis | Command from the copy's root | Output to inspect |
| --- | --- | --- |
| Minimum cover cost and risk reference | `python experiments/cover-cost/analyze.py` | `out/` beside the script; requires the packages in `requirements.txt` |
| Paired route-overlap templates | `python experiments/route-overlap/analyze.py` | `results.csv`, `paired.csv`, `summary.csv` |
| Neutral purchases enabled vs. disabled | `python experiments/neutral-moves/analyze.py` | `cases.csv`, `seed_effects.csv`, `summary.csv` |
| External solver replay | `python experiments/external-run/run.py` | New timestamped directory; run on Linux in a fresh copy. Per-arm deadlines and wall times depend on the machine. |
| External rescoring | `python experiments/external-rescore/audit.py` | `external_results.csv`, `summary.json`; deliberately reads the **archived** run, not the latest run |
| Conditional service case | `python service/service_case.py --out-dir ../service-replay` | Three CSVs in a **new** directory |
| Ranked seed-effect plot | `python plot_seed_effects.py ../seed-effects.png` | PNG generated from frozen paired estimates |

## Provenance and use terms

The primary instance data are generated locally; no host–CVE records or operational network data are required. The external set-cover matrices are from [J. E. Beasley's OR-Library](https://people.brunel.ac.uk/~mastjjb/jeb/orlib/scpinfo.html); retain the [source license](experiments/set-cover-data/input/LICENSE-source.txt). The service inputs come from [RTS-GMLC at the pinned revision](https://github.com/GridMod/RTS-GMLC/tree/3ece0d3725c844056132393ee252b3083dd4eab4), credited to DOE/NREL/ALLIANCE; retain the [complete source notice](service/data/README.md). These notices apply to their respective inputs, not to the repository as a whole. No additional repository-wide license is asserted here.

`SHA256SUMS` covers the listed Python sources, dependency specification, input inventory and frozen inputs (including archived tables designated as inputs under `experiments/cover-cost/input/`). It is not a whole-archive manifest. The historical `primary/SHA256.json` is not used by these checks. If citing a GitHub copy, identify the exact commit or the DOI of the archived version, rather than a moving branch.
