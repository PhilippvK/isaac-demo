open_hw_manager
connect_hw_server
set targets [get_hw_targets *210319C08AE1*]
if {[llength $targets] != 1} { error "Expected one matching Arty target" }
current_hw_target [lindex $targets 0]
open_hw_target
set device [lindex [get_hw_devices xc7a100t*] 0]
if {$device eq ""} { error "Expected an XC7A100T device" }
current_hw_device $device
refresh_hw_device -update_hw_probes false $device
set_property PROGRAM.FILE [lindex $argv 0] $device
set marker [open [lindex $argv 1] w]
puts $marker "ready to program"
close $marker
set attempts 0
while {![file exists [lindex $argv 2]] && $attempts < 500} {
    after 10
    incr attempts
}
if {![file exists [lindex $argv 2]]} { error "UART capture did not acknowledge programming boundary" }
program_hw_devices $device
close_hw_target
disconnect_hw_server
close_hw_manager
