# CARLA 0.9.13 仿真入门与直行避让方案

本文面向已经下载 `CARLA_0.9.13` Windows 安装包、但还没有跑通平台的新手。目标是先把 CARLA 服务端启动起来，再用 Python 客户端连接仿真平台，最后实现一个最小可验证实验：主车沿当前车道直行，检测前方同车道障碍车，自动加速、减速、刹停避让，并输出速度/加速度曲线。

## 1. 版本和资料结论

你给出的发布页是 CARLA 官方 GitHub Releases：

- 官方 Releases 页面：<https://github.com/carla-simulator/carla/releases>
- CARLA 0.9.13 发布项：`CARLA_0.9.13.zip`、`AdditionalMaps_0.9.13.zip`
- CARLA 0.9.13 官方文档：<https://carla.readthedocs.io/en/0.9.13/>

关键判断：

- 你已下载 `CARLA_0.9.13` 是可以直接运行的预编译包，不需要自己编译 Unreal Engine。
- Python 代码不是直接运行在 Unreal/CARLA 窗口里，而是作为“客户端”通过 `localhost:2000` 连接 CARLA 服务端。
- CARLA 0.9.13 的 Python 客户端库要和服务端版本一致。官方 0.9.13 文档说明 PyPI 包主要兼容 Python 2.7、3.6、3.7、3.8；Windows 建议使用 Python 3.7 或 3.8。你当前本机如果只有 Python 3.10，后续很可能无法导入 `carla` 模块，需要单独安装 Python 3.7/3.8 环境。
- 推荐先使用 `Town03` 或 `Town01` 跑通基础实验；`Town06/Town07/Town10` 在额外地图包 `AdditionalMaps_0.9.13.zip` 中。

## 2. CARLA 平台如何使用

### 2.1 解压目录

假设你把 CARLA 解压到了：

```powershell
D:\CARLA_0.9.13\WindowsNoEditor
```

后续把这个目录称为 `CARLA_ROOT`。它应该包含：

```text
CarlaUE4.exe
PythonAPI\
Engine\
CarlaUE4\
```

如果你的目录结构是 `D:\CARLA_0.9.13\CarlaUE4.exe`，那 `CARLA_ROOT` 就是 `D:\CARLA_0.9.13`。判断标准很简单：`CARLA_ROOT` 是 `CarlaUE4.exe` 所在目录。

### 2.2 安装 Python 依赖

建议新建 Python 3.7 或 3.8 虚拟环境。下面以 Python 3.8 为例：

```powershell
py -3.8 -m venv .venv-carla-0913
.\.venv-carla-0913\Scripts\activate
python -m pip install --upgrade pip
python -m pip install pygame numpy matplotlib
```

安装 CARLA Python API 有三种方式，推荐按顺序选择：

1. 直接使用 CARLA 包内置的 `.egg`：脚本会通过 `--carla-root` 自动把 `PythonAPI\carla\dist\carla-*.egg` 加入 `sys.path`。
2. 安装 CARLA 包内置 `.whl`：进入 `PythonAPI\carla\dist`，选择与你 Python 版本匹配的 wheel。
3. 使用 PyPI：`python -m pip install carla==0.9.13`。这只安装客户端库，不包含仿真服务端。

不要混用多个版本的 `carla` Python 包。服务端是 0.9.13，客户端也必须是 0.9.13。

### 2.3 启动 CARLA 服务端

打开一个 PowerShell 窗口：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
```

启动后会出现一个城市视角窗口。这个窗口就是服务端，它会等待 Python 客户端连接。

常用启动参数：

```powershell
.\CarlaUE4.exe -quality-level=Low
.\CarlaUE4.exe -quality-level=Epic
.\CarlaUE4.exe -carla-rpc-port=3000
```

默认端口是 `2000`，传感器流端口默认是 `2001`。如果端口被占用，要换端口，并在 Python 脚本里同步修改 `--port`。

### 2.4 先跑官方示例

另开一个 PowerShell 窗口：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor\PythonAPI\examples
python generate_traffic.py
```

再开第三个窗口：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor\PythonAPI\examples
python manual_control.py
```

如果能看到交通流和手动驾驶界面，说明服务端、Python API、依赖都已跑通。

## 3. Python 代码如何连接 CARLA

最小连接方式如下：

```python
import carla

client = carla.Client("127.0.0.1", 2000)
client.set_timeout(10.0)
world = client.get_world()
print(client.get_client_version(), client.get_server_version())
```

核心对象关系：

- `client`：Python 客户端，负责连接服务端、加载地图、批量发送命令。
- `world`：当前仿真世界，负责生成车辆、传感器、读取地图、设置天气和同步模式。
- `map`：道路拓扑和 waypoint，负责找车道、生成路径、拿推荐出生点。
- `actor`：仿真里的对象，包括车辆、行人、传感器、交通灯。
- `blueprint`：生成 actor 的模板，比如 `vehicle.tesla.model3`、`sensor.camera.rgb`。
- `VehicleControl`：车辆控制命令，包含 `throttle`、`brake`、`steer`。

为了让速度、加速度曲线可复现，建议实验脚本使用同步模式和固定步长：

```python
settings = world.get_settings()
settings.synchronous_mode = True
settings.fixed_delta_seconds = 0.05
world.apply_settings(settings)

while True:
    world.tick()
