# Vision System

## Camera specification
The optional vision module uses a 5 megapixel colour sensor with a global shutter.
The field of view at 600 mm working distance is 320 mm by 240 mm.
The camera connects over GigE and needs a dedicated network segment.
Maximum frame rate at full resolution is 24 frames per second.

## Lighting
Use diffuse ring lighting for reflective metal parts.
Strobe timing must be synchronised to the conveyor encoder, otherwise parts appear blurred.
Lamp intensity above 80 percent shortens the lamp life to about 8,000 hours.

## Calibration
Vision calibration uses a 200 mm chessboard target and takes about 10 minutes.
The calibration residual must be below 0.3 pixels for a pick and place task.
Recalibrate after any camera mount adjustment or lens change.
A calibration older than 90 days is flagged as stale in the pendant.

## Recognition
The part library holds up to 500 models.
A recognition confidence below 0.85 is rejected and the part is routed to the reject bin.
Adding a new model requires 12 images from at least three orientations.

## Integration
Vision results are published to the controller over TCP port 9100.
The vision module does not participate in the safety chain.
