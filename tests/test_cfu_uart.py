"""Exercise the real UART helper's programming-boundary handshake on a PTY."""
import os
from pathlib import Path
import pty
import select
import subprocess
import sys
import time


def test_capture_flush_acknowledges_boundary():
    master, slave = pty.openpty()
    helper = Path(__file__).resolve().parents[1]/'scripts/fpga_syn/firmware/uart_stream.py'
    process = subprocess.Popen([sys.executable, str(helper), os.ttyname(slave), '--control'],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    def until(marker):
        data = bytearray()
        deadline = time.monotonic()+5
        while marker not in data and time.monotonic() < deadline:
            if select.select([process.stdout], [], [], .1)[0]:
                data.extend(os.read(process.stdout.fileno(), 65536))
        assert marker in data
        return bytes(data)
    try:
        until(b'ISAAC_UART_READY\n')
        os.write(master, b'old-image-output\n')
        process.stdin.write(b'FLUSH\n')
        process.stdin.flush()
        until(b'ISAAC_UART_FLUSHED\n')
        os.write(master, b'new-image-output\n')
        assert until(b'new-image-output\n') == b'new-image-output\n'
        process.stdin.close()
        assert process.wait(timeout=5) == 0
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
        os.close(master)
        os.close(slave)


def test_fpga_sequence_rejects_modified_bitstream(tmp_path, monkeypatch):
    import hashlib
    import importlib.util
    import json
    from types import SimpleNamespace
    import pytest
    scripts = Path(__file__).resolve().parents[1]/'scripts'
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location('sequence_fpga', scripts/'cfu_sequence_fpga.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    import cfu_fpga_report
    monkeypatch.setattr(cfu_fpga_report, 'extract', lambda _: {
        'timing_met':True, 'timing_checks':{'no_clock':0,'unconstrained_internal_endpoints':0}})
    soc=tmp_path/'soc'
    (soc/'gateware').mkdir(parents=True)
    bit=soc/'gateware/digilent_arty.bit'
    bit.write_bytes(b'validated')
    record={'status':'build_finished','outputs_sha256':{str(bit):hashlib.sha256(bit.read_bytes()).hexdigest()}}
    (soc/'isaac_fpga_build.json').write_text(json.dumps(record))
    bit.write_bytes(b'changed')
    calls=[]
    with pytest.raises(ValueError, match='FPGA output changed'):
        module.validate_hardware(SimpleNamespace(), tmp_path, lambda *a, **kw:calls.append(a))
    assert calls == []
