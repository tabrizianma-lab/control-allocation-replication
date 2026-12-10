"""Check release inputs; regenerate artifacts outside the checkout."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run(script, *args):
    subprocess.run([sys.executable, '-B', str(script), *map(str, args)], check=True,
                   cwd=script.parent, env={**os.environ, 'PYTHONOPTIMIZE': '', 'PYTHONUTF8': '1', 'MPLBACKEND': 'Agg'})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group()
    for flag in ('integrity-only', 'replay-primary', 'exact-gap-only'):
        group.add_argument('--'+flag, action='store_true')
    args = ap.parse_args()
    lines = (ROOT/'SHA256SUMS').read_text(encoding='utf-8').splitlines()
    if not lines:
        raise SystemExit('FAIL: empty manifest')
    for line in lines:
        digest, name = line.split('  ', 1)
        path = ROOT/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit('FAIL: missing or changed input/code: '+name)
    print('PASS: code and frozen input checksums', flush=True)
    if args.integrity_only:
        return
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        gap = work/'gap'
        run(ROOT/'supplement_exact_gap.py', '--out', gap)
        for name in ('allocation_gaps.xlsx', 'coverage_gaps.svg'):
            if not (gap/name).stat().st_size:
                raise SystemExit('FAIL: empty '+name)
        if not args.exact_gap_only:
            run(ROOT/'primary/verify.py')
            service = work/'service'
            run(ROOT/'service/service_case.py', '--out-dir', service)
            run(ROOT/'service/test_service_oracle.py', service/'scenarios.csv')
            exp = ROOT/'experiments'
            run(exp/'set-cover-data/check_inputs.py')
            run(exp/'neutral-solver/verify.py')
            for name in ('external-rescore', 'set-cover-data', 'external-run'):
                shutil.copytree(exp/name, work/name)
            run(work/'external-rescore/audit.py')
            if args.replay_primary:
                code = work/'code'
                code.mkdir()
                for src in (ROOT/'primary/code').glob('*.py'):
                    shutil.copy2(src, code/src.name)
                run(code/'run_v2_coverage_science.py')
                outputs = list((code/'experimental_host_aware').glob('v2_science_*'))
                if len(outputs) != 1:
                    raise SystemExit(f'FAIL: expected one new primary run; found {len(outputs)}')
                run(ROOT/'primary/verify.py', outputs[0])
    print('PASS: all requested checks completed')


if __name__ == '__main__':
    main()
