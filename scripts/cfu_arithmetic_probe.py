#!/usr/bin/env python3
"""Generate and simulate arithmetic DAGs for CFU critical-path experiments."""
import argparse
import hashlib
import json
from pathlib import Path
import pickle
import random
import subprocess

import yaml
from isaac_toolkit.generate.hardware.cfu import generate
from tool.gen.tree_utils import Assignment, Operation, Ref, Register, Statements


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--multiplies',type=int,default=3)
    a=p.parse_args()
    if not 2<=a.multiplies<=6:p.error('Use 2 to 6 chained multiplies')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    def reg(name):return Register('X','gpr',children=[Ref(name)],out_types=['unsigned<32>'])
    def op(name,lhs,rhs):return Operation(name,children=[lhs,rhs],out_types=['unsigned<32>'])
    tree=op('MUL',reg('a'),reg('b'));expression='X[a] * X[b]'
    for _ in range(a.multiplies-1):
        tree=op('MUL',op('ADD',tree,reg('a')),reg('b'))
        expression=f'(({expression}) + X[a]) * X[b]'
    name=f'MUL_MADD_CHAIN{a.multiplies}'
    source=out/(name+'.core_desc')
    source.write_text('import "RVI.core_desc"\nInstructionSet XIsaac extends RV32I { instructions { '+name+' {\noperands: {\n'+
        '\n'.join(f'unsigned<5> {n} [[is_reg]] [[reg_class="GPR"]] [[reg_type="s32"]] [[{d}]];' for n,d in [('rd','out'),('a','in'),('b','in')])+
        '\n}\nencoding: auto;\nassembly: { "'+name.lower()+'", "{name(rd)}" };\nbehavior: { if(rd != 0) X[rd] = '+expression+'; }\n} } }\n')
    pickled=out/(name+'.pkl');pickled.write_bytes(pickle.dumps(Statements(children=[Assignment(children=[reg('rd'),tree])])) )
    props={'InstrName':name,'EncodingPolicy':'cfu','#Instrs':2*a.multiplies-1,
           'OperandNames':['rd','a','b'],'OperandDirs':['OUT','IN','IN'],'OperandTypes':['REG']*3,
           'OperandRegClasses':['GPR']*3,'OperandEncBits':[5]*3,
           **{f:0 for f in ['#Loads','#Stores','#Mems','#Branches','#Terminators']}}
    index=out/'index.yml';index.write_text(yaml.safe_dump({'candidates':[{'properties':props,'artifacts':{'tree':str(pickled),'cdsl':str(source)}}]}))
    manifest=out/'manifest.json';manifest.write_text(json.dumps({'schema':1,'policy':'cfu','opcode':11,'xlen':32,'instructions':{
        'XIsaac.'+name:{'function_id':0,'code':11,'mask':0xFE00707F,'operands':{'rd':'rd','rs1':'a','rs2':'b'},
        'source_sha256':hashlib.sha256(source.read_text().rstrip('\n').encode()).hexdigest()}}},indent=2)+'\n')
    cfg=out/'pipeline.yaml';cfg.write_text('pipeline:\n  stage_budget: 4\n  weights:\n    MUL: 3\n')
    rng=random.Random(2981)
    vectors=[(0,0),(0xffffffff,0xffffffff),(0x80000000,2),(1,0xffffffff)]
    vectors += [(rng.getrandbits(32),rng.getrandbits(32)) for _ in range(256)]
    calls=[]
    for x,y in vectors:
        expected=(x*y)&0xffffffff
        for _ in range(a.multiplies-1):expected=((expected+x)*y)&0xffffffff
        calls.append(f"check(32'h{x:08x},32'h{y:08x},32'h{expected:08x});")
    for variant,config in [('combined',None),('combined_pipeline',cfg)]:
        directory=out/variant
        report=generate(index,manifest,directory,pipeline_config=config)
        latency=report['response_latency_cycles']
        tb='''module tb;
reg clk=0;always #5 clk=~clk;
reg reset=1,cmd_valid=0,rsp_ready=0;
reg [9:0] cmd_payload_function_id=1023;
reg [31:0] cmd_payload_inputs_0=0,cmd_payload_inputs_1=0;
wire cmd_ready,rsp_valid;wire [31:0] rsp_payload_outputs_0;
Cfu dut(.*);
task check(input [31:0] a,b,expected);
integer n;begin
 @(negedge clk);if(!cmd_ready)$fatal(1,"not ready");
 cmd_valid=1;cmd_payload_function_id=0;cmd_payload_inputs_0=a;cmd_payload_inputs_1=b;
 @(posedge clk);#1;
 for(n=1;n<LATENCY;n=n+1)begin
  if(rsp_valid)$fatal(1,"early result");
  @(negedge clk);cmd_valid=0;cmd_payload_inputs_0=$random;cmd_payload_inputs_1=$random;
  @(posedge clk);#1;
 end
 if(!rsp_valid || rsp_payload_outputs_0!==expected)$fatal(1,"wrong result got=%h expected=%h",rsp_payload_outputs_0,expected);
 @(negedge clk);cmd_valid=0;
 repeat(3)begin @(posedge clk);#1;if(!rsp_valid || rsp_payload_outputs_0!==expected)$fatal(1,"backpressure");end
 @(negedge clk);rsp_ready=1;
 @(posedge clk);#1;
 @(negedge clk);rsp_ready=0;
end endtask
initial begin
 repeat(3)@(negedge clk);reset=0;
CALLS
 $display("PASS");$finish;
end
initial begin #1000000;$fatal(1,"timeout");end
endmodule
'''.replace('LATENCY',str(latency)).replace('CALLS','\n'.join(calls))
        (directory/'tb.sv').write_text(tb)
        subprocess.run(['iverilog','-g2012','-s','tb','-o',str(directory/'tb'),str(directory/'cfu.sv'),str(directory/'tb.sv')],check=True)
        result=subprocess.check_output(['vvp',str(directory/'tb')],text=True)
        assert 'PASS' in result
        (directory/'simulation.json').write_text(json.dumps({'passed':True,'vectors':len(vectors),
            'response_latency_cycles':latency,'multiplies':a.multiplies,'adds':a.multiplies-1,
            'diagnostic_only':True,'rtl_sha256':hashlib.sha256((directory/'cfu.sv').read_bytes()).hexdigest()},indent=2)+'\n')
        print(variant,latency,result.strip(),flush=True)


if __name__=='__main__':main()
