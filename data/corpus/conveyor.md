# Conveyor Integration

## Encoder tracking
The conveyor encoder must deliver 1,024 pulses per revolution.
A tracking error above 2 mm at the pick point causes a missed pick.
The controller tracks up to four conveyors at once.
Encoder wiring must be shielded and grounded at the controller end only.

## Speed limits
Maximum tracked conveyor speed is 1.2 m/s.
Above 0.8 m/s the controller reduces the look-ahead window to 300 mm.
Reversing the conveyor while tracking is active stops tracking and requires a restart.

## Handshake signals
The conveyor handshake uses two digital signals: part present and pick complete.
The pick complete signal must be held for at least 50 ms.
A missing pick complete signal after 2 seconds raises error E-140.

## Safety
The conveyor must stop within 400 ms when the cell safety stop zone is entered.
Conveyor guarding is outside the AR-3 scope and is the integrator responsibility.