```

`fixed_delta_seconds=0.05` 表示仿真时间每帧推进 0.05 秒，即 20 FPS。

## 4. 直行避让实验方案

### 4.1 场景定义

本方案先做最小闭环，不做复杂自动驾驶：

- 地图：`Town03`，也可以换成 `Town01`。
- 主车：生成在一段较直车道上。
- 障碍车：生成在主车前方约 35 米处，同车道静止。
- 主车行为：沿车道中心直行，不变道。
- 避让方式：纵向避让，也就是发现前方障碍后减速/刹停，避免追尾。
- 输出结果：`time, speed, target_speed, signed_acceleration, throttle, brake, front_gap`，并生成曲线图。

这里的“避让”不是横向绕行，而是最基础、最容易验证的纵向避让。如果后续要做变道绕行，需要增加左右车道检测、换道可行性判断和轨迹规划。

### 4.2 控制逻辑

每一帧执行：

1. 读取主车速度、位置、朝向。
2. 遍历场景车辆，找到同车道前方最近车辆。
3. 计算前向距离 `gap`、相对速度 `closing_speed`、碰撞时间 `TTC`。
4. 如果没有前车：目标速度等于巡航速度，例如 40 km/h。
5. 如果前方距离不足或 TTC 过小：降低目标速度，必要时目标速度设为 0。
6. 用简单 PID 把目标速度转换成 `throttle` 和 `brake`。
7. 用 waypoint 做很弱的车道保持，保证车辆沿车道方向走。
8. 记录速度、加速度、油门、刹车、前车距离。
9. 仿真结束后输出 CSV 和 PNG 曲线。

推荐的安全距离模型：

```text
desired_gap = min_gap + time_gap * ego_speed
```

例如：

- `min_gap = 8 m`
- `time_gap = 1.4 s`
- 主车速度 `ego_speed = 10 m/s`
- 期望安全距离 `desired_gap = 8 + 1.4 * 10 = 22 m`

## 5. 示例脚本

我已在同目录保存示例脚本：

```text
doc/carla_straight_avoidance_demo.py
```

运行前先启动 CARLA 服务端：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
```

然后在本项目目录运行：

```powershell
cd E:\项目\仿真项目
.\.venv-carla-0913\Scripts\activate
python .\doc\carla_straight_avoidance_demo.py --carla-root "D:\CARLA_0.9.13\WindowsNoEditor" --map Town03 --target-speed-kmh 40
```

脚本默认输出：

```text
doc/output/straight_avoidance_log.csv
doc/output/straight_avoidance_curve.png
```

如果你使用的 CARLA 端口不是 2000：

```powershell
python .\doc\carla_straight_avoidance_demo.py --carla-root "D:\CARLA_0.9.13\WindowsNoEditor" --port 3000
```

如果 `Town03` 加载失败，可以改：

```powershell
python .\doc\carla_straight_avoidance_demo.py --carla-root "D:\CARLA_0.9.13\WindowsNoEditor" --map Town01
```

## 6. 后续扩展路线

第一阶段先完成本文脚本：

- 跑通 CARLA 服务端。
- 跑通 Python API 导入和连接。
- 生成主车、障碍车。
- 主车能加速后减速刹停。
- 输出速度/加速度曲线。

第二阶段再增强控制：

- 使用 `sensor.other.obstacle` 或雷达传感器替换几何检测。
- 加入动态前车，而不是静止障碍车。
- 使用更稳定的 PID 参数或 MPC 控制。
- 增加碰撞传感器，自动判断实验是否失败。
- 记录每次实验的初始条件和随机种子。

第三阶段才考虑复杂避让：

- 判断左右相邻车道是否存在。
- 判断车道线是否允许变道。
- 检测目标车道后方来车和前方障碍。
- 生成变道轨迹。
- 在 CARLA 中评估最小间距、TTC、最大减速度、舒适性指标。

## 7. 常见问题

### 7.1 `ModuleNotFoundError: No module named 'carla'`

原因通常是 Python 版本或 CARLA API 路径不对。检查：

```powershell
python --version
dir D:\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist
```

如果你是 Python 3.10，建议改用 Python 3.7 或 3.8。

### 7.2 连接超时

确认 CARLA 服务端窗口已经启动，并且端口一致：

```powershell
.\CarlaUE4.exe -carla-rpc-port=2000
python .\doc\carla_straight_avoidance_demo.py --port 2000
```

### 7.3 画不出曲线

安装 matplotlib：

```powershell
python -m pip install matplotlib
```

即使没有 matplotlib，脚本仍会输出 CSV，可以用 Excel、MATLAB 或 Python 后处理。

### 7.4 仿真很卡

优先用低画质：

```powershell
.\CarlaUE4.exe -quality-level=Low
```

只做控制算法验证时，也可以关闭渲染，但新手阶段建议先保留窗口，便于观察车辆行为。

## 8. 官方参考

- CARLA Releases：<https://github.com/carla-simulator/carla/releases>
- CARLA 0.9.13 文档首页：<https://carla.readthedocs.io/en/0.9.13/>
- 快速安装和启动：<https://carla.readthedocs.io/en/0.9.13/start_quickstart/>
- Core concepts：<https://carla.readthedocs.io/en/0.9.13/core_concepts/>
- World and client：<https://carla.readthedocs.io/en/0.9.13/core_world/>
- Actors and blueprints：<https://carla.readthedocs.io/en/0.9.13/core_actors/>
- Maps and navigation：<https://carla.readthedocs.io/en/0.9.13/core_map/>
- Synchrony and time-step：<https://carla.readthedocs.io/en/0.9.13/adv_synchrony_timestep/>
- Python API reference：<https://carla.readthedocs.io/en/0.9.13/python_api/>
