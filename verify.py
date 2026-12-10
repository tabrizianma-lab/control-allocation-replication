"""Verify the frozen release. All writers run outside the repository."""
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
                   env={**os.environ, 'PYTHONOPTIMIZE': '', 'PYTHONUTF8': '1'})


def compare(a, b):
    if a.read_bytes() != b.read_bytes():
        raise SystemExit(f'FAIL: regenerated {a.name} differs from the reference')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--integrity-only', action='store_true')
    mode.add_argument('--exact-gap-only', action='store_true')
    mode.add_argument('--replay-primary', action='store_true')
    args = parser.parse_args()
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        digest, name = line.split('  ', 1)
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f'FAIL: checksum mismatch: {name}')
    print('PASS: release checksums', flush=True)
    if args.integrity_only:
        return
    run(ROOT/'supplement_exact_gap.py', '--verify')
    if args.exact_gap_only:
        return
    run(ROOT/'primary/verify.py')
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        out = work/'service-output'
        run(ROOT/'service/service_case.py', '--out-dir', out)
        for name in ('scenarios.csv', 'frontier.csv', 'portfolios.csv'):
            compare(out/name, ROOT/'service'/name)
        run(ROOT/'service/test_service_oracle.py', out/'scenarios.csv')
        exp = ROOT/'experiments'
        run(exp/'set-cover-data/check_inputs.py')
        run(exp/'neutral-solver/verify.py')
        for name in ('external-rescore', 'set-cover-data', 'external-run'):
            shutil.copytree(exp/name, work/name)
        run(work/'external-rescore/audit.py')
        for name in ('external_results.csv', 'summary.json'):
            compare(work/'external-rescore'/name, exp/'external-rescore'/name)
        if args.replay_primary:
            code = work/'code'
            shutil.copytree(ROOT/'primary/code', code)
            run(code/'run_v2_coverage_science.py')
            replay, = (code/'experimental_host_aware').glob('v2_science_*')
            run(ROOT/'primary/verify.py', replay)
    print('PASS: all requested checks completed')


if __name__ == '__main__':
    main()
