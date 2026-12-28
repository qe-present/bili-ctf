## 1. 在 Jupyter 实际使用的配置目录中设置 token

```python
from pathlib import Path
from jupyter_core.paths import jupyter_config_dir

config_path = Path(jupyter_config_dir()) / "jupyter_notebook_config.py"
config_path.parent.mkdir(parents=True, exist_ok=True)

with config_path.open("a", encoding="utf-8") as f:
    f.write('\nc.NotebookApp.token = "ida"\n')

print(config_path)
```

这样会直接使用 IDA 内 Jupyter 的实际配置目录，避免之前写到了错误位置。

## 2. 停止旧的 Notebook 服务

继续在 IPyIDA 控制台执行：

```python
from ipyida.notebook import _popen_python_module

result = _popen_python_module(
    "jupyter", "notebook", "stop", "8889"
).wait()

print(result)
```

返回 `0` 通常表示停止成功。

## 3. 重新打开

```python
%open_notebook
```

这时地址末尾应该变成：

```text
?kernel_name=proxy&token=ida-local-9f3ab27c65e84d1c
```

如果仍然不变，把第一步打印出的 `config_path`、第二步的返回值，以及新的 URL 贴出来，就能继续定位是旧服务未停止，还是配置没有被加载。