`timescale 1ns/1ps

module tb_dual_pump_controller;
    reg clk = 1'b0;
    reg reset_n = 1'b1;
    reg power_good = 1'b1;
    reg safety_ok = 1'b1;
    reg [1:0] pump_fault = 2'b00;
    reg auto_mode = 1'b0;
    reg [1:0] auto_request = 2'b00;
    reg [1:0] manual_request = 2'b00;
    reg rearm = 1'b0;
    wire armed;
    wire [1:0] pump_command;
    integer checks = 0;

    dual_pump_controller dut (
        .clk(clk),
        .reset_n(reset_n),
        .power_good(power_good),
        .safety_ok(safety_ok),
        .pump_fault(pump_fault),
        .auto_mode(auto_mode),
        .auto_request(auto_request),
        .manual_request(manual_request),
        .rearm(rearm),
        .armed(armed),
        .pump_command(pump_command)
    );

    // Match the 20 ns clock in constraint.sdc.
    always #10 clk = !clk;

    task expect_state(input [1:0] command, input expected_armed, input [255:0] label_text);
        begin
            #1;
            checks = checks + 1;
            if (pump_command !== command || armed !== expected_armed) begin
                $display("FAIL:%0s: command=%b armed=%b expected=%b/%b at %0t",
                    label_text, pump_command, armed, command, expected_armed, $time);
                $fatal(1);
            end
            $display("OBS:%0d:%0t:%b:%b", checks, $time, armed, pump_command);
        end
    endtask

    task wait_rise;
        begin
            @(posedge clk);
            #1;
        end
    endtask

    initial begin
        #1;
        reset_n = 1'b0;
        #1;
        expect_state(2'b00, 1'b0, "cold_reset");

        reset_n = 1'b1;
        power_good = 1'b1;
        safety_ok = 1'b1;
        auto_mode = 1'b1;
        auto_request = 2'b11;
        wait_rise();
        expect_state(2'b00, 1'b0, "boot_requires_rearm");

        auto_request = 2'b00;
        rearm = 1'b1;
        wait_rise();
        expect_state(2'b00, 1'b1, "deliberate_rearm");
        rearm = 1'b0;

        auto_request = 2'b01;
        wait_rise();
        expect_state(2'b01, 1'b1, "automatic_pump_one");
        auto_request = 2'b10;
        wait_rise();
        expect_state(2'b10, 1'b1, "automatic_pump_two");
        auto_request = 2'b11;
        wait_rise();
        expect_state(2'b11, 1'b1, "both_pumps_requested");

        auto_mode = 1'b0;
        manual_request = 2'b10;
        wait_rise();
        expect_state(2'b10, 1'b1, "manual_request_selected");

        #2;
        pump_fault = 2'b01;
        expect_state(2'b00, 1'b0, "fault_asynchronously_trips_all_outputs");
        #2;
        pump_fault = 2'b00;
        #2;
        expect_state(2'b00, 1'b0, "fault_clear_does_not_rearm");
        manual_request = 2'b00;
        auto_request = 2'b00;
        rearm = 1'b1;
        wait_rise();
        expect_state(2'b00, 1'b1, "fault_recovery_requires_rearm");
        rearm = 1'b0;

        manual_request = 2'b11;
        wait_rise();
        expect_state(2'b11, 1'b1, "manual_both_pumps");
        #2;
        power_good = 1'b0;
        expect_state(2'b00, 1'b0, "power_loss_asynchronously_trips");
        #2;
        power_good = 1'b1;
        #2;
        expect_state(2'b00, 1'b0, "power_restore_stays_locked_out");
        manual_request = 2'b00;
        rearm = 1'b1;
        wait_rise();
        expect_state(2'b00, 1'b1, "power_recovery_requires_rearm");
        rearm = 1'b0;

        manual_request = 2'b01;
        wait_rise();
        expect_state(2'b01, 1'b1, "running_before_safety_trip");
        #2;
        safety_ok = 1'b0;
        expect_state(2'b00, 1'b0, "safety_trip_is_asynchronous");
        #2;
        safety_ok = 1'b1;
        #2;
        expect_state(2'b00, 1'b0, "safety_restore_stays_locked_out");

        rearm = 1'b1;
        wait_rise();
        expect_state(2'b00, 1'b0, "rearm_rejected_while_request_active");
        manual_request = 2'b00;
        wait_rise();
        expect_state(2'b00, 1'b1, "rearm_allowed_after_requests_clear");
        rearm = 1'b0;

        manual_request = 2'b10;
        wait_rise();
        expect_state(2'b10, 1'b1, "running_before_reset");
        #2;
        reset_n = 1'b0;
        expect_state(2'b00, 1'b0, "reset_asynchronously_trips");
        #2;
        reset_n = 1'b1;
        #2;
        expect_state(2'b00, 1'b0, "reset_restore_stays_locked_out");

        manual_request = 2'b00;
        auto_request = 2'b10;
        rearm = 1'b1;
        wait_rise();
        expect_state(2'b00, 1'b0, "unselected_request_also_blocks_rearm");
        auto_request = 2'b00;
        wait_rise();
        expect_state(2'b00, 1'b1, "rearm_for_second_fault");
        rearm = 1'b0;
        manual_request = 2'b11;
        wait_rise();
        expect_state(2'b11, 1'b1, "both_running_before_second_fault");
        #2;
        pump_fault = 2'b10;
        expect_state(2'b00, 1'b0, "second_fault_trips_both_before_clock");
        #2;
        pump_fault = 2'b00;
        wait_rise();
        expect_state(2'b00, 1'b0, "second_fault_clear_still_needs_rearm");

        $display("PASS:%0d", checks);
        $finish;
    end
endmodule
