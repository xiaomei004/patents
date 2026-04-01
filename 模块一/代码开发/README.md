# 模块一代码开发目录说明

本目录只用于存放模块一的实际代码，不存放需求文档、方案文档、接口说明文档。

## 目录边界

- `文档/`：放需求、流程、页面、接口、Prompt、开发方案
- `代码开发/`：放前端、后端、脚本、配置文件、数据库脚本

## 当前实现

当前版本已经切换为“AI整理 + 人工外部检索 + AI继续分析”的协同流程。

- `frontend/`
  - Next.js + TypeScript
  - 首页
  - 新建任务页
  - 任务工作台
- `backend/`
  - FastAPI
  - 源文件上传与解析
  - 语义检索结果批量上传
  - 关键词 / 技术效果关键词 / IPC 提取
  - 待对比文件批量上传
  - 源文件与待对比文件对比分析
  - 报告生成与导出

当前 AI 链路已支持：

- 未配置模型时：走本地规则 fallback
- 配置 `ANTHROPIC_API_KEY` 后：走真实 LLM
- 默认按 `MiniMax Anthropic 兼容接口` 接入

当前文档上传链路已支持基础解析：

- `docx`
- `pdf`
- `md`
- `txt`

## 默认技术路线

- 前端：`Next.js + TypeScript`
- 后端：`FastAPI + Pydantic`
- 数据库：当前为内存存储，后续切换 `PostgreSQL`
- AI：当前为占位 pipeline，后续切换 `LLM API + 多步 Prompt 编排`

## 启动方式

推荐直接在 `代码开发/` 目录使用启动脚本：

```powershell
.\start-backend.ps1
.\start-frontend.ps1
.\start-all.ps1
```

- `start-backend.ps1`：创建后端虚拟环境、安装依赖、启动 FastAPI
- `start-frontend.ps1`：安装前端依赖、启动 Next.js
- `start-all.ps1`：打开两个 PowerShell 窗口，分别启动前后端

### 1. 启动后端

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

如果 PowerShell 首次不允许执行脚本，可在当前窗口临时执行：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

如需使用 PostgreSQL，请先设置环境变量：

```powershell
$env:DATABASE_URL="postgresql+psycopg://patent:patent@localhost:5432/patent_ai"
```

如果未设置，当前后端会默认使用本地 `SQLite` 文件：

`backend/module1.db`

当前代码已支持自动读取 `backend/.env`，测试环境下推荐直接把配置写进该文件，这样每次启动都不需要手动设置。

如需启用真实 LLM，也可以手动设置：

```powershell
$env:ANTHROPIC_BASE_URL="https://api.minimaxi.com/anthropic"
$env:ANTHROPIC_API_KEY="your_api_key"
$env:ANTHROPIC_MODEL="MiniMax-M2.7"
```

后端默认地址：

`http://localhost:8000`

### 2. 启动前端

```powershell
cd frontend
npm install
npm run dev
```

前端默认地址：

`http://localhost:3000`

## 下一步开发重点

建议接下来按这个顺序继续：

1. 优化源文件解析准确率
2. 优化语义检索结果文档的摘要提取
3. 优化待对比文件逐篇差异分析
4. 补充人工流程操作留痕
5. 再考虑第二阶段轻 RAG

## 当前操作流程

1. 上传源文件
2. 点击“解析源文件”，获取 AI 整理的核心技术内容和技术效果
3. 将步骤 2 的内容复制到外部语义检索平台，手动检索并下载最相关的 10 篇专利
4. 将这 10 篇专利批量上传到“语义检索结果文件夹”
5. 点击“AI提取关键词与IPC分类”，获取：
   - 核心创新点关键词
   - 技术效果关键词
   - 同义词 / 近义词
   - IPC / CPC
6. 你再根据这些词手动继续检索相关专利，并下载 10 篇待对比专利
7. 将这 10 篇待对比专利批量上传到“待对比文件夹”
8. 点击“开始对比源文件与待对比文件”
9. 查看 AI 输出的分析结果，并生成报告

## 后续说明

如继续开发，应以 [模块一总体开发文档.md](/c:/Users/chen/Desktop/实习/26-3月-宋丁沣/20260326答复-AI赋能专利流程相关的问题/模块一/文档/模块一总体开发文档.md) 为主入口文档。
