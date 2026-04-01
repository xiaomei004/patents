# 模块一代码开发说明

本目录用于存放“模块一：专利检索与可专利性分析”的实际代码，不存放需求文档、方案文档和产品分析文档。

## 当前目录

- `frontend/`
  前端项目，使用 `Next.js + TypeScript`
- `backend/`
  后端项目，使用 `FastAPI + SQLAlchemy`
- `start-backend.ps1`
  启动后端脚本
- `start-frontend.ps1`
  启动前端脚本
- `start-all.ps1`
  同时启动前后端脚本

## 当前产品流程

当前模块一按“AI + 人工协同”的方式工作，流程如下：

1. 新建分析任务，手动填写任务名称、发明名称、技术领域
2. 上传源文件，点击“解析源文件”
3. AI整理出：
   - 核心技术内容
   - 技术效果
4. 你将步骤 2 的内容复制到外部专利平台，手动进行语义检索
5. 将语义检索下载的专利文件上传到系统
6. AI提取：
   - 关键词
   - 同义词 / 近义词
   - 技术效果关键词
   - IPC / CPC 分类号
7. 你再拿这些结果去外部平台做高级搜索 / 分类号搜索，手动找到待对比文件
8. 上传待对比文件
9. AI执行对比分析与三性评价
10. 生成《专利性分析报告》

## 当前已实现能力

### 前端

- 任务列表页
- 新建任务页
- 任务工作台页
- 源文件上传
- 语义检索结果上传
- 待对比文件上传
- 步骤 2 结果展示与复制
- 步骤 4 关键词结果编辑与保存
- 步骤 6 对比分析结果展示
- 报告生成与导出

### 后端

- 创建任务
- 获取任务详情
- 上传单个文件
- 批量上传文件
- 源文件解析
- 关键词与分类号提取
- 对比分析
- 报告生成
- 报告导出

### 当前支持的文件格式

- `doc`
- `docx`
- `pdf`
- `md`
- `txt`

## 技术栈

### 前端

- `Next.js`
- `TypeScript`

### 后端

- `FastAPI`
- `Pydantic`
- `SQLAlchemy`

### 数据库

- 默认可用本地 `SQLite`
- 也支持切换到 `PostgreSQL`

### LLM

- 当前通过 Anthropic 兼容接口接入
- 支持 MiniMax Anthropic 兼容模式

### 检索

- 当前支持：
  - `mock`
  - `custom_http`

## 启动方式

### 方式一：使用脚本

在 `模块一/代码开发` 目录下：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\start-all.ps1
```

也可以单独启动：

```powershell
.\start-backend.ps1
.\start-frontend.ps1
```

脚本当前行为：

- 后端脚本只会在首次创建虚拟环境或 `requirements.txt` 更新后重新安装依赖
- 前端脚本只会在首次安装或 `package.json / package-lock.json` 更新后重新安装依赖
- 平时重复启动时不会反复执行完整安装

### 方式二：手动启动后端

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

后端默认地址：

`http://localhost:8000`

### 方式三：手动启动前端

```powershell
cd frontend
npm install
npm run dev
```

前端默认地址：

`http://localhost:3000`

## 环境变量

### 后端 `.env`

后端支持自动读取：

`backend/.env`

常见配置示例：

```env
ANTHROPIC_BASE_URL=https://api.minimaxi.com/anthropic
ANTHROPIC_API_KEY=your_api_key
ANTHROPIC_MODEL=MiniMax-M2.7
```

### 数据库配置

如果不设置 `DATABASE_URL`，默认使用本地 SQLite。

如果要切换 PostgreSQL，可配置：

```env
DATABASE_URL=postgresql+psycopg://patent:patent@localhost:5432/patent_ai
```

### 自定义检索接口

如果要接真实检索接口，可配置：

```env
SEARCH_PROVIDER=custom_http
SEARCH_API_URL=https://your-search-api
SEARCH_API_KEY=your_search_api_key
```

返回结构约定为：

```json
{
  "results": [
    {
      "id": "optional",
      "title": "...",
      "publication_no": "...",
      "applicant": "...",
      "abstract": "...",
      "similarity_score": 0.82,
      "matched_innovations": ["..."]
    }
  ]
}
```

## 当前说明

- 当前数据库中旧任务如果是在乱码修复前生成的，页面仍可能显示旧结果
- 这种情况需要重新执行相关步骤，覆盖旧的解析结果、对比结果和报告
- 如果页面按钮无反应，先确认前后端都已重启，并使用最新代码

## 推荐测试顺序

建议按下面顺序做回归测试：

1. 新建任务
2. 上传源文件并解析
3. 检查步骤 2 是否正常输出核心技术内容和技术效果
4. 上传语义检索结果文件
5. 点击“AI提取关键词与分类号”
6. 检查步骤 4 结果是否正常
7. 上传至少 1 篇待对比文件
8. 点击“开始对比源文件与待对比文件”
9. 检查步骤 6 是否正常输出对比分析
10. 生成并导出报告
