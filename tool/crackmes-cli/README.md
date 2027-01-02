# crackmes-cli

一个用于查询 [crackmes.one](https://crackmes.one/) 题目、下载 ZIP 并自动解压的 Python 命令行工具。默认解压密码为 `crackmes.one`，不需要登录网站。

支持 ZipCrypto 和 AES 加密 ZIP；解压时会拦截绝对路径、`..` 路径穿越及符号链接，避免压缩包写出目标目录。

## 安装

需要 Python 3.10 或更高版本。

```bash
cd crackmes-cli
uv sync
```

也可以在其他虚拟环境中安装：

```bash
python -m pip install -e .
```

## Web 应用（React + Flask）

前端位于 `frontend/`，使用 React、TypeScript、Vite 和 shadcn/ui；Flask 提供 `/api/search`、`/api/crackmes/<ID>`、`/api/download` 接口，并复用 requests 查询与下载逻辑。

### 构建并启动

```bash
# 构建前端，并自动复制到 Flask templates/ 和 static/
cd frontend
pnpm install
pnpm build

# 返回项目根目录，启动 Flask
cd ..
uv sync
uv run crackmes-web
```

打开 <http://127.0.0.1:5000>。页面顶部的“解压设置”可输入绝对路径，或点击“选择文件夹”打开本机系统目录选择框。例如选择 `D:\CTF`、分类填写 `pwn`，最终保存到 `D:\CTF\pwn\YYYY\MM\DD`。Web 默认保存到 `downloads/web/reverse/YYYY/MM/DD`，分类可改为 `pwn` 等单个目录名。默认根目录和分类分别通过环境变量 `CRACKMES_DOWNLOAD_DIR`、`CRACKMES_CATEGORY` 修改；监听地址和端口分别使用 `CRACKMES_HOST`、`CRACKMES_PORT`。

“解压设置”修改后会自动保存到项目根目录的 `settings.json`（下载成功时也会记录最后使用的目录），刷新页面或重启服务后仍然生效；把该文件清空内容即可恢复默认。

前端构建集成脚本为 `frontend/scripts/integrate.mjs`，它会将 `dist/index.html` 复制为 `src/crackmes_web/templates/index.html`，并将资源复制到 `src/crackmes_web/static/`。因此生产环境不需要单独启动 Node 服务。

### 前后端分离开发

终端一启动 Flask：

```bash
uv run crackmes-web
```

终端二启动 Vite：

```bash
cd frontend
pnpm dev
```

打开 <http://127.0.0.1:5173>，Vite 会将 `/api` 请求代理到 Flask。

## CLI 使用

以下示例使用 `uv run`；执行过 `pip install -e .` 后可直接把 `uv run crackmes` 换成 `crackmes`。

### 搜索

```bash
# 按名称关键词搜索
uv run crackmes search keygen

# 按作者、难度、平台筛选
uv run crackmes search --author crazy_bg --difficulty 1 3 --platform Windows

# 第二页、按下载量升序、JSON 输出
uv run crackmes search keygen --page 2 --sort downloads --order asc --json
```

`--language`、`--arch`、`--platform` 和 `--label` 均可重复。网站中的语言、平台和标签值会原样作为筛选值，例如 `--language Python --platform Windows`。

### 查看题目详情

```bash
uv run crackmes info 6b11a68b2c7537120cbe8f99
uv run crackmes info "meteor_dev's keygen #1"
```

### 下载并解压

```bash
# 推荐：使用搜索结果中的 24 位 ID
uv run crackmes download 6b11a68b2c7537120cbe8f99

# 也支持题目链接或完整名称
uv run crackmes dl https://crackmes.one/crackme/6b11a68b2c7537120cbe8f99

# 指定保存根目录和分类、只下载 ZIP
uv run crackmes download <ID> -o ./challenges --category reverse
uv run crackmes download <ID> --category pwn
uv run crackmes download <ID> --no-extract
```

解压时会自动递归处理内层 ZIP：如果解压出来的文件里还有 ZIP，会自动解压到与 ZIP 同名的文件夹（如 `inner.zip` → `inner/`），依次尝试**无密码**和**外层密码**（`crackmes.one`），最深 5 层；其他密码、损坏或包含不安全路径的内层 ZIP 会保留原样，不影响整体解压。

下载完成后会在解压目录写入一个 `README.md`，包含题目链接、ID、作者、难度等信息和完整的解压目录树，方便以后翻找。

按下载当天日期组织目录，分类默认为 `reverse`。每次下载都会新建目录；如果当天目录已经存在，会自动追加 `-1`、`-2` 等后缀：

```text
downloads/
└── reverse/
    └── 2026/
        └── 12/
            ├── 22/
            │   ├── <题目ID>.zip
            │   └── ...解压后的题目文件...
            ├── 22-1/
            └── 22-2/
```

工具只负责下载和解压，不会运行题目中的程序。请在虚拟机或隔离环境中分析来源不明的可执行文件。

