// SKY130 standard-cell controller core for a two-pump demonstrator.
// A power, safety, or pump-fault trip asynchronously clears the arm latch.
// The interlock must be deliberately re-armed after the trip is cleared.
module dual_pump_controller (
    input  wire       clk,
    input  wire       reset_n,
    input  wire       power_good,
    input  wire       safety_ok,
    input  wire [1:0] pump_fault,
    input  wire       auto_mode,
    input  wire [1:0] auto_request,
    input  wire [1:0] manual_request,
    input  wire       rearm,
    output wire       armed,
    output wire [1:0] pump_command
);
    wire trip_async = !reset_n || !power_good || !safety_ok || (|pump_fault);
    wire [1:0] selected_request = auto_mode ? auto_request : manual_request;
    reg arm_latch;

    assign armed = arm_latch;
    assign pump_command = selected_request & {2{arm_latch && power_good && safety_ok}} & ~pump_fault;

    always @(posedge clk or posedge trip_async) begin
        if (trip_async) begin
            arm_latch <= 1'b0;
        end else if (rearm && !(|auto_request) && !(|manual_request)) begin
            arm_latch <= 1'b1;
        end
    end
endmodule
