#!/usr/bin/env python3
"""Re-run full pinned VexRiscv simulations with preserved Seal5 firmware."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import yaml

from isaac_toolkit.generate.hardware.cfu import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='Pinned CFU-Playground checkout')
    parser.add_argument('--output', type=Path, required=True, help='New output directory')
    parser.add_argument('--timeout', type=int, default=600)
    args = parser.parse_args()
    evidence = Path(__file__).resolve().parent
    for name, expected in json.loads((evidence/'sha256.json').read_text()).items():
        if hashlib.sha256((evidence/name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Evidence checksum mismatch: {name}')
    output = args.output.resolve()
    output.mkdir(parents=True)
    index = yaml.safe_load((evidence/'index.yml').read_text())
    for candidate in index['candidates']:
        for key in ('cdsl', 'tree'):
            candidate['artifacts'][key] = str(evidence/candidate['artifacts'][key])
    index_path = output/'index.yml'
    index_path.write_text(yaml.safe_dump(index))
    script = evidence.parents[1]/'scripts/cfu_playground_sim.py'
    rows = []
    for mode in ('reference', 'pipeline'):
        rtl_dir = output/(mode+'-rtl')
        generate(index_path, evidence/'cfu_manifest.json', rtl_dir,
                 pipeline_config=evidence/'pipeline.yaml' if mode == 'pipeline' else None)
        expected_rtl = evidence/(mode+'-rtl')/'cfu.sv'
        if (rtl_dir/'cfu.sv').read_bytes() != expected_rtl.read_bytes():
            raise ValueError(f'Generated {mode} RTL differs from preserved implementation')
        for firmware in ('baseline', 'extended'):
            run = mode+'-'+firmware
            command = [sys.executable, str(script), '--root', str(args.root.resolve()),
                       '--cfu', str(rtl_dir/'cfu.sv'), '--output', str(output/run), '--run', '--rom-boot',
                       '--firmware', str(evidence/'firmware'/firmware/'firmware.bin'),
                       '--success-token', 'ISAAC_CFU_BENCH_PASS', '--timeout', str(args.timeout)]
            if run == 'pipeline-extended':
                command.append('--instruction-trace')
            subprocess.run(command, check=True)
            metrics = json.loads((output/run/'benchmark_metrics.json').read_text())
            if not metrics['validation']:
                raise ValueError(f'Benchmark failed: {run}')
            rows.append({'run': run, **metrics})
    (output/'compare.json').write_text(json.dumps(rows, indent=2)+'\n')
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
