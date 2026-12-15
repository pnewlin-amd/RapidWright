# From this directory, run vivado -mode batch -source synthesize.tcl -tclargs build_50k
if {$argc != 1} { error "Expected a new output directory" }
set output [file normalize [lindex $argv 0]]
if {[file exists $output]} { error "Choose a new output directory" }
file mkdir $output
set here [file dirname [file normalize [info script]]]
read_verilog [file join $here pipeline.v]
synth_design -top pipeline_50k -part xcvp1902-vsva6865-1MP-e-S -mode out_of_context -flatten_hierarchy none
create_clock -name clk -period 5.000 [get_ports clk]
report_utilization -file [file join $output utilization.rpt]
write_checkpoint [file join $output pipeline_50k.dcp]
set edif [file join $output pipeline_50k.edf]
write_edif $edif
exec gzip -9n -- $edif
