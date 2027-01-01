#!/usr/bin/env python3
"""Build board-linked SHA-256 sequence evaluation images from a completed simulation run."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True, help='Pinned CFU-Playground checkout')
    p.add_argument('--evaluation', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--vivado', type=Path, required=True)
    p.add_argument('--variants', nargs='+', default=['baseline', 'two_input_reference', 'round4', 'combined', 'combined_pipeline'],
                   choices=['baseline', 'two_input_reference', 'round4', 'combined', 'combined_pipeline'])
    p.add_argument('--build', action='store_true')
    p.add_argument('--run-hardware', action='store_true', help='Validate existing or newly built images on the board')
    p.add_argument('--board-serial')
    p.add_argument('--port')
    p.add_argument('--uart-container')
    a = p.parse_args()
    if a.run_hardware and not (a.board_serial and a.port):
        p.error('--run-hardware requires --board-serial and --port')
    evaluation, out = a.evaluation.resolve(), a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    def run(script, *args, log):
        with log.open('w') as stream:
            subprocess.run([sys.executable, str(ROOT/'scripts'/script), *map(str,args)],
                           stdout=stream, stderr=subprocess.STDOUT, check=True)
    for variant in a.variants:
        directory = out/variant
        directory.mkdir(exist_ok=True)
        if a.run_hardware and not a.build:
            validate_hardware(a, directory, run)
            continue
        rtl = evaluation/('pipeline-rtl' if variant == 'combined_pipeline' else 'rtl')/'cfu.sv'
        if variant == 'two_input_reference':
            rtl = evaluation/variant/'rtl/cfu.sv'
        common = ['--root',a.root,'--cfu',rtl,'--output',directory/'soc','--vivado',a.vivado]
        print(f'{variant}: elaborate board memory map', flush=True)
        run('cfu_arty.py', *common, log=directory/'elaborate.log')
        run('cfu_build_embench.py', '--compiler', ROOT/'install/llvm/bin/clang',
            '--gnu', ROOT/'install/gnu_cfu', '--benchmark-dir', evaluation/variant/'source',
            '--support-dir', ROOT/'install/mlonmcu/deps/src/benchmarks/embench/support',
            '--soc-json', directory/'soc/csr.json', '--output', directory/'firmware', log=directory/'firmware.log')
        print(f'{variant}: {"synthesize and route" if a.build else "elaborate firmware image"}', flush=True)
        run('cfu_arty.py', *common, '--firmware', directory/'firmware/firmware.bin',
            *(['--build'] if a.build else []), log=directory/'build.log')
        (directory/'evaluation.json').write_text(json.dumps({
            'variant':variant, 'evaluation':str(evaluation), 'clock_hz':50000000,
            'baseline_cpu':'same full+cfu+debug CPU; baseline firmware executes no CFUs',
            'digest_verification':'all 32 bytes, outside measured region',
            'workload':'475 repetitions of Embench nettle-sha256',
        }, indent=2)+'\n')
        print(f'{variant}: finished', flush=True)
        if a.run_hardware:
            validate_hardware(a, directory, run)


def validate_hardware(args, directory, run):
    from cfu_fpga_report import extract
    soc = directory/'soc'
    metrics = extract(soc)
    if (not metrics['timing_met'] or metrics['timing_checks'].get('no_clock') != 0
            or metrics['timing_checks'].get('unconstrained_internal_endpoints') != 0):
        raise ValueError(f'{directory.name}: internal timing is not validated')
    record = json.loads((soc/'isaac_fpga_build.json').read_text())
    outputs = record.get('outputs_sha256', {})
    bit = soc/'gateware/digilent_arty.bit'
    if record['status'] not in ('build_finished', 'cache_hit') or str(bit.resolve()) not in outputs:
        raise ValueError('Missing completed bitstream provenance')
    for filename, digest in outputs.items():
        if hashlib.sha256(Path(filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f'FPGA output changed: {filename}')
    (directory/'physical_metrics.json').write_text(json.dumps(metrics, indent=2)+'\n')
    run('cfu_fpga_run.py', '--root', args.root, '--vivado', args.vivado,
        '--bitstream', bit, '--board-serial', args.board_serial, '--port', args.port,
        '--output', directory/'hardware',
        *(['--uart-container', args.uart_container] if args.uart_container else []),
        log=directory/'hardware.log')

if __name__ == '__main__':
    main()
