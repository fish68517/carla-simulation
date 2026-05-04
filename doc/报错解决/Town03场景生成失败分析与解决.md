# Town03 场景生成失败分析与解决

## 1. 这次报错不是 CARLA 服务端没启动

从你的日志看，CARLA 服务端连接是成功的：

```text
Using CARLA Python API: ...carla-0.9.13-py3.7-win-amd64.egg
Detected CARLA root: D:\Software\CARLA_0.9.13\WindowsNoEditor
Connected to CARLA server at 127.0.0.1:2000
Client version: 0.9.13; server version: 0.9.13
Loading map: Town03
```

这几行说明：

- Python 3.7 虚拟环境已经生效。
- `carla` Python API 导入成功。
- 成功连接到了 `127.0.0.1:2000`。
- 客户端版本和服务端版本一致，都是 `0.9.13`。
- `Town03` 地图也已经开始加载。

因此问题不在：

- `CarlaUE4.exe` 是否启动。
- 端口 `2000` 是否可连。
- CARLA 根目录是否正确。
- Python 版本是否错误。

## 2. `INFO: Could not find the required file in cache` 不是错误

你看到这些日志：

```text
INFO:  Could not find the required file in cache, downloading...  Carla/Maps//OpenDrive/Town03.xodr
INFO:  Could not find the required file in cache, downloading...  Carla/Maps//Nav/Town03.bin
INFO:  Could not find the required file in cache, downloading...  Carla/Maps//TM/Town03.bin
```

这不是失败，而是正常现象。

含义是：

- CARLA 在第一次加载 `Town03` 时，需要把地图相关文件放入本地缓存。
- 包括 OpenDrive 路网文件、导航文件、Traffic Manager 文件。
- 第一次加载会看到这些信息，后续再次使用时一般不会重复下载。

真正的失败发生在后面：

```text
RuntimeError: Could not spawn the scenario on a straight segment. Try --map Town01.
```

## 3. 根本原因

失败点在脚本的 `spawn_scenario()`。

旧逻辑要求：

1. 起始出生点必须不在路口。
2. 从主车起点到障碍车之间，必须沿当前车道前进约 `35 m`。
3. 在此基础上，还要求前方额外约 `30 m` 路段也基本保持笔直。
4. 整段路的航向角变化阈值非常小。

也就是它实际在找：

```text
一段大约 65 m 的非路口、近似直线路段
```

而 `Town03` 的很多出生点：

- 离路口较近。
- 道路带弯。
- 可用的长直线路段不够多。

所以脚本虽然已经连上了 CARLA，也加载了 `Town03`，但找不到满足它内部筛选条件的场景，最终抛出了：

```text
Could not spawn the scenario on a straight segment
```

这属于：

```text
场景筛选逻辑过严
```

不是：

```text
CARLA 平台启动失败
```

## 4. 我已经做的代码修复

我已经修改了 [run_straight_avoidance.py](<E:/项目/仿真项目/python/run_straight_avoidance.py:1>) 的场景搜索逻辑。

现在脚本会按多级策略尝试：

1. 先找严格的直线路段。
2. 找不到时，放宽直线判定阈值。
3. 还找不到时，缩短障碍车前向距离。
4. 再找不到时，退化为“同车道可放置”方案，而不是只接受非常严格的直线。

脚本运行时会输出类似：

```text
Trying scenario search profile: strict-straight gap=35.0m
Trying scenario search profile: relaxed-straight gap=35.0m
Trying scenario search profile: same-lane fallback gap=25.0m
Spawned scenario with profile: ...
```

这比旧版本稳健很多，尤其在 `Town03` 上。

## 5. 你这次报错的直接结论

可以明确归因：

```text
CARLA 服务端已正常启动
Python 客户端已正常连接
Town03 已开始加载
失败发生在“生成主车+障碍车的实验场景”阶段
```

也就是：

```text
连接成功，但场景生成失败
```

## 6. 现在建议你这样重试

先在项目根目录运行更新后的脚本：

```bash
cd /e/项目/仿真项目
source .venv-carla-0913/Scripts/activate
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03
```

如果仍然失败，按下面顺序排查。

### 6.1 方案一：减小前车距离

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03 --lead-distance 25
```

如果还不行：

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03 --lead-distance 20
```

### 6.2 方案二：先改用 Town01 验证

`Town01` 一般比 `Town03` 更容易找到符合条件的路段。

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town01
```

### 6.3 方案三：不重新加载地图

如果你已经在 CARLA 窗口中手工确认当前地图就是你想要的地图，可以让脚本直接使用当前世界：

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --no-load-map
```

## 7. 如何判断问题已经解决

如果场景生成成功，你会看到类似输出：

```text
Trying scenario search profile: ...
Spawned scenario with profile: ...
Running straight avoidance: 30.0s, 600 frames
CSV saved to: ...
Summary saved to: ...
Plot saved to: ...
```

运行完成后应生成：

```text
E:\项目\仿真项目\python\output\straight_avoidance_log.csv
E:\项目\仿真项目\python\output\straight_avoidance_summary.json
E:\项目\仿真项目\python\output\straight_avoidance_curve.png
```

## 8. 最短结论

这次报错的本质不是“CARLA 没启动”，而是“脚本在 Town03 上没找到满足旧版严格条件的出生场景”。

现在代码已经放宽搜索逻辑。优先重新运行更新后的脚本；如果仍然失败，先把 `--lead-distance` 降到 `25` 或 `20`，或者先切换到 `Town01` 验证整套流程。
