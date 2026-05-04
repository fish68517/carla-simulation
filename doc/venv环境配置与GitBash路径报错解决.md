# venv 环境配置与 Git Bash 路径报错解决

本文解决你当前遇到的报错，并说明如何正确配置 `venv` 环境运行 CARLA Python 代码。

你当前是在 `MINGW64 / Git Bash` 中执行了 PowerShell 风格命令：

```bash
cd E:\项目\仿真项目
.\.venv-carla-0913\Scripts\activate
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```

所以出现：

```text
bash: cd: E:项目仿真项目: No such file or directory
bash: ..venv-carla-0913Scriptsactivate: command not found
D:\soft\python\python.exe: can't open file 'E:\\项目\\仿真项目\\.pythonrun_straight_avoidance.py'
```

这不是 CARLA 服务端问题，也不是 Python 代码文件不存在，而是命令行环境用错了。

## 1. 根本原因

你当前终端提示符是：

```text
Administrator@WIN-MAB9DRR1MTC MINGW64 /e/项目/仿真项目
```

这说明你正在使用 Git Bash，而不是 PowerShell。

两种终端的路径写法不同：

| 终端 | Windows 路径 | 进入目录命令 | 激活 venv |
|---|---|---|---|
| PowerShell | `E:\项目\仿真项目` | `cd E:\项目\仿真项目` | `.\.venv-carla-0913\Scripts\activate` |
| Git Bash / MINGW64 | `/e/项目/仿真项目` | `cd /e/项目/仿真项目` | `source .venv-carla-0913/Scripts/activate` |

在 Git Bash 中，反斜杠 `\` 会被当成转义字符，所以：

```bash
E:\项目\仿真项目
```

会被 Bash 解释错，导致路径变成类似：

```text
E:项目仿真项目
```

同理：

```bash
.\python\run_straight_avoidance.py
```

会被解释错成：

```text
.pythonrun_straight_avoidance.py
```

## 2. 先确认 Python 版本

CARLA 0.9.13 自带的 Windows Python API 是 Python 3.7 版本：

```text
D:\Software\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.13-cp37-cp37m-win_amd64.whl
D:\Software\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.13-py3.7-win-amd64.egg
```

所以运行本项目建议使用 Python 3.7 64 位。

当前默认 Python 是：

```text
D:\soft\python\python.exe
Python 3.10.6
```

这个版本不能直接加载 CARLA 0.9.13 的 Python 3.7 API。

先检查是否已经安装 Python 3.7：

PowerShell：

```powershell
where.exe python
where.exe python3.7
```

Git Bash：

```bash
where.exe python
where.exe python3.7
```

如果找不到 Python 3.7，需要先安装 Python 3.7 64 位。安装时建议勾选：

```text
Add Python 3.7 to PATH
```

## 3. 推荐方案：使用 PowerShell 运行

如果你不熟悉 Git Bash，建议直接打开 PowerShell，然后执行下面命令。

### 3.1 进入项目目录

```powershell
cd E:\项目\仿真项目
```

如果路径包含中文但 PowerShell 显示异常，可以使用引号：

```powershell
cd "E:\项目\仿真项目"
```

### 3.2 创建 venv

假设 Python 3.7 安装在：

```text
C:\Python37\python.exe
```

创建虚拟环境：

```powershell
C:\Python37\python.exe -m venv .venv-carla-0913
```

如果你的 Python 3.7 路径不同，把 `C:\Python37\python.exe` 换成实际路径。

### 3.3 激活 venv

```powershell
.\.venv-carla-0913\Scripts\activate
```

如果 PowerShell 提示脚本执行策略不允许，先执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

然后再次激活：

```powershell
.\.venv-carla-0913\Scripts\activate
```

激活成功后，命令行前面通常会出现：

```text
(.venv-carla-0913)
```

### 3.4 安装依赖

```powershell
python -m pip install --upgrade pip
python -m pip install -r .\python\requirements.txt
```

如果你想把 CARLA wheel 安装进 venv，可以执行：

```powershell
python -m pip install "D:\Software\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.13-cp37-cp37m-win_amd64.whl"
```

即使不安装这个 wheel，主程序也可以通过 `--carla-root` 自动加载 CARLA 的 `.egg`。

### 3.5 运行直行避让程序

确认 CARLA 服务端已经启动后，运行：

```powershell
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```

## 4. 如果坚持使用 Git Bash / MINGW64

如果你的终端显示 `MINGW64`，必须使用 Bash 路径写法。

### 4.1 进入项目目录

错误写法：

```bash
cd E:\项目\仿真项目
```

正确写法：

```bash
cd /e/项目/仿真项目
```

你的提示符已经显示：

```text
MINGW64 /e/项目/仿真项目
```

这说明你其实已经在项目目录里，不需要再执行 `cd E:\项目\仿真项目`。

### 4.2 创建 venv

如果 Python 3.7 在 `C:\Python37\python.exe`：

```bash
/c/Python37/python.exe -m venv .venv-carla-0913
```

如果 Python 3.7 在其他位置，要改成 Git Bash 路径。例如：

```text
D:\Tools\Python37\python.exe
```

在 Git Bash 中写成：

```bash
/d/Tools/Python37/python.exe -m venv .venv-carla-0913
```

### 4.3 激活 venv

错误写法：

```bash
.\.venv-carla-0913\Scripts\activate
```

正确写法：

```bash
source .venv-carla-0913/Scripts/activate
```

激活后检查 Python：

```bash
python --version
which python
```

期望看到 Python 3.7，并且路径位于：

```text
/e/项目/仿真项目/.venv-carla-0913/Scripts/python
```

### 4.4 安装依赖

```bash
python -m pip install --upgrade pip
python -m pip install -r python/requirements.txt
```

可选：安装 CARLA wheel。

Git Bash 写法：

```bash
python -m pip install "/d/Software/CARLA_0.9.13/WindowsNoEditor/PythonAPI/carla/dist/carla-0.9.13-cp37-cp37m-win_amd64.whl"
```

### 4.5 运行直行避让程序

错误写法：

```bash
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```

正确写法：

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03
```

