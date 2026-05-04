# 如何切换到 Python 3.7 虚拟环境

你当前报错：

```text
Current Python: 3.10.6 at D:\soft\python\python.exe
found carla-0.9.13-py3.7-win-amd64.egg, but no egg for Python 3.10
```

含义很明确：你现在运行脚本时使用的还是 Python 3.10，不是 Python 3.7 虚拟环境。

CARLA 0.9.13 的 Windows Python API 是 Python 3.7 版本，所以必须让命令行里的 `python` 指向 Python 3.7 环境。

## 1. 先回到项目根目录

你现在的位置是：

```text
MINGW64 /e/项目/仿真项目/python
```

先回到项目根目录：

```bash
cd /e/项目/仿真项目
```

不要在 `python` 子目录里创建 venv。venv 应该创建在项目根目录：

```text
E:\项目\仿真项目\.venv-carla-0913
```

## 2. 查找 Python 3.7 的安装路径

你需要找到 Python 3.7 的真实路径，例如：

```text
C:\Python37\python.exe
```

或者：

```text
C:\Users\Administrator\AppData\Local\Programs\Python\Python37\python.exe
```

在 Git Bash 中可以先试：

```bash
where.exe python3.7
where.exe python
```

如果 `where.exe python3.7` 找不到，说明 Python 3.7 没有加入 PATH。此时你必须找到安装目录。

可以在 Windows 文件资源管理器里搜索：

```text
python.exe
```

然后找到版本是 `Python 3.7.x` 的那个。

也可以在 PowerShell 里查常见目录：

```powershell
Get-ChildItem -Path "C:\Python37","C:\Users\Administrator\AppData\Local\Programs\Python","D:\soft","D:\Software" -ErrorAction SilentlyContinue -Recurse -Depth 4 -Filter python.exe
```

找到后用这个命令确认版本：

PowerShell：

```powershell
"C:\Python37\python.exe" --version
```

Git Bash：

```bash
/c/Python37/python.exe --version
```

必须输出类似：

```text
Python 3.7.x
```

## 3. 用 Python 3.7 创建 venv

下面假设你的 Python 3.7 路径是：

```text
C:\Python37\python.exe
```

Git Bash 中写成：

```bash
/c/Python37/python.exe
```

创建 venv：

```bash
cd /e/项目/仿真项目
/c/Python37/python.exe -m venv .venv-carla-0913
```

如果你的 Python 3.7 在其他路径，需要替换。例如：

Windows 路径：

```text
D:\Software\Python37\python.exe
```

Git Bash 写法：

```bash
/d/Software/Python37/python.exe -m venv .venv-carla-0913
```

## 4. 激活 venv

Git Bash 中激活：

```bash
source .venv-carla-0913/Scripts/activate
```

激活成功后，命令行前面会出现：

```text
(.venv-carla-0913)
```

然后检查：

```bash
python --version
which python
```

正确结果应该类似：

```text
Python 3.7.x
/e/项目/仿真项目/.venv-carla-0913/Scripts/python
```

如果仍然显示：

```text
Python 3.10.6
D:\soft\python\python.exe
```

说明 venv 没有激活成功，或者你创建 venv 时用错了 Python 版本。

## 5. 安装依赖

激活 venv 后执行：

```bash
python -m pip install --upgrade pip
python -m pip install -r python/requirements.txt
```

可以选择把 CARLA wheel 安装进 venv：

```bash
python -m pip install "D:/Software/CARLA_0.9.13/WindowsNoEditor/PythonAPI/carla/dist/carla-0.9.13-cp37-cp37m-win_amd64.whl"
```

如果不安装也可以，主程序会通过 `--carla-root` 自动加载 CARLA `.egg`。

## 6. 运行程序

确认 CARLA 服务端已经运行后，在项目根目录执行：

```bash
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03
```

注意：

- 当前是 Git Bash，所以脚本路径写 `python/run_straight_avoidance.py`。
- 不要写 `.\python\run_straight_avoidance.py`。
- `--carla-root` 可以写 `D:/Software/...`，不要写反斜杠。

## 7. 如果已经错误创建了 Python 3.10 venv

如果你之前用 Python 3.10 创建过 `.venv-carla-0913`，需要删除后重新创建。

Git Bash：

```bash
cd /e/项目/仿真项目
rm -rf .venv-carla-0913
/c/Python37/python.exe -m venv .venv-carla-0913
source .venv-carla-0913/Scripts/activate
python --version
```

PowerShell：

```powershell
cd "E:\项目\仿真项目"
Remove-Item -Recurse -Force .\.venv-carla-0913
C:\Python37\python.exe -m venv .venv-carla-0913
.\.venv-carla-0913\Scripts\activate
python --version
```

只有当 `python --version` 显示 `Python 3.7.x` 时，才能继续运行 CARLA 脚本。

## 8. 当前最应该执行的命令

如果 Python 3.7 路径是 `C:\Python37\python.exe`：

```bash
cd /e/项目/仿真项目
/c/Python37/python.exe -m venv .venv-carla-0913
source .venv-carla-0913/Scripts/activate
python --version
python -m pip install --upgrade pip
python -m pip install -r python/requirements.txt
python python/run_straight_avoidance.py --carla-root "D:/Software/CARLA_0.9.13/WindowsNoEditor" --port 2000 --map Town03
```

如果第一行 `/c/Python37/python.exe -m venv ...` 报“没有这个文件”，说明你的 Python 3.7 不在 `C:\Python37`，需要先找到实际安装路径再替换。
