set_thread_count 1
set pdk sky130hd
read_lef $pdk/lef/sky130_fd_sc_hd.tlef
read_lef $pdk/lef/sky130_fd_sc_hd_merged.lef
read_liberty $pdk/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_verilog synth.v
link_design dual_pump_controller
read_sdc constraint.sdc
source $pdk/setRC.tcl

# Space for both VDD and VSS stripes. Align the core to unithd rows.
initialize_floorplan -site unithd -die_area {0 0 64 64} -core_area {10.12 10.88 53.82 51.68}
source $pdk/make_tracks.tcl
set ::env(MIN_ROUTING_LAYER) met1
set ::env(MIN_CLK_ROUTING_LAYER) met3
set ::env(MAX_ROUTING_LAYER) met5
source $pdk/fastroute.tcl
set ::env(TAP_CELL_NAME) sky130_fd_sc_hd__tapvpwrvgnd_1
source $pdk/tapcell.tcl
source $pdk/global_connect.tcl
global_connect
source $pdk/pdn.tcl
pdngen

source io_constraints.tcl
place_pins -hor_layers met3 -ver_layers met2
global_placement -density 0.35
detailed_placement
estimate_parasitics -placement
# The one register is a single sink. CTS reports its skip explicitly.
clock_tree_synthesis -buf_list sky130_fd_sc_hd__clkbuf_4 -root_buf sky130_fd_sc_hd__clkbuf_4
set_propagated_clock [all_clocks]
detailed_placement
check_placement -verbose

global_route
estimate_parasitics -global_routing
detailed_route -output_drc route.drc
if {![design_is_routed -verbose]} {error "Open routes"}
if {[check_antennas -report_file antenna.rpt] != 0} {error "Antenna violations"}

# Omit physical taps from the logic simulator but retain them in CDL and GDS.
write_verilog -remove_cells {sky130_fd_sc_hd__tapvpwrvgnd_1} logic.v
write_cdl -masters $pdk/cdl/sky130hd.cdl top.cdl
filler_placement {
  sky130_fd_sc_hd__fill_1 sky130_fd_sc_hd__fill_2
  sky130_fd_sc_hd__fill_4 sky130_fd_sc_hd__fill_8
}
global_connect
check_placement -verbose
check_power_grid -net VDD
check_power_grid -net VSS

# Feed extracted interconnect back to OpenSTA for the final slacks.
define_process_corner -ext_model_index 0 X
extract_parasitics -ext_model_file $pdk/rcx_patterns.rules
write_spef route.spef
read_spef route.spef
report_checks -path_delay min_max
report_design_area
write_def layout.def
puts "SETUP=[sta::worst_slack -max] HOLD=[sta::worst_slack -min]"
