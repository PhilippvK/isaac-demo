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
  reg [31:0] p0;
  reg [31:0] p1;
  wire [31:0] v0 = cmd_payload_inputs_0;
  wire [31:0] v1 = cmd_payload_inputs_1;
  wire [31:0] v2 = 8;
  wire [31:0] v3 = ($unsigned(32'(v1)) >> (v2 & 32'd31));
  wire [31:0] v4 = v3;
  wire [31:0] v5 = (p0 ^ p1);
  wire [31:0] v6 = v5;
  wire [31:0] v7 = v6;
  always @(posedge clk) begin
    p0 <= v0;
    p1 <= v4;
  end
    assign results[0] = v7;
  end
  // XIsaac.CUSTOM5
  if (1) begin : op1
  reg [31:0] p0;
  reg [31:0] p1;
  wire [31:0] v0 = cmd_payload_inputs_0;
  wire [31:0] v1 = cmd_payload_inputs_1;
  wire [31:0] v2 = (v0 ^ v1);
  wire [31:0] v3 = v2;
  wire [31:0] v4 = 255;
  wire [31:0] v5 = (p0 & p1);
  wire [31:0] v6 = v5;
  wire [31:0] v7 = v6;
  always @(posedge clk) begin
    p0 <= v3;
    p1 <= v4;
  end
    assign results[1] = v7;
  end
  // XIsaac.CUSTOM6
  if (1) begin : op2
  reg [31:0] p0;
  reg [31:0] p1;
  wire [31:0] v0 = cmd_payload_inputs_0;
  wire [31:0] v1 = cmd_payload_inputs_1;
  wire [31:0] v2 = 2;
  wire [31:0] v3 = ($unsigned(32'(v0)) << (v2 & 32'd31));
  wire [31:0] v4 = v3;
  wire [31:0] v5 = (p0 + p1);
  wire [31:0] v6 = v5;
  wire [31:0] v7 = v6;
  always @(posedge clk) begin
    p0 <= v1;
    p1 <= v4;
  end
    assign results[2] = v7;
  end
  reg [31:0] selected_result;
  always @* begin
    selected_result = 32'b0;
    case (selected_function)
      10'd4: selected_result = results[0];
      10'd5: selected_result = results[1];
      10'd6: selected_result = results[2];
      default: selected_result = 32'b0;
    endcase
  end

  reg busy;
  reg [9:0] active_function;
  reg [0:0] remaining;
  wire [9:0] selected_function = busy ? active_function : cmd_payload_function_id;
  assign cmd_ready = !reset && !busy && (!rsp_valid || rsp_ready);
  always @(posedge clk) begin
    if (reset) begin
      busy <= 1'b0;
      remaining <= 0;
      active_function <= 0;
      rsp_valid <= 1'b0;
      rsp_payload_outputs_0 <= 0;
    end else begin
      if (rsp_valid && rsp_ready) rsp_valid <= 1'b0;
      if (cmd_valid && cmd_ready) begin
        active_function <= cmd_payload_function_id;
        remaining <= 1;
        busy <= 1'b1;
      end else if (busy) begin
        if (remaining == 1) begin
          busy <= 1'b0;
          remaining <= 0;
          rsp_valid <= 1'b1;
          rsp_payload_outputs_0 <= selected_result;
        end else remaining <= remaining - 1'b1;
      end
    end
  end
endmodule
