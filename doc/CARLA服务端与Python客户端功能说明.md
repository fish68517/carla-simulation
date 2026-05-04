# CARLA 服务端与 Python 客户端功能说明

本文解释三个问题：

1. CARLA 服务端是什么，负责什么。
2. Python 代码是什么，负责什么。
3. 为什么编写 Python 代码就可以在 CARLA 仿真平台中实现直行避让，并输出加速、减速曲线。

## 1. 一句话理解

CARLA 服务端负责“仿真世界本身”，Python 客户端负责“告诉仿真世界要发生什么，并把仿真数据取回来分析”。

也就是说：

```text
CARLA 服务端 = 城市、道路、车辆、物理、碰撞、画面、传感器
Python 客户端 = 控制逻辑、实验流程、车辆控制、数据记录、曲线绘制
```

Python 代码不是替代 CARLA，也不是重新写一个仿真器。Python 代码只是通过 CARLA 提供的 Python API，连接已经启动的 CARLA 服务端，然后向服务端发送命令、读取状态、保存实验结果。

## 2. CARLA 服务端的功能

在 Windows 预编译包中，服务端就是：

```text
CarlaUE4.exe
```

启动方式例如：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
```

启动后看到的城市窗口，就是 CARLA 服务端正在运行。

服务端主要负责：

- 加载地图，例如 `Town01`、`Town03`。
- 维护仿真世界，例如道路、建筑、交通灯、天气。
- 生成和管理仿真对象，例如车辆、行人、传感器。
- 执行车辆动力学和物理仿真，例如加速、减速、刹车、碰撞。
- 渲染画面，例如 Unreal Engine 中看到的城市视角。
- 计算传感器数据，例如摄像头、雷达、碰撞传感器、障碍物传感器。
- 接收 Python 客户端命令，并在仿真世界中执行这些命令。

服务端不负责你的具体算法。例如“什么时候刹车”“怎么判断前方障碍”“如何保存曲线”，这些通常由 Python 客户端实现。

## 3. Python 客户端的功能

Python 代码通过 CARLA Python API 连接服务端：

```python
import carla

client = carla.Client("127.0.0.1", 2000)
client.set_timeout(10.0)
world = client.get_world()
```

这里的含义是：

- `127.0.0.1` 表示连接本机 CARLA 服务端。
- `2000` 是 CARLA 服务端默认 RPC 端口。
- `client` 是 Python 客户端对象。
- `world` 是当前仿真世界对象。

Python 客户端主要负责：

- 连接 CARLA 服务端。
- 选择或加载地图。
- 生成主车、障碍车、传感器。
- 读取车辆位置、速度、加速度。
- 判断前方是否有障碍物。
- 根据算法计算油门、刹车、转向。
- 把控制命令发送给 CARLA 服务端。
- 记录每一帧仿真数据。
- 用 `matplotlib` 等工具绘制速度、加速度、油门、刹车曲线。

## 4. 服务端和 Python 的关系

可以理解成下面的数据闭环：

```text
Python 读取仿真状态
        ↓
Python 判断前方是否需要避让
        ↓
Python 生成控制命令 throttle / brake / steer
        ↓
CARLA 服务端执行车辆物理仿真
        ↓
CARLA 更新车辆位置、速度、加速度
        ↓
