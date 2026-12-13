current_design dual_pump_controller

set clock_period 20.0
create_clock -name clk -period $clock_period [get_ports clk]
set_input_delay 1.0 -clock clk [get_ports {reset_n power_good safety_ok pump_fault[*] auto_mode auto_request[*] manual_request[*] rearm}]
set_output_delay 1.0 -clock clk [get_ports {armed pump_command[*]}]
set_false_path -from [get_ports {reset_n power_good safety_ok pump_fault[*]}]
