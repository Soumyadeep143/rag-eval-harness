# Calibration

## When to calibrate
Calibrate the arm after any collision that triggers error E-107.
Calibrate after replacing a joint motor, a gearbox, or the tool flange.
Routine calibration is required every 6 months of continuous operation.
Positional drift beyond 0.5 mm at the tool center point is the standard trigger for an out-of-cycle calibration.

## Zeroing the joints
Zeroing aligns each joint encoder to its mechanical reference mark.
The procedure takes about 25 minutes and needs the arm in the folded park position.
Each joint must be moved within 5 degrees of its reference mark before zeroing starts.
Zeroing a joint with a payload attached invalidates the result, so remove the tool first.

## Tool center point
Tool center point calibration uses a four-point touch routine against a fixed reference sphere.
The routine reports a residual error and accepts the result only when the residual is below 0.8 mm.
A residual between 0.8 mm and 2 mm is shown as a warning and the operator may accept it with a comment.
Repeatability after a successful four-point calibration is typically 0.1 mm.

## Payload calibration
Payload calibration identifies the mass and center of gravity of the mounted tool.
The controller needs the payload mass to within 0.5 kg and the center of gravity to within 10 mm.
An incorrect payload entry causes oscillation at high speed and can trigger error E-112.
Run payload calibration whenever the tool mass changes by more than 1 kg.

## Verification
Verify calibration with the repeatability test, which moves to five taught points ten times each.
The test passes when the maximum deviation at any point is below 0.2 mm.
Record the deviation values in the maintenance log, because values trending upward predict a failing gearbox.
