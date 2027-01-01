"""Keep executable-section data out of CFU instruction audits."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('cfu_audit', ROOT/'scripts/verify_cfu_disassembly.py')
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


@pytest.fixture
def manifest(tmp_path):
    path = tmp_path/'manifest.json'
    path.write_text(json.dumps({'schema': 1, 'policy': 'cfu', 'opcode': 11, 'xlen': 32,
        'instructions': {'XIsaac.ADD': {'function_id': 0, 'code': 11, 'mask': 0xfe00707f,
            'source_sha256': 'a'*64, 'operands': {'rd': 'rd', 'rs1': 'a', 'rs2': 'b'}}}}))
    return path


def test_data_rows_and_decoded_instruction(tmp_path, manifest):
    dump = tmp_path/'firmware.dump'
    dump.write_text('Disassembly of section .text:\n'
        '  20:\t00b5050b          \t.insn\t4, 0x00b5050b\n'
        '00000624 <crc_32_tab>:\n'
        ' 624:\te40ecf0b 9309ff9d 0a00ae27 7d079eb1     ........\n'
        ' 634:\te40ecf0b                             ....\n')
    result = audit.verify(dump, manifest)
    assert result['static_custom_instruction_count'] == 1
    assert result['sites'][0]['address'] == '0x20'


def test_baseline_data_is_not_custom(tmp_path, manifest):
    dump = tmp_path/'baseline.dump'
    dump.write_text('Disassembly of section .text:\n'
        '  20:\t00000013          \tnop\n'
        ' 624:\te40ecf0b 9309ff9d 0a00ae27 7d079eb1     ........\n')
    assert audit.verify(dump, manifest, expect_custom=False)['static_custom_instruction_count'] == 0


def test_unallocated_instruction_still_rejected(tmp_path, manifest):
    dump = tmp_path/'invalid.dump'
    dump.write_text('Disassembly of section .text:\n 624:\te40ecf0b          \t.insn\t4, 0xe40ecf0b\n')
    with pytest.raises(ValueError, match='Unallocated CFU'):
        audit.verify(dump, manifest)


@pytest.fixture
def sequence_manifest(tmp_path):
    path = tmp_path/'sequence.json'
    path.write_text(json.dumps({'schema': 1, 'policy': 'cfu_sequence', 'opcode': 11, 'xlen': 32,
        'operations': {'XIsaac.F3': {'inputs': ['a', 'b', 'c'], 'output': 'rd',
            'source_sha256': 'a'*64, 'tree_sha256': 'b'*64, 'prepare_id': 0, 'execute_id': 1},
            'XIsaac.F4': {'inputs': ['a', 'b', 'c', 'd'], 'output': 'rd',
            'source_sha256': 'c'*64, 'tree_sha256': 'd'*64, 'prepare_id': 2, 'execute_id': 3}}}))
    return path


def test_sequence_phase_audit(tmp_path, sequence_manifest):
    dump = tmp_path/'sequence.dump'
    dump.write_text('Disassembly of section .text:\n'
        '  20:\t00b5000b          \t.insn\t4, 0x00b5000b\n'
        '  24:\t0005150b          \t.insn\t4, 0x0005150b\n'
        '  28:\t00b5350b          \t.insn\t4, 0x00b5350b\n')
    result = audit.verify(dump, sequence_manifest)
    assert result['instruction_counts'] == {'XIsaac.F3.prepare': 1, 'XIsaac.F3.execute': 1, 'XIsaac.F4.execute': 1}


@pytest.mark.parametrize('word', ['00b5050b', '00b5150b'])
def test_sequence_fixed_fields_rejected(tmp_path, sequence_manifest, word):
    dump = tmp_path/'invalid.dump'
    dump.write_text(f'Disassembly of section .text:\n 20:\t{word}          \t.insn\t4, 0x{word}\n')
    with pytest.raises(ValueError, match='Invalid fixed fields'):
        audit.verify(dump, sequence_manifest)
