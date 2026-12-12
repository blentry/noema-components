# CTMS 直流电机速度 PID 闭环

## 运行

在包含 NumPy 2.5.5 和 SciPy 1.18.1 的 Python 3.12.3 环境中，从本目录导入 run.py。调用 run({"request": request}, parameters)，并从返回对象读取 result。独立复算入口是 check(outputs, parameters)。案例外部参考入口是 oracle.check(outputs, parameters)。

请求可设置 plant 的 J、b、K、R、L，pid 的 Kp、Ki、Kd，setpoint_rad_s、stop_time_s 和 report_step_s。缺省值对应 CTMS Motor Speed 示例。速度单位为 rad/s，时间为 s，电压是无饱和理想控制量。

## 参考和许可

电机参数与速度环结构依据 University of Michigan Control Tutorials for MATLAB and Simulink 的 Motor Speed System Modeling 和 Control PID 页面。cases.json 中的参考量由独立闭环传递函数阶跃响应数值计算得到。

组件没有捆绑外部二进制或数据资产。实现依赖 NumPy 和 SciPy，均采用 BSD 3-Clause 许可。测试环境为 CPython 3.12.3、NumPy 2.5.5、SciPy 1.18.1。

该模型没有电压饱和、电流限幅、摩擦非线性或传感器动态。输出只覆盖请求的仿真时间。
