// Experimental CFU sequences: one prepared slot, one operation in flight.
`timescale 1ns/1ps
module Cfu (
  input wire cmd_valid, output wire cmd_ready,
  input wire [9:0] cmd_payload_function_id,
  input wire [31:0] cmd_payload_inputs_0, cmd_payload_inputs_1,
  output reg rsp_valid, input wire rsp_ready,
  output reg [31:0] rsp_payload_outputs_0,
  input wire reset, clk
);
  reg [31:0] prepared_inputs_0, prepared_inputs_1;
  reg [9:0] prepared_tag, active_function;
  reg prepared_valid, busy;
  // Sticky simulation-visible diagnostic; reset clears it. No extra public port.
  reg protocol_error;
  reg [1:0] remaining;
  wire [31:0] results [0:1];
  if (1) begin : op0
  reg [31:0] p0;
  reg [31:0] p1;
  reg [31:0] p2;
  wire [31:0] v0 = (prepared_inputs_0 + prepared_inputs_1);
  wire [31:0] v1 = (p1 ^ p0);
  always @(posedge clk) begin
    p0 <= cmd_payload_inputs_0;
    p1 <= v0;
    p2 <= v1;
  end
    assign results[0] = p2;
  end
  if (1) begin : op1
  reg [31:0] p0;
  reg [31:0] p1;
  reg [31:0] p2;
  reg [31:0] p3;
  reg [31:0] p4;
  wire [31:0] v0 = (prepared_inputs_0 ^ prepared_inputs_1);
  wire [31:0] v1 = (p1 + p0);
  wire [31:0] v2 = (p4 * p3);
  always @(posedge clk) begin
    p0 <= cmd_payload_inputs_0;
    p1 <= v0;
    p2 <= cmd_payload_inputs_1;
    p3 <= p2;
    p4 <= v1;
  end
    assign results[1] = v2;
  end
  reg [31:0] selected_result;
  wire [9:0] selected_function = busy ? active_function : cmd_payload_function_id;
  always @* begin
    selected_result = 0;
    case (selected_function)
      10'd1: selected_result = results[0];
      10'd3: selected_result = results[1];
      default: selected_result = 0;
    endcase
  end
  assign cmd_ready = !reset && !busy && (!rsp_valid || rsp_ready);
  always @(posedge clk) begin
    if (reset) begin
      prepared_inputs_0 <= 0;
      prepared_inputs_1 <= 0;
      prepared_tag <= 0;
      prepared_valid <= 0;
      active_function <= 0;
      busy <= 0;
      remaining <= 0;
      protocol_error <= 0;
      rsp_valid <= 0;
      rsp_payload_outputs_0 <= 0;
    end else begin
      if (rsp_valid && rsp_ready) rsp_valid <= 0;
      if (cmd_valid && cmd_ready) begin
        case (cmd_payload_function_id)
          10'd0: begin
            prepared_inputs_0 <= cmd_payload_inputs_0;
            prepared_inputs_1 <= cmd_payload_inputs_1;
            prepared_tag <= 10'd1;
            prepared_valid <= 1'b1;
            rsp_valid <= 1'b1;
            rsp_payload_outputs_0 <= 0;
          end
          10'd1: begin
            prepared_valid <= 1'b0;
            if (!prepared_valid || prepared_tag != 10'd1) begin
              protocol_error <= 1'b1;
              rsp_valid <= 1'b1;
              rsp_payload_outputs_0 <= 32'hbad0cf00;
            end else begin

              busy <= 1'b1;
              active_function <= 10'd1;
              remaining <= 2;
            end
          end
          10'd2: begin
            prepared_inputs_0 <= cmd_payload_inputs_0;
            prepared_inputs_1 <= cmd_payload_inputs_1;
            prepared_tag <= 10'd3;
            prepared_valid <= 1'b1;
            rsp_valid <= 1'b1;
            rsp_payload_outputs_0 <= 0;
          end
          10'd3: begin
            prepared_valid <= 1'b0;
            if (!prepared_valid || prepared_tag != 10'd3) begin
              protocol_error <= 1'b1;
              rsp_valid <= 1'b1;
              rsp_payload_outputs_0 <= 32'hbad0cf00;
            end else begin

              busy <= 1'b1;
              active_function <= 10'd3;
              remaining <= 2;
            end
          end
          default: begin rsp_valid <= 1'b1; rsp_payload_outputs_0 <= 0; end
        endcase
      end else if (busy) begin
        if (remaining == 1) begin
          busy <= 0;
          remaining <= 0;
          rsp_valid <= 1'b1;
          rsp_payload_outputs_0 <= selected_result;
        end else remaining <= remaining - 1'b1;
      end
    end
  end
endmodule
