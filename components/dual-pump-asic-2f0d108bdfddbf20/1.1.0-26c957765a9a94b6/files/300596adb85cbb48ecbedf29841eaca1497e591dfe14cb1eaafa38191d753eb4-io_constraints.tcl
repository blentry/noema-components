set_io_pin_constraint -pin_names {
    clk armed auto_mode auto_request[0] auto_request[1] manual_request[0]
    manual_request[1] power_good pump_command[0] pump_command[1]
    pump_fault[0] pump_fault[1] rearm reset_n safety_ok
} -region right:4-60 -group -order
