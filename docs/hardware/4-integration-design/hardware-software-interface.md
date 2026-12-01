# Hardware/software interface — proposed, not wired

Training server: Ubuntu, Ryzen 5 3500X, GTX 1660 Super, 10GB RAM. Onboard companion: Raspberry Pi 5, 4GB. Flight controller, range/localization sensors and communications hardware are undecided.

Required software data: calibrated world position/velocity/attitude/angular velocity, eight horizontal ranges with validity, sensor timestamps, estimator status, manual override and battery fraction. Required outgoing interface: bounded velocity setpoints in the flight stack's documented frame, with independent supervisor/watchdog and pilot override. No direct motor/RPM output from the learned model.

See [observation contract](../../guide/OBSERVATION_CONTRACT.md) and [deployment ladder](../../guide/REAL_DRONE_DEPLOYMENT.md). Board-specific pins, voltage levels, baud rate, device IDs and power budget must be recorded here after hardware selection and checked against manufacturer documentation. Do not invent wiring from a generic Pixhawk/Raspberry Pi diagram.
