# Sampled motor response to command delay and actuator failure

The component uses an exactly discretized first-order approximation of motor speed with a proportional controller and zero-order hold. It supports command delays of an integer number of samples and a stuck-zero actuator fault starting at a specified sample. Each step reports speed, the controller command, the command actually applied and tracking error. `component.json` contains three independent sample-by-sample reference trajectories covering no delay, a one-step delay and an actuator forced to zero from step 3 onward.

The discrete model is `y[k+1]=exp(-Ts/τ)y[k]+K(1-exp(-Ts/τ))u[k]`. The fault forces the actuator voltage to zero beginning at the specified step. The model supports replay of control timing and fault injection. It cannot certify the fail-safe behavior of physical motor hardware. The component uses Python 3.12.3 with no third-party dependencies.
