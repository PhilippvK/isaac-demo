#!/usr/bin/env python3
"""Compare routed timing and cycle-based runtime estimates without programming hardware."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from cfu_fpga_report import extract


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True, help='Pinned CFU-Playground checkout')
    p.add_argument('--reference', type=Path, required=True, help='Archived 50 MHz FPGA evaluation')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--vivado', type=Path, required=True)
    p.add_argument('--frequencies-mhz', nargs='+', type=int, default=[60,70,80,90,100])
    a = p.parse_args()
    if any(f < 50 or f > 100 for f in a.frequencies_mhz):
        p.error('Frequencies must be between 50 and 100 MHz')
    out, reference = a.output.resolve(), a.reference.resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows = json.loads((out/'results.json').read_text()) if (out/'results.json').exists() else []
    for mhz in a.frequencies_mhz:
        for variant in ['combined', 'combined_pipeline']:
            ref = reference/variant
            directory = out/f'{mhz}MHz'/variant
            directory.mkdir(parents=True, exist_ok=True)
            command = [sys.executable, str(Path(__file__).with_name('cfu_arty.py')),
                       '--root',str(a.root.resolve()), '--cfu',str(ref/'cfu.sv'),
                       '--firmware',str(ref/'firmware/firmware.bin'), '--output',str(directory/'soc'),
                       '--vivado',str(a.vivado.resolve()), '--clock-hz',str(mhz*1000000), '--build']
            print(f'{mhz} MHz {variant}: synthesis and routing', flush=True)
            with (directory/'build.log').open('w') as log:
                result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
            # A failing timing constraint may stop bitstream generation; retain routed
            # reports when available, while recording the nonzero build status.
            try:
                physical = extract(directory/'soc')
            except (OSError, ValueError):
                (directory/'failure.json').write_text(json.dumps({'returncode':result.returncode,'command':command},indent=2)+'\n')
                raise RuntimeError(f'{directory}: no usable routed timing report; see build.log')
            csr = json.loads((directory/'soc/csr.json').read_text())
            old_csr = json.loads((ref/'soc/csr.json').read_text())
            assert csr['csr_registers'] == old_csr['csr_registers'], 'Firmware CSR map changed'
            assert csr['memories'] == old_csr['memories'], 'Firmware memory map changed'
            actual_mhz = physical['constrained_frequency_mhz']
            if abs(actual_mhz/mhz-1) > .011:
                raise ValueError('Implemented PLL frequency differs by more than 1.1%')
            run = json.loads((ref/'hardware/fpga_run.json').read_text())
            assert run['validation']
            cycles = run['metrics']['cycles']
            checks = physical['timing_checks']
            feasible = (physical['timing_met'] and physical['wns_ns'] >= 0 and physical['whs_ns'] >= 0
                        and checks.get('no_clock') == 0 and checks.get('unconstrained_internal_endpoints') == 0)
            report = {'frequency_mhz':mhz, 'actual_frequency_mhz':actual_mhz,
                      'variant':variant, 'build_returncode':result.returncode,
                      'timing_feasible':feasible, 'measured_cycles_at_50mhz':cycles,
                      'estimated_runtime_ms':cycles/(actual_mhz*1000), 'physical':physical,
                      'runtime_note':'Fixed-cycle estimate; no hardware run at this frequency',
                      'inputs_sha256':{str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in [ref/'cfu.sv',ref/'firmware/firmware.bin']}}
            (directory/'result.json').write_text(json.dumps(report,indent=2)+'\n')
            rows = [row for row in rows if (row['frequency_mhz'],row['variant']) != (mhz,variant)]
            rows.append({k:v for k,v in report.items() if k not in ('physical','inputs_sha256','runtime_note')} | {
                k:physical[k] for k in ['wns_ns','whs_ns','tns_ns','luts','flip_flops']})
            rows.sort(key=lambda row:(row['frequency_mhz'],row['variant']))
            (out/'results.json').write_text(json.dumps(rows,indent=2)+'\n')
            with (out/'results.csv').open('w') as stream:
                writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
            print(f'{mhz} MHz {variant}: feasible={feasible}, WNS={physical["wns_ns"]} ns, estimated={report["estimated_runtime_ms"]:.3f} ms',flush=True)


if __name__ == '__main__':
    main()