Python 再次读取新状态
```

这个循环不断重复，就形成了自动驾驶控制实验。

更具体地说：

```text
CarlaUE4.exe 运行仿真世界
Python 通过 carla.Client 连接服务端
Python 通过 world.spawn_actor 生成车辆
Python 通过 vehicle.apply_control 控制车辆
CARLA 服务端根据控制命令更新车辆运动
Python 通过 vehicle.get_velocity / get_acceleration 读取结果
Python 保存 CSV 并画曲线
```

## 5. 为什么 Python 能控制 CARLA 仿真平台

原因是 CARLA 官方提供了 Python API。

Python API 本质上是一套远程控制接口。它把 Python 中的函数调用转换成网络命令，发送给 CARLA 服务端。

例如：

```python
vehicle.apply_control(
    carla.VehicleControl(throttle=0.3, brake=0.0, steer=0.0)
)
```

这行代码的意思不是 Python 自己在计算车辆物理，而是：

```text
Python 告诉 CARLA 服务端：
请给这辆车 0.3 的油门、0.0 的刹车、0.0 的转向。
```

CARLA 服务端收到命令后，会在 Unreal Engine 仿真环境中真正更新车辆状态。

再比如：

```python
velocity = vehicle.get_velocity()
```

这行代码表示：

```text
Python 向 CARLA 服务端询问：
当前这辆车的速度是多少？
```

服务端返回速度向量，Python 再把速度转换成 km/h 或 m/s。

因此，Python 可以控制 CARLA，不是因为 Python 自己有仿真能力，而是因为 CARLA 服务端开放了可编程接口。

## 6. 如何用 Python 实现直行避让

直行避让可以拆成四个部分：

1. 搭建场景。
2. 感知前方障碍。
3. 计算控制命令。
4. 记录并绘制曲线。

### 6.1 搭建场景

Python 先连接 CARLA 服务端，然后加载地图：

```python
client = carla.Client("127.0.0.1", 2000)
world = client.load_world("Town03")
```

然后生成两辆车：

```text
主车 ego_vehicle：需要被 Python 控制
障碍车 lead_vehicle：放在主车前方，作为避让对象
```

主车和障碍车都是真实存在于 CARLA 服务端里的 actor。Python 只是负责创建它们。

### 6.2 感知前方障碍

最简单的做法不需要先上摄像头或雷达，而是直接读取仿真世界中车辆的位置：

```python
ego_location = ego_vehicle.get_location()
lead_location = lead_vehicle.get_location()
```

然后计算：

- 障碍车是否在主车前方。
- 障碍车是否和主车在同一条车道附近。
- 主车与障碍车之间的前向距离 `front_gap`。

如果 `front_gap` 较大，主车继续加速或巡航。

如果 `front_gap` 变小，主车开始减速。

如果 `front_gap` 小于安全距离，主车刹车。

### 6.3 计算油门和刹车

直行避让的核心不是横向转弯，而是纵向速度控制。

可以先设定巡航速度：

```text
target_speed = 40 km/h
```

再根据前方距离调整目标速度：

```text
前方无障碍：目标速度 = 40 km/h
前方距离接近：目标速度降低
前方距离很近：目标速度 = 0 km/h
```

然后用控制器把目标速度变成油门和刹车：

```text
当前速度 < 目标速度：给油门 throttle
当前速度 > 目标速度：给刹车 brake
```

最后发送给 CARLA 服务端：

```python
vehicle.apply_control(
    carla.VehicleControl(
        throttle=throttle,
        brake=brake,
        steer=0.0
    )
)
```

服务端会根据这个命令执行真实的车辆运动仿真。

## 7. 为什么能画出加速、减速曲线

因为每一帧 Python 都可以从 CARLA 服务端读取车辆运动状态。

常用数据包括：

```python
velocity = vehicle.get_velocity()
acceleration = vehicle.get_acceleration()
control = vehicle.get_control()
```

速度向量可以转换为车速：

```python
speed_mps = sqrt(vx * vx + vy * vy + vz * vz)
speed_kmh = speed_mps * 3.6
```

加速度可以直接读取，也可以由速度变化计算：

```text
acceleration = (当前速度 - 上一帧速度) / 时间间隔
```

如果每一帧都记录：

```text
时间 time
速度 speed
加速度 acceleration
油门 throttle
刹车 brake
前车距离 front_gap
```

就可以保存为 CSV：

```text
straight_avoidance_log.csv
```

再用 Python 画图：

```text
速度-时间曲线
加速度-时间曲线
油门/刹车-时间曲线
前车距离-时间曲线
```

这就是“把加速减速曲线表示出来”的原因。

## 8. 实验闭环对应关系

直行避让实验中，各部分职责如下：

| 功能 | 由谁完成 | 说明 |
|---|---|---|
| 加载城市地图 | CARLA 服务端执行，Python 发起命令 | Python 调用 `client.load_world()` |
| 生成主车 | CARLA 服务端执行，Python 发起命令 | Python 调用 `world.spawn_actor()` |
| 生成障碍车 | CARLA 服务端执行，Python 发起命令 | 障碍车也是 actor |
| 车辆动力学 | CARLA 服务端 | 根据油门、刹车、转向计算运动 |
| 前车距离判断 | Python | 读取车辆位置后计算 |
| 避让策略 | Python | 根据距离和速度决定目标速度 |
| 油门刹车控制 | Python 计算，CARLA 执行 | Python 发送 `VehicleControl` |
| 速度和加速度数据 | CARLA 提供，Python 记录 | `get_velocity()`、`get_acceleration()` |
| 曲线图 | Python | 使用 `matplotlib` 画图 |

## 9. 为什么建议使用同步模式

为了让曲线稳定、实验可复现，建议 Python 控制实验时使用同步模式：

```python
settings = world.get_settings()
settings.synchronous_mode = True
settings.fixed_delta_seconds = 0.05
world.apply_settings(settings)
```

含义：

- `synchronous_mode=True`：CARLA 服务端等待 Python 发出下一帧指令。
- `fixed_delta_seconds=0.05`：每一帧仿真时间固定推进 0.05 秒。

这样记录出来的曲线时间轴更稳定：

```text
第 1 帧：0.05 s
第 2 帧：0.10 s
第 3 帧：0.15 s
...
```

如果不用同步模式，服务端会尽可能快地运行，Python 读取数据的时间间隔可能不稳定，曲线分析会更麻烦。

## 10. 和本项目现有脚本的关系

本项目已有示例脚本：

```text
E:\项目\仿真项目\doc\carla_straight_avoidance_demo.py
```

它做的事情就是本文描述的闭环：

```text
连接 CARLA 服务端
加载 Town03
生成主车和前方障碍车
主车直行
检测前方距离
距离接近时减速
距离过近时刹车
记录速度、加速度、油门、刹车、前车距离
输出 CSV 和 PNG 曲线图
```

运行顺序仍然是：

```powershell
# 终端 1：启动服务端
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
```

```powershell
# 终端 2：运行 Python 客户端
cd E:\项目\仿真项目
python .\doc\carla_straight_avoidance_demo.py --carla-root "D:\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```

输出结果：

```text
E:\项目\仿真项目\doc\output\straight_avoidance_log.csv
E:\项目\仿真项目\doc\output\straight_avoidance_curve.png
```

## 11. 最重要的结论

CARLA 服务端提供真实的仿真环境和车辆物理。Python 客户端提供实验逻辑和控制算法。

直行避让实验能够通过 Python 实现，是因为 Python 可以：

- 在 CARLA 中生成车辆和障碍物。
- 读取主车和障碍物的距离、速度、加速度。
- 根据安全距离规则计算油门和刹车。
- 把控制命令发送给 CARLA 服务端执行。
- 把每一帧的数据保存下来并绘制曲线。

因此，你后续真正要编写和调试的重点不是 CARLA 服务端本身，而是 Python 客户端中的“感知、决策、控制、记录”这四部分逻辑。
