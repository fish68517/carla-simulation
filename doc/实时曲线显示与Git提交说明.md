# 实时曲线显示与 Git 提交说明

## 1. 关于“加速和减速曲线”的实现建议

我的建议是采用：

```text
运行时实时显示曲线
+ 运行结束后自动保存 PNG 和 CSV
```

原因很直接：

1. 实时曲线便于你观察避让决策是否在正确时刻触发。
2. 结束后保存 PNG 和 CSV，便于写报告、提交老师、复现实验。
3. 不需要额外接入 Web 页面或 GUI 框架，直接用 `matplotlib` 就能落地，复杂度最低。

因此我没有只做“运行结束后画图”，而是把系统升级成两种模式同时支持：

- 在线实时显示
- 离线结果保存

## 2. 我已经完成的功能

我已经完成了这些改动：

1. 根目录新增 [.gitignore](<E:/项目/仿真项目/.gitignore:1>)
2. 主脚本新增实时曲线参数：
   - [run_straight_avoidance.py](<E:/项目/仿真项目/python/run_straight_avoidance.py:1>)
3. 绘图模块新增实时绘图器：
   - [plot_results.py](<E:/项目/仿真项目/python/plot_results.py:1>)

现在脚本支持：

```text
运行 CARLA 避让时，实时显示速度/加速度/油门刹车/前车距离曲线
运行结束后自动保存 PNG
同时继续保存 CSV 和 summary.json
```

## 3. 现在能显示哪些曲线

实时窗口会显示 4 组曲线：

1. 主车实际速度 `speed_kmh` 和目标速度 `target_speed_kmh`
2. 主车纵向加速度 `signed_accel_mps2`
3. 油门 `throttle` 和刹车 `brake`
4. 前车距离 `front_gap_m`

其中你特别关心的“加速和减速曲线”，核心就是第二张：

```text
signed_accel_mps2
```

含义：

- 大于 0：加速
- 小于 0：减速

因此这张曲线就是最直接的“加速/减速过程表示”。

## 4. 如何开启实时曲线显示

新增参数：

- `--live-plot`
- `--live-plot-interval`

说明：

- `--live-plot`：打开实时曲线显示窗口
- `--live-plot-interval`：每多少帧刷新一次曲线，默认 `5`

推荐运行命令：

```bash
cd /e/项目/仿真项目
source .venv-carla-0913/Scripts/activate
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03 --lead-distance 25 --avoid-count 3 --duration 40 --live-plot
```

如果你觉得刷新太频繁，可以调大：

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03 --lead-distance 25 --avoid-count 3 --duration 40 --live-plot --live-plot-interval 10
```

## 5. 输出文件仍然会保留

即使你打开实时曲线，脚本结束后仍会保存：

- `python/output/straight_avoidance_log.csv`
- `python/output/straight_avoidance_summary.json`
- `python/output/straight_avoidance_curve.png`

如果你用了自定义路径，就保存到你传入的 `--csv`、`--summary`、`--plot` 路径。

## 6. 我已经完成的验证

我已经实际验证过实时曲线模式，运行命令是：

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03 --lead-distance 25 --avoid-count 1 --duration 8 --live-plot --live-plot-interval 10
```

验证结果：

- 实时绘图器初始化成功
- 避让流程正常完成
- 结束后成功保存 PNG

测试输出例如：

- [straight_avoidance_summary_live_test.json](<E:/项目/仿真项目/python/output/straight_avoidance_summary_live_test.json:1>)
- [straight_avoidance_curve_live_test.png](<E:/项目/仿真项目/python/output/straight_avoidance_curve_live_test.png:1>)

## 7. `.gitignore` 现在会忽略什么

根目录 [.gitignore](<E:/项目/仿真项目/.gitignore:1>) 目前忽略了这些内容：

- `.venv-carla-0913/`
- `__pycache__/`
- Python 编译缓存
- `python/output/`
- `python/runtime/`
- `python/python-3.7.9-amd64.exe`

这样做的目的是：

```text
只提交代码和文档
不提交虚拟环境
不提交运行结果
不提交大型安装包
```

这更适合 Git 仓库管理。

## 8. 最推荐的提交方式

你现在提交 Git 时，建议只提交：

- `python/*.py`
- `python/*.bat`
- `python/requirements.txt`
- `doc/*.md`
- `.gitignore`

不建议提交：

- `.venv-carla-0913`
- `python/output`
- `python-3.7.9-amd64.exe`

## 9. 最短结论

对于“避让时显示加速和减速曲线”，最合适的实现不是只在结束后画图，而是：

```text
运行中实时显示
+ 结束后自动保存
```

现在这个功能已经完成，你直接在运行命令后加上：

```text
--live-plot
```

即可使用。
