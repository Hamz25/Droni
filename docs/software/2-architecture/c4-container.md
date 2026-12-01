# Deployment containers

Training process: TensorFlow + PyBullet + generation store on the Ubuntu server. Exported inference process: NumPy or ONNX Runtime on the Raspberry Pi 5 companion. Flight-controller firmware: separate purchased board. Operator RC: independent connection to that board. Filesystem artifacts cross the server/companion boundary; optimizer state is not needed onboard. Only offline inference is implemented today.
