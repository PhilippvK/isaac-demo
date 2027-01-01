#!/usr/bin/env python3
"""Find whether arithmetic CFU paths limit a complete SoC; never accesses a board."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from cfu_fpga_report import extract
from cfu_clock_sweep_report import functional_setup


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--probe',type=Path,required=True)
    p.add_argument('--firmware',type=Path,required=True,help='Existing board-linked ROM image; not executed here')
    p.add_argument('--vivado',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--frequencies-mhz',nargs='+',type=int,default=[100,50])
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    for mhz in a.frequencies_mhz:
        for variant in ['combined','combined_pipeline']:
            directory=out/f'{mhz}MHz'/variant;directory.mkdir(parents=True,exist_ok=True)
            cmd=[sys.executable,str(Path(__file__).with_name('cfu_arty.py')),'--root',str(a.root.resolve()),
                 '--cfu',str(a.probe.resolve()/variant/'cfu.sv'),'--firmware',str(a.firmware.resolve()),
                 '--vivado',str(a.vivado.resolve()),'--output',str(directory/'soc'),'--clock-hz',str(mhz*1000000),'--build']
            print(mhz,variant,'synthesis and routing',flush=True)
            with (directory/'build.log').open('w') as f:result=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
            physical=extract(directory/'soc')
            path=functional_setup((directory/'soc/gateware/digilent_arty_timing.rpt').read_text())
            cfu_limited=bool(path and ('Cfu/' in path['source'] or 'Cfu/' in path['destination']))
            report={'requested_mhz':mhz,'variant':variant,'build_returncode':result.returncode,
                    'physical':physical,'worst_functional_setup_path':path,
                    'worst_functional_path_has_cfu_endpoint':cfu_limited,
                    'probe_simulation':json.loads((a.probe/variant/'simulation.json').read_text()),
                    'scope':'Synthetic existing-instruction DAG; timing experiment only, no program runtime or board execution'}
            (directory/'result.json').write_text(json.dumps(report,indent=2)+'\n')
            print(mhz,variant,'WNS',physical['wns_ns'],'critical',path,flush=True)

if __name__=='__main__':main()
