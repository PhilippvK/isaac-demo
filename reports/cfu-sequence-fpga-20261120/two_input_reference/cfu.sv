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
  wire [31:0] results [0:0];
  // XIsaac.SHA_HSIGMA2
  if (1) begin : op0
  wire [31:0] v0 = 6;
  wire [31:0] v1 = ($unsigned(32'(cmd_payload_inputs_1)) >> (v0 & 32'd31));
  wire [31:0] v2 = 26;
  wire [31:0] v3 = ($unsigned(32'(cmd_payload_inputs_1)) << (v2 & 32'd31));
  wire [31:0] v4 = (v1 | v3);
  wire [31:0] v5 = 11;
  wire [31:0] v6 = ($unsigned(32'(cmd_payload_inputs_1)) >> (v5 & 32'd31));
  wire [31:0] v7 = 21;
  wire [31:0] v8 = ($unsigned(32'(cmd_payload_inputs_1)) << (v7 & 32'd31));
  wire [31:0] v9 = (v6 | v8);
  wire [31:0] v10 = (v4 ^ v9);
  wire [31:0] v11 = 25;
  wire [31:0] v12 = ($unsigned(32'(cmd_payload_inputs_1)) >> (v11 & 32'd31));
  wire [31:0] v13 = 7;
  wire [31:0] v14 = ($unsigned(32'(cmd_payload_inputs_1)) << (v13 & 32'd31));
  wire [31:0] v15 = (v12 | v14);
  wire [31:0] v16 = (v10 ^ v15);
  wire [31:0] v17 = (cmd_payload_inputs_0 + v16);
    assign results[0] = v17;
  end
  reg [31:0] selected_result;
  always @* begin
    selected_result = 32'b0;
    case (cmd_payload_function_id)
      10'd0: selected_result = results[0];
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
