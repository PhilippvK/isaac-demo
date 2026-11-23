#!/usr/bin/env python3
"""Synthesis-only CFU pipeline trials gated by verified routed timing feedback."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

import yaml
from isaac_toolkit.generate.hardware.cfu_timing import analyze_vivado_timing


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_reuse(build, rtl, firmware, clock_hz, root, vivado):
    """Bind old timing to this RTL, ROM, constraint, driver, and tool sources."""
    from cfu_playground_sim import git
    record = json.loads((build/'isaac_fpga_build.json').read_text())
    if (record['status'] not in ('build_finished', 'cache_hit')
            or record['cpu_variant'] != 'full+cfu+debug' or record['clock_hz'] != clock_hz
            or sorted(record['inputs_sha256'].values()) != sorted([digest(rtl), digest(firmware)])
            or record['driver_sha256'] != digest(Path(__file__).with_name('cfu_arty.py'))
            or record['cfu_playground_revision'] != git(root, 'rev-parse', 'HEAD')
            or record['vivado_version'] != subprocess.check_output([str(vivado), '-version'], text=True)):
        raise ValueError('Baseline build does not match the requested design/tool configuration')
    for name, revision in record['dependencies'].items():
        path = root/'third_party/python'/name
        if git(path, 'rev-parse', 'HEAD') != revision:
            raise ValueError(f'Baseline dependency changed: {name}')
    for path, expected in record['tool_source_diffs_sha256'].items():
        if hashlib.sha256(git(Path(path), 'diff', 'HEAD', '--').encode()).hexdigest() != expected:
            raise ValueError(f'Baseline tool source changed: {path}')
    outputs = record.get('outputs_sha256', {})
    if any(str((build/'gateware'/name).resolve()) not in outputs
           for name in ('digilent_arty_timing.rpt', 'digilent_arty.bit')):
        raise ValueError('Baseline routed timing/bitstream is not recorded')
    for path, expected in outputs.items():
        if digest(path) != expected:
            raise ValueError(f'Baseline output changed: {path}')
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--index', type=Path, required=True)
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--firmware', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--vivado', type=Path, required=True)
    p.add_argument('--clock-hz', type=int, default=50000000)
    p.add_argument('--baseline-build', type=Path, help='Reuse only after source/input/output hash verification')
    p.add_argument('--pipeline-config', action='append', type=Path, help='Trial YAML, read only if the timing gate allows; repeat for multiple trials')
    p.add_argument('--minimum-slack-ns', type=float, default=0.0)
    p.add_argument('--critical-window-ns', type=float, default=0.05)
    a = p.parse_args()
    if (a.clock_hz <= 0 or any(not math.isfinite(v) or v < 0
                             for v in (a.minimum_slack_ns, a.critical_window_ns))):
        p.error('Clock must be positive; slack margin/window must be finite and nonnegative')
    out = a.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    record = {'schema':1, 'status':'started', 'programming':False, 'attempts':[], 'selected':None,
              'selection_basis':'timing feasibility and response latency; no measured program-speedup claim',
              'functional_validation':'required before execution; this driver performs synthesis only'}
    state = out/'auto_pipeline.json'
    state.write_text(json.dumps(record, indent=2)+'\n')
    try:
        policies = {c['properties']['EncodingPolicy'] for c in yaml.safe_load(a.index.read_text())['candidates']}
        if policies == {'cfu'}:
            from isaac_toolkit.generate.hardware.cfu import generate
        elif policies == {'cfu_sequence'}:
            from isaac_toolkit.generate.hardware.cfu_sequence import generate
        else:
            raise ValueError('Expected a nonempty uniform cfu or cfu_sequence candidate set')
        def emit(directory, config=None):
            report = generate(a.index, a.manifest, directory, pipeline_config=config)
            latency = report.get('response_latency_cycles', report.get('execute_latency_cycles'))
            if latency is None:
                # Sequence report describes each logical operation separately.
                latency = max(op['execute_latency_cycles'] for op in report['operations'].values())
            return latency
        def implement(directory, rtl):
            directory.mkdir(parents=True, exist_ok=True)
            command = [sys.executable, str(Path(__file__).with_name('cfu_arty.py')),
                       '--root', str(a.root.resolve()), '--cfu', str(rtl), '--firmware', str(a.firmware.resolve()),
                       '--output', str(directory/'soc'), '--vivado', str(a.vivado.resolve()),
                       '--clock-hz', str(a.clock_hz), '--build']
            with (directory/'build.log').open('w') as log:
                subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
            return directory/'soc'
        def inspect(build):
            return analyze_vivado_timing(build/'gateware/digilent_arty_timing.rpt',
                minimum_slack_ns=a.minimum_slack_ns, critical_window_ns=a.critical_window_ns)
        def acceptable(decision):
            return (decision['reason'] == 'timing_margin_already_met' and decision.get('wns_ns', -1) >= 0
                    and decision.get('whs_ns', -1) >= 0 and decision.get('all_constraints_met', False))
        baseline_rtl = out/'baseline/rtl'
        baseline_latency = emit(baseline_rtl)
        baseline_build = (a.baseline_build.resolve() if a.baseline_build else
                          implement(out/'baseline', baseline_rtl/'cfu.sv'))
        verify_reuse(baseline_build, baseline_rtl/'cfu.sv', a.firmware, a.clock_hz,
                     a.root.resolve(), a.vivado.resolve())
        record['baseline_build_record_sha256'] = digest(baseline_build/'isaac_fpga_build.json')
        record['input_sha256'] = {str(f.resolve()):digest(f) for f in (a.index, a.manifest, a.firmware)}
        gate = inspect(baseline_build)
        (out/'baseline_decision.json').write_text(json.dumps(gate, indent=2)+'\n')
        record['gate'] = gate
        baseline = {'name':'baseline', 'rtl':str(baseline_rtl/'cfu.sv'), 'build':str(baseline_build),
                    'response_latency_cycles':baseline_latency, 'timing_acceptable':acceptable(gate)}
        record['baseline'] = baseline
        choices = [baseline] if baseline['timing_acceptable'] else []
        if gate['try_pipeline']:
            configs = a.pipeline_config
            if not configs:
                config = out/'default_pipeline.yaml'
                config.write_text('pipeline:\n  stage_budget: 4\n  weights:\n    MUL: 3\n')
                configs = [config]
            for number, config in enumerate(configs):
                directory = out/f'trial{number}'
                latency = emit(directory/'rtl', config)
                trial = {'name':f'trial{number}', 'config':str(config.resolve()), 'config_sha256':digest(config),
                         'rtl':str(directory/'rtl/cfu.sv'), 'response_latency_cycles':latency}
                if latency <= baseline_latency:
                    trial.update(status='no_additional_stages', timing_acceptable=False)
                else:
                    build = implement(directory, directory/'rtl/cfu.sv')
                    decision = inspect(build)
                    trial.update(status='implemented', build=str(build), timing_acceptable=acceptable(decision),
                                 timing_decision=decision)
                    if trial['timing_acceptable']:
                        choices.append(trial)
                record['attempts'].append(trial)
        record['selected'] = min(choices, key=lambda c:c['response_latency_cycles']) if choices else None
        record['status'] = 'timing_candidate_selected' if choices else 'no_timing_feasible_candidate'
    except Exception as error:
        record.update(status='failed', error=str(error))
        raise
    finally:
        state.write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps({'status':record['status'], 'gate':gate['reason'],
                      'pipeline_trials':len(record['attempts']), 'selected':record['selected']}, indent=2))


if __name__ == '__main__':
    main()
