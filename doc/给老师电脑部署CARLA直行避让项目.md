# 给老师电脑部署 CARLA 直行避让项目

本文回答你的问题：

> 能不能在项目的 `python` 目录下新建 venv 环境，然后在这个环境中安装需要的 Python 3.7，最后整体打包到老师电脑上运行？

结论：不能按这个思路做。`venv` 不能“安装 Python 3.7”，它只能基于已经存在的 Python 解释器创建虚拟环境。Windows 下的 venv 还包含本机绝对路径，通常不适合作为可复制到其他电脑的便携运行环境。

更稳的方案有两个：

1. 推荐方案：老师电脑安装 Python 3.7，然后在项目里创建 venv。
2. 便携方案：项目内放一个便携 Python 3.7 运行时，再随项目一起拷贝。

## 1. 为什么不能把 Python 3.7 安装进 venv

`venv` 的工作方式是：

```text
已有 Python 解释器
        ↓
python.exe -m venv .venv
        ↓
生成隔离环境
```

也就是说，先有 Python，再有 venv。

不能这样理解：

```text
先创建 venv
        ↓
往 venv 里安装 Python 3.7
```

这是错误的。

你的当前报错：

```text
Current Python: 3.10.6 at D:\soft\python\python.exe
found carla-0.9.13-py3.7-win-amd64.egg, but no egg for Python 3.10
```

说明现在命令行仍然在用 Python 3.10，而 CARLA 0.9.13 的 Windows Python API 要求 Python 3.7。

## 2. 为什么不建议直接复制 venv 给老师

Windows venv 里通常包含：

- 本机 Python 解释器路径。
- 本机 pip 路径。
- 本机脚本路径。
- `pyvenv.cfg` 中的 `home = ...`。
- 一些 `.exe` 启动器和路径信息。

如果你把 `.venv-carla-0913` 直接复制到老师电脑，很可能出现：

```text
找不到 python.exe
路径指向你电脑上的 D:\soft\python
Scripts\activate 激活后仍然异常
pip 或 matplotlib 不能用
```

所以：venv 适合本机隔离依赖，不适合跨电脑打包分发。

## 3. 推荐部署方案 A：老师电脑安装 Python 3.7

这是最稳定、最容易排错的方式。

老师电脑需要：

```text
CARLA_0.9.13 WindowsNoEditor
Python 3.7 64-bit
本项目代码
```

部署步骤：

```powershell
cd "E:\项目\仿真项目"
C:\Python37\python.exe -m venv .venv-carla-0913
.\.venv-carla-0913\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r .\python\requirements.txt
python .\python\check_environment.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor"
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```

如果使用 Git Bash：

```bash
cd /e/项目/仿真项目
/c/Python37/python.exe -m venv .venv-carla-0913
source .venv-carla-0913/Scripts/activate
python -m pip install --upgrade pip
python -m pip install -r python/requirements.txt
python python/check_environment.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor"
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03
```

## 4. 便携部署方案 B：项目内放便携 Python 3.7

如果你想尽量减少老师电脑环境配置，可以把 Python 3.7 运行时放在项目里：

```text
E:\项目\仿真项目\python\runtime\python37\python.exe
```

然后项目目录结构变成：

```text
仿真项目\
  python\
    run_straight_avoidance.py
    plot_results.py
    check_environment.py
    run_straight_avoidance.bat
    requirements.txt
    runtime\
      python37\
        python.exe
        python37.dll
        Lib\
        DLLs\
        site-packages\
  doc\
```

注意：这里推荐使用完整 Python 3.7 安装目录或 WinPython 这类便携 Python，不推荐 Python 官方 embeddable zip 直接跑本项目。官方 embeddable zip 是给嵌入式应用用的，默认没有 pip，处理 `numpy/matplotlib` 会更麻烦。

Python 官方 Windows 下载页：<https://www.python.org/downloads/windows/>

Python 3.7.9 发布页：<https://www.python.org/downloads/release/python-379/>

## 5. 便携 Python 3.7 的准备方式

在你自己的电脑上准备一个 Python 3.7 运行目录，例如：

```text
E:\项目\仿真项目\python\runtime\python37
```

然后用这个 Python 安装依赖：

```powershell
cd "E:\项目\仿真项目"
.\python\runtime\python37\python.exe -m pip install --upgrade pip
.\python\runtime\python37\python.exe -m pip install -r .\python\requirements.txt
.\python\runtime\python37\python.exe -m pip install "D:\Software\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.13-cp37-cp37m-win_amd64.whl"
```

检查：

```powershell
.\python\runtime\python37\python.exe .\python\check_environment.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor"
```

通过后，就可以把整个项目目录拷贝给老师。

## 6. 给老师电脑的一键启动方式

我已经新增了启动脚本：

```text
E:\项目\仿真项目\python\run_straight_avoidance.bat
```

它会优先寻找：

```text
python\runtime\python37\python.exe
```

如果没有，再寻找：

```text
.venv-carla-0913\Scripts\python.exe
```

然后先运行：

```text
check_environment.py
```

确认 Python 版本和 CARLA API 正确，再运行主程序。

老师电脑上使用时：

1. 先启动 CARLA 服务端。
2. 双击 `python\run_straight_avoidance.bat`。

如果老师电脑的 CARLA 路径不是：

```text
D:\Software\CARLA_0.9.13\WindowsNoEditor
```

需要编辑 `run_straight_avoidance.bat` 中这一行：

```bat
set "CARLA_ROOT=D:\Software\CARLA_0.9.13\WindowsNoEditor"
```

改成老师电脑的实际 CARLA 路径。

## 7. 打包给老师时建议包含哪些内容

建议打包：

```text
仿真项目\
  python\
  doc\
```

如果使用便携 Python 方案，还要包含：

```text
python\runtime\python37
```

不建议打包：

```text
.venv-carla-0913
__pycache__
python\output
```

其中 `python\output` 是运行结果，可以删除后再打包。

## 8. 老师电脑仍然必须有 CARLA 服务端

即使 Python 环境打包好了，老师电脑仍然需要有 CARLA 服务端：

```text
CARLA_0.9.13\WindowsNoEditor\CarlaUE4.exe
```

原因是 Python 代码只是客户端，不包含仿真世界本体。CARLA 服务端体积很大，通常单独安装或解压。

老师电脑启动 CARLA：

```powershell
cd "D:\Software\CARLA_0.9.13\WindowsNoEditor"
.\CarlaUE4.exe -quality-level=Low -carla-rpc-port=2000
```

然后运行本项目 Python 程序。

## 9. 当前你的下一步

你现在执行：

```bash
/c/Python37/python.exe -m venv .venv-carla-0913
```

报错：

```text
bash: /c/Python37/python.exe: No such file or directory
```

说明 Python 3.7 不在 `C:\Python37`。

你需要先找到 Python 3.7 的真实路径。如果找不到，说明安装没有成功或没有安装到你以为的位置。

找到后再执行类似：

```bash
cd /e/项目/仿真项目
/实际盘符/实际目录/python.exe -m venv .venv-carla-0913
source .venv-carla-0913/Scripts/activate
python --version
```

只有看到：

```text
Python 3.7.x
```

才说明环境切换成功。

## 10. 我的建议

如果只是你自己电脑跑实验：使用方案 A，安装 Python 3.7 后创建 venv。

如果要交给老师运行：使用方案 B，准备 `python\runtime\python37` 便携 Python，然后让老师只需要启动 CARLA 服务端，再双击 `run_straight_avoidance.bat`。
