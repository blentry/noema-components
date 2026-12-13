// Two-channel low-voltage pump command interlock.
// This module only gates logic-level requests. It is not a motor driver.
module dual_pump_interlock (
    input wire auto_mode,
    input wire [1:0] auto_request,
    input wire [1:0] manual_request,
    input wire safety_ok,
    input wire [1:0] pump_fault,
    output wire [1:0] pump_command
);
    wire [1:0] selected_request = auto_mode ? auto_request : manual_request;
    assign pump_command = selected_request & {2{safety_ok}} & ~pump_fault;
endmodule
