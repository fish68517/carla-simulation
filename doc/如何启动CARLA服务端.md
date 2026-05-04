# 如何启动 CARLA 服务端

本文针对 `CARLA_0.9.13` Windows 预编译包，说明如何启动 CARLA 服务端，以及如何确认 Python 客户端能连接到它。

## 1. 先理解 CARLA 服务端是什么

CARLA 采用客户端/服务端结构：

- `CarlaUE4.exe` 是服务端，也就是仿真世界本体。
- Python 脚本是客户端，通过 TCP 端口连接服务端。
- 默认连接地址是 `127.0.0.1:2000`。
- 服务端启动后，Python 才能执行生成车辆、控制车辆、读取传感器、切换地图等操作。

因此正确流程是：

```text
先启动 CarlaUE4.exe
再运行 Python 脚本连接 127.0.0.1:2000
```

## 2. 找到 CARLA 根目录

假设你下载并解压的是 Windows 包：

```text
CARLA_0.9.13.zip
```

解压后通常会得到类似目录：

```text
D:\CARLA_0.9.13\WindowsNoEditor
```

请进入这个目录，确认里面有：

```text
CarlaUE4.exe
PythonAPI\
Engine\
CarlaUE4\
```

判断标准：`CarlaUE4.exe` 所在的目录就是本文里的 `CARLA_ROOT`。

## 3. 最简单启动方式

打开 PowerShell，执行：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe
```

如果路径不同，请替换成你的实际路径。例如：

```powershell
cd E:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe
```

启动成功后会出现一个 Unreal/CARLA 城市窗口。这个窗口就是 CARLA 服务端。

窗口打开后不要关闭。Python 脚本运行期间，服务端必须一直保持运行。

## 4. 推荐的新手启动命令

如果电脑显卡性能一般，建议用低画质启动：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
```

参数含义：

- `-quality-level=Low`：低画质，降低显卡压力。
- `-carla-rpc-port=2000`：Python 客户端连接端口。
- 默认情况下，CARLA 还会使用 `2001` 作为传感器流端口。

如果你的电脑性能较好，可以使用高画质：

```powershell
.\CarlaUE4.exe -quality-level=Epic -carla-rpc-port=2000
```

## 5. 使用其他端口启动

如果 `2000` 端口被占用，可以换成 `3000`：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=3000
```

此时 Python 代码也必须使用相同端口：

```python
client = carla.Client("127.0.0.1", 3000)
client.set_timeout(10.0)
world = client.get_world()
```

如果使用本文目录下的示例脚本，则运行：

```powershell
python .\doc\carla_straight_avoidance_demo.py --carla-root "D:\CARLA_0.9.13\WindowsNoEditor" --port 3000
```

## 6. 启动后如何验证服务端可连接

服务端窗口启动后，另开一个 PowerShell 窗口，进入本项目目录：

```powershell
cd E:\项目\仿真项目
```

运行直行避让示例：

```powershell
python .\doc\carla_straight_avoidance_demo.py --carla-root "D:\CARLA_0.9.13\WindowsNoEditor" --map Town03 --target-speed-kmh 40
```

如果连接成功，终端会看到类似输出：

```text
Connected to CARLA server at 127.0.0.1:2000.
Loading map Town03 ...
Running simulation for 30.0s ...
CSV saved to: ...
Plot saved to: ...
```

如果连接失败，通常会出现 timeout 或 cannot connect 相关错误。

## 7. 推荐先运行官方示例

CARLA 服务端启动后，另开一个 PowerShell：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor\PythonAPI\examples
python generate_traffic.py
```

如果能看到仿真窗口里出现车辆，说明服务端和 Python API 基本正常。

再打开一个 PowerShell：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor\PythonAPI\examples
python manual_control.py
```

这个示例可以手动驾驶车辆，用来确认键盘控制、画面和 Python 依赖是否正常。

## 8. 常见启动失败问题

### 8.1 双击没反应或窗口闪退

优先用 PowerShell 启动，不要双击：

```powershell
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low
```

这样可以看到报错信息。

常见原因：

- 显卡驱动太旧。
- 缺少运行库。
- 解压路径过深或包含异常字符。
- 机器显存不足。

建议先把 CARLA 解压到简单路径，例如：

```text
D:\CARLA_0.9.13\WindowsNoEditor
```

### 8.2 Python 连接超时

检查三点：

1. `CarlaUE4.exe` 窗口是否仍在运行。
2. Python 脚本端口是否和服务端一致。
3. 防火墙是否拦截 `CarlaUE4.exe`。

服务端端口是 2000 时，Python 必须也是 2000：

```python
client = carla.Client("127.0.0.1", 2000)
```

### 8.3 端口被占用

检查端口：

```powershell
netstat -ano | findstr :2000
```

如果被占用，可以换端口启动：

```powershell
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=3000
```

然后 Python 也使用：

```powershell
--port 3000
```

### 8.4 启动很卡

使用低画质：

```powershell
.\CarlaUE4.exe -quality-level=Low
```

减少其他程序占用，尤其是浏览器、游戏、视频软件和占用 GPU 的程序。

### 8.5 地图加载失败

先使用默认地图或基础地图：

```powershell
python .\doc\carla_straight_avoidance_demo.py --carla-root "D:\CARLA_0.9.13\WindowsNoEditor" --map Town01
```

`Town06`、`Town07`、`Town10` 需要导入 `AdditionalMaps_0.9.13.zip`。新手阶段建议先使用 `Town01` 或 `Town03`。

## 9. 与本文项目脚本的关系

本项目里已经有直行避让脚本：

```text
E:\项目\仿真项目\doc\carla_straight_avoidance_demo.py
```

完整运行顺序：

```powershell
# 终端 1：启动 CARLA 服务端
cd D:\CARLA_0.9.13\WindowsNoEditor
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
```

```powershell
# 终端 2：运行 Python 客户端
cd E:\项目\仿真项目
python .\doc\carla_straight_avoidance_demo.py --carla-root "D:\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```

运行完成后查看：

```text
E:\项目\仿真项目\doc\output\straight_avoidance_log.csv
E:\项目\仿真项目\doc\output\straight_avoidance_curve.png
```

## 10. 官方参考

- CARLA 0.9.13 快速安装和启动：<https://carla.readthedocs.io/en/0.9.13/start_quickstart/>
- CARLA 0.9.13 World and client：<https://carla.readthedocs.io/en/0.9.13/core_world/>
- CARLA Releases：<https://github.com/carla-simulator/carla/releases>
