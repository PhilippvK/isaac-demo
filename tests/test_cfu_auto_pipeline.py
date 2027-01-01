"""Do not use stale implementation evidence to decide automatic pipelining."""
import importlib.util
import json
from pathlib import Path

import pytest


@pytest.fixture
def reuse(tmp_path, monkeypatch):
    scripts = Path(__file__).resolve().parents[1]/'scripts'
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location('cfu_auto_pipeline', scripts/'cfu_auto_pipeline.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    import cfu_playground_sim
    monkeypatch.setattr(cfu_playground_sim, 'git', lambda *a:'pin')
    monkeypatch.setattr(module.subprocess, 'check_output', lambda *a, **kw:'Vivado test')
    build = tmp_path/'build'
    gateware = build/'gateware';gateware.mkdir(parents=True)
    rtl = tmp_path/'cfu.sv';rtl.write_text('test RTL')
    firmware = tmp_path/'firmware.bin';firmware.write_bytes(b'ROM')
    timing = gateware/'digilent_arty_timing.rpt';timing.write_text('routed timing')
    bit = gateware/'digilent_arty.bit';bit.write_bytes(b'configuration')
    record = {'status':'build_finished','cpu_variant':'full+cfu+debug','clock_hz':75000000,
              'inputs_sha256':{str(rtl):module.digest(rtl),str(firmware):module.digest(firmware)},
              'driver_sha256':module.digest(scripts/'cfu_arty.py'),
              'cfu_playground_revision':'pin','vivado_version':'Vivado test','dependencies':{},
              'tool_source_diffs_sha256':{},'outputs_sha256':{str(f):module.digest(f) for f in [timing,bit]}}
    (build/'isaac_fpga_build.json').write_text(json.dumps(record))
    def verify():return module.verify_reuse(build,rtl,firmware,75000000,tmp_path,Path('/tools/vivado'))
    return verify,rtl,firmware,timing,build


def test_matching_routed_evidence_can_be_reused(reuse):
    assert reuse[0]() ['clock_hz']==75000000


@pytest.mark.parametrize('item',[1,2,3])
def test_modified_rtl_rom_or_report_rejected(reuse,item):
    reuse[item].write_bytes(b'changed')
    with pytest.raises(ValueError):reuse[0]()


def test_different_constraint_rejected(reuse):
    record=reuse[4]/'isaac_fpga_build.json'
    data=json.loads(record.read_text());data['clock_hz']=100000000
    record.write_text(json.dumps(data))
    with pytest.raises(ValueError):reuse[0]()


@pytest.mark.parametrize('extra',[
    ['--auto-pipeline'],
    ['--auto-pipeline','--runner','fpga','--vivado','/tools/vivado','--board-serial','board','--serial-port','port'],
    ['--auto-pipeline','--runner','fpga','--vivado','/tools/vivado','--synthesize-only','--pipeline-config','manual.yaml'],
])
def test_evaluation_rejects_auto_pipeline_without_synthesis_only_or_with_manual_config(tmp_path,monkeypatch,capsys,extra):
    script=Path(__file__).resolve().parents[1]/'scripts/cfu_evaluate.py'
    spec=importlib.util.spec_from_file_location('cfu_evaluate_guard',script)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    command=[str(script),'--run-dir',str(tmp_path),'--root',str(tmp_path),
             '--benchmark-dir',str(tmp_path),'--support-dir',str(tmp_path),'--gnu',str(tmp_path),*extra]
    monkeypatch.setattr('sys.argv',command)
    with pytest.raises(SystemExit) as error:module.main()
    assert error.value.code==2
    assert '--auto-pipeline requires' in capsys.readouterr().err
