# 教师作业批改助手

一个**开箱即用、可推广**的智能作业批改 Web 产品：老师**选课程 → 选模型 → 上传/粘贴作业**，即可得到**结构化批改结果**（各维度评分 + 引用原文评语 + 改进建议），并能**批量批改一个班 + 一键生成学情分析报告**。

产品基于《提示词工程化.pdf》中已工程化的提示词资产构建，**不自部署大模型**，通过免费 API 完成批改。

## 双通道"批改大脑"（满足"可选模型"）

| 模型选项 | 通道 | 说明 |
|---|---|---|
| 灵境矩阵教师批改 Agent | `lingjing` | 调用你在百度灵境矩阵搭好的智能体，提示词与多模型路由由 agent 内部完成 |
| 智谱 GLM-4-Flash / FlashX | `zhipu` | 直连智谱开放平台（免费），用本地提示词模板拼装调用 |

**两类输出，前端自动适配**（已实测）：
- 智谱直连：返回**统一 JSON 包装** → 渲染结构化评分卡，支持**批量批改 + 学情分析报告**。**这是结构化/批量/学情的推荐通道。**
- 灵境矩阵 Agent：经 `getAnswer` API 返回 **Markdown 批改报告** → 直接渲染，适合**单篇批改**。

> **关于灵境矩阵 API 的两个实测结论（已在代码中处理）：**
> 1. **平台频控**：`getAnswer` 对高频/重复请求会返回 `status=1113 (query hit 3s dict)`。代码已加**退避重试**（`lingjing_client.py`）+**批量调用间隔**（`grader.LINGJING_BATCH_INTERVAL`）。批量批改因此会比智谱慢。
> 2. **API 绕过工作流**：经 API 调用时，平台返回的是基座模型的自由格式点评，**不经过 agent 内部工作流的四维评分与否决逻辑**（该逻辑在平台网页端正常生效）。因此结构化评分卡、批量与学情报告请走**智谱通道**；灵境矩阵通道作为"调用我的 agent"的单篇 Markdown 展示。
>
> `getAnswer` 实测仅需 `appId` + `secretKey`；`source`/`from` 视平台版本可选。

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置密钥
cp .env.example .env
#   编辑 .env，至少填入 ZHIPU_API_KEY（免费，open.bigmodel.cn 注册）
#   如用灵境矩阵 agent，再填 LINGJING_APP_ID / SECRET_KEY / SOURCE（agent 部署页「API 调用」处获取）

# 3. 启动
cd backend
uvicorn main:app --reload --port 8000

# 4. 打开浏览器
#   http://localhost:8000
```

## 功能

- **选课程**：语文作文 / 数学解答题 / 英语作文（题面参数随学科动态渲染）
- **选模型**：灵境矩阵 Agent 或直连智谱，下拉切换，无需改代码
- **多种输入**：粘贴文字，上传 `.txt / .md / .docx / .pdf`（后端抽取纯文本），或上传**图片作业**（`.jpg/.png/.webp` 等，经 GLM-4V-Flash 免费视觉模型 OCR 识别为文字）
- **结构化结果**：各维度分数条 + 引用原文评语 + 总评 + 改进建议
- **学科匹配校验**：作业传错学科时，界面提示"学科不匹配"而非乱评（由提示词内置机制保证）
- **批量批改 + 学情报告**：一个班一次跑完，自动汇总并生成五模块 Markdown 学情分析报告

## 目录结构

```
backend/
  main.py            FastAPI 入口与路由
  config.py          模型注册表、学科配置、凭据读取
  llm_client.py      LLM 适配层（智谱直连 + 分发）
  lingjing_client.py 灵境矩阵 getAnswer 封装（隔离，可单独调整）
  prompt_engine.py   提示词组装（填充 {变量}）
  grader.py          批改引擎（解析统一 JSON 包装 + 校验）
  analyzer.py        学情报告引擎（标签判定）
  doc_parser.py      文档解析 txt/docx/pdf（图片转交 vision）
  vision.py          图片读图 OCR（GLM-4V-Flash 免费视觉，复用智谱 key）
  prompts/           四套提示词模板（从 PDF 资产化）
frontend/index.html  单页前端
samples/             各科示例作业
```

## 接口

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/health` | 健康检查 + 凭据可用性 |
| GET | `/api/models` | 可选模型列表 |
| GET | `/api/subjects` | 学科及题面参数 |
| POST | `/api/parse` | 上传文档 → 纯文本 |
| POST | `/api/grade` | 单篇批改 |
| POST | `/api/grade/batch` | 批量批改 |
| POST | `/api/report` | 学情分析报告 |

## 备注

- 灵境矩阵 `getAnswer` 的请求/响应格式以你 agent「API 调用」页示例为准；若有出入，只需改 `backend/lingjing_client.py`，其余代码不动。
- 批改 `metadata.timestamp` 由服务端盖戳（模型时间不可信）。
- 智谱 GLM-4-Flash 免费；灵境矩阵免费额度约每日 500 次调用。
