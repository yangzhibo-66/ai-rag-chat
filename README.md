# AI RAG 知识库对话系统

![Python](https://img.shields.io/badge/Python-3.13-3776ab) ![FastAPI](https://img.shields.io/badge/FastAPI-async-009688) ![Vue](https://img.shields.io/badge/Vue-3-42b883) ![Element Plus](https://img.shields.io/badge/Element%20Plus-2-409eff) ![Chroma](https://img.shields.io/badge/Vector-Chroma%20%2F%20FAISS-orange) ![License](https://img.shields.io/badge/License-MIT-green)

一个**检索增强生成（RAG）知识库对话系统**：上传 PDF / DOCX / Markdown / 图片等文档构建个人知识库，AI 基于文档内容回答问题 —— 带页码溯源、无依据拒答、答案-证据一致性自检，全部回答有据可查。

支持多用户隔离、管理后台、用户自带模型配置（BYOK），并提供 RAG 检索质量评测工具。仓库不预设模型、API 地址或密钥；首次登录后可在设置页分别填写对话和嵌入模型。

## ✨ 核心特性

### 文档处理管线

- **PDF 智能解析**：PyMuPDF 逐页按文字量/图片覆盖率分类为原生文本页、扫描页、混合页；扫描页渲染后走 OCR 兜底，混合页对大图做 OCR；表格用 `find_tables` 转 Markdown；双栏页按栏恢复阅读顺序
- **DOCX 结构遍历**：按正文顺序遍历段落与表格，标题样式识别为小节，表格转 Markdown
- **结构感知分块**：按页/小节聚合、句子边界切分，chunk 携带 `page_number` / `section` 元数据入库，**回答可溯源到原文页码**
- **上传防重**：流式计算 SHA-256 文件哈希，同用户重复文件直接拦截（409）

### 混合检索与质量闭环

- **双路召回**：语义向量检索（Chroma / FAISS 可切换，失败自动降级 mock）+ BM25 关键词检索（rank-bm25），各召回 `RAG_RECALL_K` 条
- **RRF 融合 + 精排**：Reciprocal Rank Fusion 融合双路结果，可选调用 DashScope `gte-rerank-v2` 重排
- **相关性阈值过滤**：低于 `RAG_RELEVANCE_THRESHOLD` 的证据直接过滤，**无可用证据时明确拒答而非编造**
- **检索为空自动改写**：LLM 改写查询后重试一次（`RAG_QUERY_REWRITE_ENABLED`）
- **答案-证据一致性自检**：生成后做一次自检（`RAG_VERIFY_ENABLED`），不通过则追加一次严格依据证据的修正生成；SSE 事件流新增 `quality` 事件
- **强制溯源**：RAG prompt 要求回答标注来源（文档名 · 页码）

### 产品能力

- **两种对话模式**：`free`（模型直接回答）/ `rag_selected`（基于勾选文档检索回答）
- **多用户隔离**：JWT 认证（bcrypt 加密 + 访问/刷新双令牌），向量集合与 BM25 索引按用户隔离
- **管理后台**：用户/文档管理仪表盘（Dashboard / Admin）
- **自带模型配置（BYOK）**：用户可配置自己的 API Key 与模型（`UserAIConfig`）
- **SSE 流式输出**：打字机效果 + Markdown 渲染（highlight.js 代码高亮 + DOMPurify 消毒）
- **RAG 评测工具**：`tools/rag_eval.py` 基于 JSON 问答集评估检索 hit_rate / 相似度并生成报告，可加 `--answer` 同步生成答案

## 🏗️ 系统架构

```mermaid
flowchart TB
    FE["Vue 3 前端<br/>Element Plus · SSE 流式渲染"]

    subgraph be["FastAPI 后端"]
        RT["routers<br/>user · documents · chat · admin"]
        DP["document_processor<br/>PDF 分类 / OCR / DOCX / 表格→MD"]
        CK["chunk_schema<br/>结构感知分块（带页码）"]
        EMB["aliyun_embedding<br/>text-embedding-v4"]
        VS["向量存储<br/>Chroma / FAISS / mock 降级"]
        KI["keyword_index<br/>BM25（按用户隔离）"]
        RE["retrieval<br/>RRF 融合 + gte-rerank-v2 精排"]
        AI["ai_service<br/>流式生成 + 一致性自检"]
    end

    DB[("SQLite / MySQL")]
    LLM["DashScope<br/>qwen-vl-max"]

    FE -- "REST / SSE" --> RT
    RT --> DP --> CK --> EMB
    EMB --> VS
    CK --> KI
    RT --> RE
    RE --> VS & KI
    RE -- "上下文" --> AI
    AI -- "OpenAI 兼容接口" --> LLM
    be --> DB
```

## 🛠️ 技术栈

| 层 | 技术 |
| --- | --- |
| 后端 | Python 3.13、FastAPI、SQLAlchemy 2.0、Pydantic v2 + pydantic-settings |
| 认证 | JWT（python-jose）+ passlib/bcrypt，访问 + 刷新双令牌 |
| 向量存储 | ChromaDB（默认）/ FAISS / mock（自动降级），Embedding：DashScope `text-embedding-v4` |
| 关键词检索 | rank-bm25（按用户持久化索引） |
| 文档解析 | PyMuPDF、pdfplumber、python-docx、Pillow、OCR（DashScope 多模态模型） |
| 精排 | DashScope `gte-rerank-v2` |
| 前端 | Vue 3、Vite、Pinia、Vue Router、Element Plus、Vant、markdown-it/marked + highlight.js + DOMPurify |

## 📁 项目结构

```
ai-rag-chat/
├── backend/                        # FastAPI 后端
│   ├── main.py                     # 入口（CORS、自动建表、schema 迁移）
│   ├── config.py                   # Settings 集中配置（.env 覆盖）
│   ├── routers/                    # user / documents / chat / admin
│   ├── services/                   # 文档解析、分块、向量库、混合检索、AI 服务
│   ├── tools/rag_eval.py           # RAG 检索质量评测脚本
│   ├── models.py / schemas.py      # ORM 与 Pydantic 模型
│   ├── auth.py / database.py       # JWT 认证与数据库基建
│   └── Dockerfile / .env.example
├── frontend/                       # Vue 3 前端
│   ├── src/views/                  # Landing / Chat / Documents / Dashboard / Admin / Settings
│   ├── src/api/ · store/ · router/
│   └── Dockerfile
├── start.py / start.bat            # 一键启动（后端 8000 + 前端 5173）
└── README.md
```

## 🚀 快速开始

### 方式一：一键启动（Windows）

```bat
:: 双击 start.bat，或：
python start.py
```

脚本会一键完成：缺失 `backend/.env` 时自动从 `.env.example` 生成 → 创建 `.venv` 并安装后端依赖 → 安装前端 `node_modules` → 后端健康检查 → 启动后端（**8000**）与前端（**5173**）并自动打开浏览器。重复安装可用 `python start.py --skip-install` 跳过；端口被占用会提前提示。

### 方式二：手动启动

```bash
# 后端
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env            # 复制空配置模板；模型密钥在设置页填写
# 将 SECRET_KEY= 改为随机值：python -c "import secrets; print(secrets.token_urlsafe(48))"
.venv\Scripts\uvicorn main:app --host 127.0.0.1 --port 8000

# 前端
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

### 方式三：Docker

```bash
docker build -t ai-rag-backend ./backend
docker build -t ai-rag-frontend ./frontend
```

> 首次启动自动建表。注册登录后，在“设置”填写对话模型的模型 ID、兼容 API 地址和 API Key，再填写嵌入模型的模型 ID、Embeddings API 地址、API Key 和输出维度。保存后上传文档即可启用 RAG。账号模型密钥保存在本地数据库，不会写入 GitHub。

## ⚙️ 首次配置与环境变量

全新安装时 `.env.example` 中模型与 API 密钥均为空。运行 `python start.py` 会自动创建带随机 JWT 签名密钥的私有 `backend/.env`。首次启动后，在“设置”分别填写对话模型与嵌入模型。未完成配置时，系统会提示前往设置，不会向空接口发送请求。模型名称、兼容 API 地址、密钥和向量维度请以模型提供商文档为准；账号模型密钥保存在服务端数据库，不会向前端明文返回。

已有部署可继续通过私有 `backend/.env` 配置服务器默认模型。请勿将真实密钥放入 `.env.example` 或提交到 GitHub。

环境变量（参考 `backend/.env.example`）：

| 变量 | 说明 |
| --- | --- |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `DEFAULT_MODEL` | 可选服务器默认对话配置；可留空，账号也可在设置页独立配置 |
| `IMAGE_OCR_MODEL` | 扫描页/大图 OCR 用的多模态模型 |
| `DASHSCOPE_API_KEY` / `EMBEDDING_BASE_URL` / `EMBEDDING_MODEL` / `EMBEDDING_DIMENSION` | 可选服务器默认嵌入配置；可留空，账号也可在设置页独立配置 |
| `SECRET_KEY` | JWT 签名密钥，**生产环境必须修改** |
| `DATABASE_URL` | 默认 SQLite；可切换 MySQL（`mysql+aiomysql://...`） |
| `VECTOR_STORE_BACKEND` | `chroma`（默认）/ `faiss` / `mock`，失败自动降级 |
| `CHUNK_*` | 分块目标长度 / 上限 / 重叠 / 最小长度 |
| `RAG_TOP_K` / `RAG_RECALL_K` / `RAG_RELEVANCE_THRESHOLD` | 最终上下文条数 / 双路召回数 / 相关性阈值 |
| `RAG_RERANK_ENABLED` / `RERANK_MODEL` / `RERANK_BASE_URL` | 可选服务器默认精排配置；默认关闭 |
| `RAG_VERIFY_ENABLED` / `RAG_QUERY_REWRITE_ENABLED` | 答案自检 / 检索为空查询改写 |
| `RAG_OCR_MAX_PAGES` | 单文档 OCR 页数上限（控制成本） |
| `CORS_ALLOW_ORIGINS` | 生产环境允许的前端来源（`APP_ENV=prod` 时生效） |

## 🧪 RAG 质量评测

```bash
cd backend
python -m tools.rag_eval tools/rag_eval_cases.json           # 检索 hit_rate / 相似度报告
python -m tools.rag_eval tools/rag_eval_cases.json --answer  # 同时生成答案
```

评测集为 JSON 问答对，输出各问题的召回命中与相似度指标，用于调优分块与检索参数。

## 📄 许可证

[MIT](LICENSE)
