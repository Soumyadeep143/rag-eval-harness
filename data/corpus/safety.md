# Safety and Interlocks

## Emergency stop
The AR-3 has two emergency stop buttons: one on the controller front panel and one on the teach pendant.
Pressing either button removes drive power from all six joints within 200 ms.
The controller latches the stop until the button is released and the reset sequence is completed from the pendant.
Reset requires the operator to hold the pendant enable switch and press Reset within 5 seconds of releasing the button.
An emergency stop does not clear the program counter, so the interrupted motion resumes from the last completed waypoint.

## Protective zones
The AR-3 ships with two configurable protective zones: a reduced-speed zone and a safety stop zone.
Entering the reduced-speed zone caps joint velocity at 250 mm/s at the tool center point.
Entering the safety stop zone triggers a category 1 stop and requires a manual restart.
Zone geometry is stored in the controller as a set of convex polyhedra and is limited to 16 zones per installation.
Changes to zone geometry take effect only after a controller restart.

## Pinch points and protective equipment
The wrist and the tool flange are the primary pinch points during manual guidance.
Operators must wear close-fitting gloves and remove loose sleeves before entering the cell.
Safety glasses are required whenever the end effector is energised.
Hearing protection is required when the cell runs above 78 dB(A) for more than two hours.

## Lockout and tagout
Isolate the controller at the wall breaker before removing any cover panel.
The DC bus holds charge for up to 90 seconds after isolation, so wait 90 seconds before touching bus bars.
Verify absence of voltage at the test points on the power module before proceeding.
Tag the breaker with the technician name and the date, and remove the tag only when the panel is closed.

## Manual guidance
Manual guidance is enabled by holding the enable switch on the pendant in the middle position.
Releasing the switch or pressing it fully stops motion immediately.
Manual guidance is limited to 250 mm/s and is disabled whenever the payload exceeds 12 kg.
