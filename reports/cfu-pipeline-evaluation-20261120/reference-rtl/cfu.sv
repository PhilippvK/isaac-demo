// Generated ISAAC CFU: one registered response slot, pure RV32 datapaths.
`timescale 1ns/1ps
module Cfu (
  input wire cmd_valid, output wire cmd_ready,
  input wire [9:0] cmd_payload_function_id,
  input wire [31:0] cmd_payload_inputs_0, cmd_payload_inputs_1,
  output reg rsp_valid, input wire rsp_ready,
  output reg [31:0] rsp_payload_outputs_0,
  input wire reset, clk
);
  wire [31:0] results [0:2];
  // XIsaac.CUSTOM4
  if (1) begin : op0
  wire [31:0] v0 = cmd_payload_inputs_0;
  wire [31:0] v1 = cmd_payload_inputs_1;
  wire [31:0] v2 = 8;
  wire [31:0] v3 = ($unsigned(32'(v1)) >> (v2 & 32'd31));
  wire [31:0] v4 = v3;
  wire [31:0] v5 = (v0 ^ v4);
  wire [31:0] v6 = v5;
  wire [31:0] v7 = v6;
    assign results[0] = v7;
  end
  // XIsaac.CUSTOM5
  if (1) begin : op1
  wire [31:0] v0 = cmd_payload_inputs_0;
  wire [31:0] v1 = cmd_payload_inputs_1;
  wire [31:0] v2 = (v0 ^ v1);
  wire [31:0] v3 = v2;
  wire [31:0] v4 = 255;
  wire [31:0] v5 = (v3 & v4);
  wire [31:0] v6 = v5;
  wire [31:0] v7 = v6;
    assign results[1] = v7;
  end
  // XIsaac.CUSTOM6
  if (1) begin : op2
  wire [31:0] v0 = cmd_payload_inputs_0;
  wire [31:0] v1 = cmd_payload_inputs_1;
  wire [31:0] v2 = 2;
  wire [31:0] v3 = ($unsigned(32'(v0)) << (v2 & 32'd31));
  wire [31:0] v4 = v3;
  wire [31:0] v5 = (v1 + v4);
  wire [31:0] v6 = v5;
  wire [31:0] v7 = v6;
    assign results[2] = v7;
  end
  reg [31:0] selected_result;
  always @* begin
    selected_result = 32'b0;
    case (cmd_payload_function_id)
      10'd4: selected_result = results[0];
      10'd5: selected_result = results[1];
      10'd6: selected_result = results[2];
      default: selected_result = 32'b0;
    endcase
  end
  assign cmd_ready = !reset && (!rsp_valid || rsp_ready);
  always @(posedge clk) begin
    if (reset) begin
      rsp_valid <= 1'b0;
      rsp_payload_outputs_0 <= 32'b0;
    end else if (cmd_ready) begin
      rsp_valid <= cmd_valid;
      if (cmd_valid) rsp_payload_outputs_0 <= selected_result;
    end
  end
endmodule
