# Safety Certification and Standards

## Applied standards
The AR-3 is certified to ISO 10218-1 for the robot and ISO 10218-2 for the cell.
The safety functions are rated PL d, category 3 under ISO 13849-1.
The controller meets IEC 61508 SIL 2 for the safety stop function.
The declaration of conformity ships in the document folder.

## Validation
A cell validation requires a risk assessment, a functional safety test and a signed acceptance record.
Functional safety testing must cover the emergency stop, the safety stop zone and the enable switch.
The retest interval is 12 months.
Validation records must be kept for the life of the cell.

## Modifications
Any change to the protective zone geometry requires a new risk assessment.
Changing the end effector mass by more than 1 kg requires a payload validation and a risk review.
Adding a conveyor or a vision module is a cell modification and needs a new validation.

## Documentation
The safety configuration export is the authoritative record of the safety setup.
Keep a copy off the controller, because a firmware rollback can revert the configuration.