注意：

- 脚本路径用 `/`：`python/run_straight_avoidance.py`
- CARLA 路径建议也用 `/`：`D:/Software/CARLA_0.9.13/WindowsNoEditor`
- 不要在 Git Bash 中写 `.\python\...`

## 5. 两套完整命令

### 5.1 PowerShell 完整命令

```powershell
cd "E:\项目\仿真项目"
C:\Python37\python.exe -m venv .venv-carla-0913
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv-carla-0913\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r .\python\requirements.txt
python .\python\run_straight_avoidance.py --carla-root "D:\Software\CARLA_0.9.13\WindowsNoEditor" --port 2000 --map Town03
```

### 5.2 Git Bash 完整命令

```bash
cd /e/项目/仿真项目
/c/Python37/python.exe -m venv .venv-carla-0913
source .venv-carla-0913/Scripts/activate
python -m pip install --upgrade pip
python -m pip install -r python/requirements.txt
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03
```

如果你的 Python 3.7 不在 `/c/Python37/python.exe`，必须替换成你的实际 Python 3.7 路径。

## 6. 验证环境是否正确

激活 venv 后执行：

```bash
python --version
python -c "import sys; print(sys.executable)"
```

正确结果应该满足：

```text
Python 3.7.x
路径位于 .venv-carla-0913
```

再验证 CARLA API 是否能导入：

PowerShell：

```powershell
python -c "import sys; sys.path.insert(0, r'D:\Software\CARLA_0.9.13\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.13-py3.7-win-amd64.egg'); import carla; print(carla)"
```

Git Bash：

```bash
python -c "import sys; sys.path.insert(0, 'D:/Software/CARLA_0.9.13/WindowsNoEditor/PythonAPI/carla/dist/carla-0.9.13-py3.7-win-amd64.egg'); import carla; print(carla)"
```

如果这里能输出 `carla` 模块路径，说明 Python API 可用。

## 7. 当前报错逐条解释

### 7.1 `bash: cd: E:项目仿真项目: No such file or directory`

原因：

```bash
cd E:\项目\仿真项目
```

是 PowerShell 写法，不是 Bash 写法。

修复：

```bash
cd /e/项目/仿真项目
```

### 7.2 `bash: ..venv-carla-0913Scriptsactivate: command not found`

原因：

```bash
.\.venv-carla-0913\Scripts\activate
```

是 PowerShell 写法。

修复：

```bash
source .venv-carla-0913/Scripts/activate
```

### 7.3 `can't open file 'E:\\项目\\仿真项目\\.pythonrun_straight_avoidance.py'`

原因：

```bash
.\python\run_straight_avoidance.py
```

中的反斜杠被 Bash 当成转义符，导致路径变成：

```text
.pythonrun_straight_avoidance.py
```

修复：

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03
```

## 8. 最建议你现在执行的命令

如果你继续使用当前 `MINGW64` 终端，并且已经安装 Python 3.7 到 `C:\Python37\python.exe`，直接执行：

```bash
cd /e/项目/仿真项目
/c/Python37/python.exe -m venv .venv-carla-0913
source .venv-carla-0913/Scripts/activate
python -m pip install --upgrade pip
python -m pip install -r python/requirements.txt
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03
```

如果还没有安装 Python 3.7，先不要继续运行 CARLA 脚本。先安装 Python 3.7 64 位，再创建 venv。
