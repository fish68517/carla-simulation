# Python 直行避让代码运行说明

本文说明根目录 `python` 文件夹中的代码如何运行，以及如何连接已经启动的 CARLA 服务端，完成“主车直行、前方障碍避让、输出加速减速曲线”的功能。

## 1. 当前代码文件

代码已经放在项目根目录的 `python` 文件夹中：

```text
E:\项目\仿真项目\python
```

文件说明：

```text
python\run_straight_avoidance.py   主程序：连接 CARLA，生成车辆，执行直行避让，记录数据并画图
python\plot_results.py             单独绘图脚本：根据 CSV 重新生成曲线图
python\requirements.txt            Python 依赖：numpy、matplotlib
```

主程序输出目录：

```text
E:\项目\仿真项目\python\output
```

运行完成后会生成：

```text
straight_avoidance_log.csv          每一帧的速度、加速度、油门、刹车、前车距离
straight_avoidance_curve.png        加速减速曲线图
straight_avoidance_summary.json     实验摘要，例如最大速度、最小前车距离、碰撞次数
```

## 2. 已识别到你的 CARLA 服务端路径

当前机器上正在运行的 CARLA 服务端进程是：

```text
D:\Software\CARLA_0.9.13\WindowsNoEditor\CarlaUE4.exe
```

因此本文默认使用：

```text
D:\Software\CARLA_0.9.13\WindowsNoEditor
```

作为 `--carla-root`。

如果你的 CARLA 后续移动了目录，只需要把运行命令里的 `--carla-root` 改成新的 `CarlaUE4.exe` 所在目录。

## 3. 重要：必须使用 Python 3.7

当前默认 Python 是：

```text
Python 3.10.6
D:\soft\python\python.exe
```

但是 CARLA 0.9.13 自带的客户端库是：

```text
D:\Software\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.13-cp37-cp37m-win_amd64.whl
D:\Software\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.13-py3.7-win-amd64.egg
```

这表示它匹配的是 Python 3.7。直接用 Python 3.10 运行会失败，错误类似：

```text
Cannot import the CARLA Python API.
found carla-0.9.13-py3.7-win-amd64.egg, but no egg for Python 3.10
```

所以建议安装 Python 3.7 64 位，然后用 Python 3.7 运行本项目代码。

## 4. 创建 Python 3.7 虚拟环境

假设 Python 3.7 安装在：

```text
C:\Python37\python.exe
```

在 PowerShell 中运行：

```powershell
cd E:\项目\仿真项目
C:\Python37\python.exe -m venv .venv-carla-0913
.\.venv-carla-0913\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r .\python\requirements.txt
```

如果你的 Python 3.7 安装路径不同，把 `C:\Python37\python.exe` 换成你的实际路径。

如果你不确定 Python 3.7 在哪里，可以用：

```powershell
where.exe python
where.exe python3.7
```

## 5. CARLA Python API 的两种使用方式

方式一：不安装 CARLA wheel，运行时通过 `--carla-root` 自动加载 `.egg`。

这是本文推荐方式：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor"
```

方式二：把 CARLA wheel 安装到 Python 3.7 虚拟环境。

```powershell
python -m pip install "D:\Software\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.13-cp37-cp37m-win_amd64.whl"
```

安装后也可以运行主程序。为了避免路径问题，仍建议保留 `--carla-root` 参数。

## 6. 运行完整实验

前提：CARLA 服务端已经启动，并且端口是 `2000`。

终端 1：保持 CARLA 服务端运行。

```powershell
cd D:\Software\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
```

终端 2：运行 Python 客户端。

```powershell
cd E:\项目\仿真项目
.\.venv-carla-0913\Scripts\activate
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```

程序会做这些事情：

```text
连接 127.0.0.1:2000 的 CARLA 服务端
加载 Town03 地图
开启同步模式和固定步长
生成主车 ego_vehicle
在主车前方约 35 m 生成静止障碍车 lead_vehicle
主车沿车道直行
检测前方同车道车辆距离
距离足够时加速到 40 km/h
距离变小时降低目标速度
距离过近时刹车
记录每一帧数据
输出 CSV、PNG、JSON
```

## 7. 常用运行参数

使用 `Town01`：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --map Town01
```

不重新加载地图，直接使用服务端当前地图：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --no-load-map
```

修改巡航速度为 50 km/h：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --target-speed-kmh 50
```

修改障碍车初始距离为 45 m：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --lead-distance 45
```

缩短仿真时长为 15 秒：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --duration 15
```

只输出 CSV，不画图：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --no-plot
```

## 8. 输出结果说明

CSV 文件路径：

```text
E:\项目\仿真项目\python\output\straight_avoidance_log.csv
```

主要字段：

```text
time_s                  仿真时间，单位秒
speed_kmh               主车实际速度，单位 km/h
target_speed_kmh        控制算法给出的目标速度，单位 km/h
signed_accel_mps2       沿车辆前进方向的加速度，单位 m/s^2
throttle                油门，范围 0 到 1
brake                   刹车，范围 0 到 1
steer                   转向，直行时应接近 0
front_gap_m             主车到前车的前向距离，单位 m
desired_gap_m           当前速度下的期望安全距离，单位 m
ttc_s                   预计碰撞时间，单位秒
collision_count         碰撞次数
```

曲线图路径：

```text
E:\项目\仿真项目\python\output\straight_avoidance_curve.png
```

曲线图包含：

```text
主车速度和目标速度曲线
主车纵向加速度曲线
油门和刹车曲线
前车距离曲线
```

## 9. 重新根据 CSV 画图

如果第一次运行时没有安装 `matplotlib`，可以先安装：

```powershell
python -m pip install matplotlib
```

然后根据 CSV 重新生成曲线：

```powershell
python .\python\plot_results.py --csv .\python\output\straight_avoidance_log.csv --plot .\python\output\straight_avoidance_curve.png
```

## 10. 代码实现逻辑

主程序的核心闭环是：

```text
读取主车速度和位置
读取场景中所有车辆
判断同车道前方最近车辆
计算 front_gap 和 TTC
根据安全距离规则计算 target_speed
用 PID 控制器把 target_speed 转成 throttle 和 brake
发送 VehicleControl 给 CARLA 服务端
CARLA 服务端推进一帧仿真
记录速度、加速度、油门、刹车、前车距离
```

安全距离规则：

```text
desired_gap = min_gap + time_gap * ego_speed
```

默认参数：

```text
min_gap = 8 m
time_gap = 1.4 s
target_speed = 40 km/h
lead_distance = 35 m
fixed_delta = 0.05 s
```

## 11. 常见问题

### 11.1 Python 3.10 无法运行

这是预期问题。CARLA 0.9.13 的 Windows Python API 是 Python 3.7 版本。请用 Python 3.7 虚拟环境运行。

### 11.2 连接超时

确认 CARLA 服务端窗口仍在运行，并且端口一致：

```powershell
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
python .\python\run_straight_avoidance.py --port 2000
```

### 11.3 找不到可用直线路段

换地图：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --map Town01
```

或者调短障碍车距离：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --lead-distance 25
```

### 11.4 没有生成 PNG 曲线

安装绘图库：

```powershell
python -m pip install matplotlib
```

然后运行：

```powershell
python .\python\plot_results.py
```

### 11.5 不想改变当前 CARLA 地图

使用：

```powershell
--no-load-map
```

完整命令：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --no-load-map
```

## 12. 最小运行命令

如果你已经完成 Python 3.7 虚拟环境配置，并且 CARLA 服务端正在运行，直接执行：

```powershell
cd E:\项目\仿真项目
.\.venv-carla-0913\Scripts\activate
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```
