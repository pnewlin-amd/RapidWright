// Each pipeline stage uses 100 six-input XORs and 100 registers.
module mix_stage (
    input wire clk,
    input wire [99:0] data,
    output reg [99:0] result
);
    genvar i;
    generate
        for (i = 0; i < 100; i = i + 1) begin : bits
            always @(posedge clk)
                result[i] <= data[i] ^ data[(i+1)%100] ^ data[(i+7)%100]
                           ^ data[(i+19)%100] ^ data[(i+31)%100] ^ data[(i+53)%100];
        end
    endgenerate
endmodule

module mix_block (
    input wire clk,
    input wire [99:0] data,
    output wire [99:0] result
);
    wire [99:0] stage [0:10];
    assign stage[0] = data;
    genvar i;
    generate
        for (i = 0; i < 10; i = i + 1) begin : stages
            mix_stage mixer(clk, stage[i], stage[i+1]);
        end
    endgenerate
    assign result = stage[10];
endmodule

// 50 blocks x 10 stages x 100 bits = 50,000 LUTs.
module pipeline_50k (
    input wire clk,
    input wire [99:0] data,
    output wire [99:0] result
);
    wire [99:0] block_data [0:50];
    assign block_data[0] = data;
    genvar i;
    generate
        for (i = 0; i < 50; i = i + 1) begin : blocks
            mix_block block_i(clk, block_data[i], block_data[i+1]);
        end
    endgenerate
    assign result = block_data[50];
endmodule
