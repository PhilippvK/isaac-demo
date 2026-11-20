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
  reg [0:0] remaining;
  wire [31:0] results [0:2];
  if (1) begin : op0
  reg [31:0] p0;
  wire [31:0] v0 = (prepared_inputs_1 ^ cmd_payload_inputs_0);
  wire [31:0] v1 = (prepared_inputs_0 & v0);
  wire [31:0] v2 = (cmd_payload_inputs_0 ^ v1);
  always @(posedge clk) begin
    p0 <= v2;
  end
    assign results[0] = p0;
  end
  if (1) begin : op1
  reg [31:0] p0;
  wire [31:0] v0 = (prepared_inputs_0 & prepared_inputs_1);
  wire [31:0] v1 = (prepared_inputs_0 ^ prepared_inputs_1);
  wire [31:0] v2 = (cmd_payload_inputs_0 & v1);
  wire [31:0] v3 = (v0 ^ v2);
  always @(posedge clk) begin
    p0 <= v3;
  end
    assign results[1] = p0;
  end
  if (1) begin : op2
  reg [31:0] p0;
  reg [31:0] p1;
  reg [31:0] p2;
  wire [31:0] v0 = 6;
  wire [31:0] v1 = ($unsigned(32'(prepared_inputs_1)) >> (v0 & 32'd31));
  wire [31:0] v2 = 26;
  wire [31:0] v3 = ($unsigned(32'(prepared_inputs_1)) << (v2 & 32'd31));
  wire [31:0] v4 = (v1 | v3);
  wire [31:0] v5 = 11;
  wire [31:0] v6 = ($unsigned(32'(prepared_inputs_1)) >> (v5 & 32'd31));
  wire [31:0] v7 = 21;
  wire [31:0] v8 = ($unsigned(32'(prepared_inputs_1)) << (v7 & 32'd31));
  wire [31:0] v9 = (v6 | v8);
  wire [31:0] v10 = (v4 ^ v9);
  wire [31:0] v11 = 25;
  wire [31:0] v12 = ($unsigned(32'(prepared_inputs_1)) >> (v11 & 32'd31));
  wire [31:0] v13 = 7;
  wire [31:0] v14 = ($unsigned(32'(prepared_inputs_1)) << (v13 & 32'd31));
  wire [31:0] v15 = (v12 | v14);
  wire [31:0] v16 = (v10 ^ v15);
  wire [31:0] v17 = (p0 + p1);
  wire [31:0] v18 = (cmd_payload_inputs_0 ^ cmd_payload_inputs_1);
  wire [31:0] v19 = (prepared_inputs_1 & v18);
  wire [31:0] v20 = (cmd_payload_inputs_1 ^ v19);
  wire [31:0] v21 = (v17 + p2);
  always @(posedge clk) begin
    p0 <= prepared_inputs_0;
    p1 <= v16;
    p2 <= v20;
  end
    assign results[2] = v21;
  end
  reg [31:0] selected_result;
  wire [9:0] selected_function = busy ? active_function : cmd_payload_function_id;
  always @* begin
    selected_result = 0;
    case (selected_function)
      10'd1: selected_result = results[0];
      10'd3: selected_result = results[1];
      10'd5: selected_result = results[2];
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
              remaining <= 1;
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
              remaining <= 1;
            end
          end
          10'd4: begin
            prepared_inputs_0 <= cmd_payload_inputs_0;
            prepared_inputs_1 <= cmd_payload_inputs_1;
            prepared_tag <= 10'd5;
            prepared_valid <= 1'b1;
            rsp_valid <= 1'b1;
            rsp_payload_outputs_0 <= 0;
          end
          10'd5: begin
            prepared_valid <= 1'b0;
            if (!prepared_valid || prepared_tag != 10'd5) begin
              protocol_error <= 1'b1;
              rsp_valid <= 1'b1;
              rsp_payload_outputs_0 <= 32'hbad0cf00;
            end else begin

              busy <= 1'b1;
              active_function <= 10'd5;
              remaining <= 1;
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
