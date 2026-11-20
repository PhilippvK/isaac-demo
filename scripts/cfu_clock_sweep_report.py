#!/usr/bin/env python3
"""Archive synthesis-only clock sweeps and plot feasible cycle-based runtime estimates."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil


def functional_setup(timing):
    """Exclude the fixed max-delay reset synchronizer from clock-period paths."""
    paths=[]
    for block in re.split(r'(?=^Slack \()',timing,flags=re.MULTILINE)[1:]:
        if ('Path Type:              Setup' not in block or 'Path Group:             main_crg_clkout0' not in block
                or 'MaxDelay Path' in block):
            continue
        slack=re.search(r'^Slack \([^)]*\)\s*:\s*([-0-9.]+)ns',block)
        source=re.search(r'^  Source:\s*(.+)',block,re.MULTILINE)
        dest=re.search(r'^  Destination:\s*(.+)',block,re.MULTILINE)
        if slack and source and dest:
            paths.append({'slack_ns':float(slack[1]),'source':source[1].strip(),'destination':dest[1].strip()})
    return min(paths,key=lambda p:p['slack_ns']) if paths else None


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sweep',nargs='+',type=Path,required=True)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for variant in ['combined','combined_pipeline']:
        ref=a.reference/variant
        physical=json.loads((ref/'physical_metrics.json').read_text())
        run=json.loads((ref/'hardware/fpga_run.json').read_text())
        cycles=run['metrics']['cycles']
        rows.append({'frequency_mhz':50,'actual_frequency_mhz':50,'variant':variant,'timing_feasible':True,
                     'measured_cycles_at_50mhz':cycles,'estimated_runtime_ms':cycles/50000,
                     **{k:physical[k] for k in ['wns_ns','whs_ns','tns_ns','luts','flip_flops']},
                     'functional_setup':functional_setup((ref/'soc/gateware/digilent_arty_timing.rpt').read_text())})
    for sweep in a.sweep:
        for source in sorted(sweep.glob('*MHz/*/result.json')):
            result=json.loads(source.read_text());physical=result['physical']
            row={k:result[k] for k in ['frequency_mhz','variant','timing_feasible','measured_cycles_at_50mhz','estimated_runtime_ms']}
            row['actual_frequency_mhz']=result.get('actual_frequency_mhz',physical['constrained_frequency_mhz'])
            row.update({k:physical[k] for k in ['wns_ns','whs_ns','tns_ns','luts','flip_flops']})
            row['functional_setup']=functional_setup((source.parent/'soc/gateware/digilent_arty_timing.rpt').read_text())
            key=(row['frequency_mhz'],row['variant'])
            if any((r['frequency_mhz'],r['variant'])==key for r in rows):
                raise ValueError(f'Duplicate point {key}')
            rows.append(row)
            target=out/source.parent.parent.name/source.parent.name
            for sub,patterns in [('', ['result.json']),('soc',['csr.json','isaac_fpga_build.json']),
                                 ('soc/gateware',['*timing*.rpt','*utilization*.rpt','*route_status.rpt','*drc.rpt','*.xdc','*.tcl'])]:
                dest=target/sub;dest.mkdir(parents=True,exist_ok=True)
                for pattern in patterns:
                    for f in (source.parent/sub).glob(pattern):shutil.copy2(f,dest/f.name)
    rows.sort(key=lambda r:(r['frequency_mhz'],r['variant']))
    best={v:min((r for r in rows if r['variant']==v and r['timing_feasible']),key=lambda r:r['estimated_runtime_ms'])
          for v in ['combined','combined_pipeline']}
    (out/'summary.json').write_text(json.dumps({'points':rows,'best_feasible':best,
        'runtime_basis':'50 MHz board-measured cycles divided by target MHz; higher-clock runtimes are estimates',
        'programming':'No board access or programming in this sweep'},indent=2)+'\n')
    with (out/'summary.csv').open('w') as f:
        flat=[{k:v for k,v in r.items() if k!='functional_setup'} for r in rows]
        w=csv.DictWriter(f,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    for variant,label in [('combined','Non-pipelined'),('combined_pipeline','Pipelined')]:
        points=[r for r in rows if r['variant']==variant]
        color=axes[0].plot([r['actual_frequency_mhz'] for r in points],[r['estimated_runtime_ms'] for r in points],label=label)[0].get_color()
        for r in points:
            axes[0].plot(r['actual_frequency_mhz'],r['estimated_runtime_ms'],marker='o' if r['timing_feasible'] else 'x',color=color)
        axes[1].plot([r['actual_frequency_mhz'] for r in points],[r['wns_ns'] for r in points],'-o',label=label,color=color)
    axes[0].set(xlabel='System clock (MHz)',ylabel='Estimated SHA-256 runtime (ms)',title='Circles meet timing; crosses fail timing')
    axes[1].set(xlabel='System clock (MHz)',ylabel='Routed worst setup slack (ns)',title='Whole-SoC timing, including reset constraints')
    axes[1].axhline(0,color='black',linewidth=.7)
    for ax in axes:ax.grid(alpha=.25);ax.legend()
    fig.savefig(out/'clock-sweep.svg');fig.savefig(out/'clock-sweep.png',dpi=160)
    (out/'SHA256SUMS.json').write_text(json.dumps({str(f.relative_to(out)):hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(out.rglob('*')) if f.is_file() and f.name!='SHA256SUMS.json'},indent=2)+'\n')
    print(json.dumps(best,indent=2))


if __name__=='__main__':main()
