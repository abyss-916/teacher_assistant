"""全局配置：环境变量读取 + 可选模型注册表。

设计要点：
- 模型注册表是前端"选模型"下拉的唯一数据源（满足任务③：调用方可选模型）。
- 两类 provider：
    * lingjing —— 灵境矩阵教师批改 Agent（内置工作流、内部自动选基座模型）
    * zhipu    —— 直连智谱 GLM-4-Flash（免费），用本地提示词模板拼装
- 凭据全部走环境变量 / .env，绝不硬编码进代码。
"""
import os
from pathlib import Path

# 轻量加载 .env（无需额外依赖）：若装了 python-dotenv 则用它，否则手动解析
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR.parent / ".env"


def _load_env() -> None:
    try:
        from dotenv import load_dotenv  # type: ignore
        load_dotenv(ENV_PATH)
        return
    except Exception:
        pass
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_env()


# ── 智谱（直连，OpenAI 兼容协议）──────────────────────────────
ZHIPU_API_KEY = os.environ.get("ZHIPU_API_KEY", "")
ZHIPU_BASE_URL = os.environ.get(
    "ZHIPU_BASE_URL", "https://open.bigmodel.cn/api/paas/v4"
)

# ── 灵境矩阵 / 文心智能体平台（getAnswer 外部调用）──────────────
# 这三项在 agent 部署页「API 调用」处获取，对照填入 .env 即可。
LINGJING_APP_ID = os.environ.get("LINGJING_APP_ID", "")
LINGJING_SECRET_KEY = os.environ.get("LINGJING_SECRET_KEY", "")
LINGJING_SOURCE = os.environ.get("LINGJING_SOURCE", "")
LINGJING_FROM = os.environ.get("LINGJING_FROM", "")
LINGJING_BASE_URL = os.environ.get(
    "LINGJING_BASE_URL", "https://agentapi.baidu.com/assistant/getAnswer"
)

REQUEST_TIMEOUT = int(os.environ.get("REQUEST_TIMEOUT", "120"))


# ── 可选模型注册表（前端下拉数据源）────────────────────────────
MODELS = [
    {
        "id": "lingjing-agent",
        "label": "灵境矩阵教师批改 Agent（单篇·Markdown 报告）",
        "provider": "lingjing",
        "desc": "调用你的灵境矩阵 Agent，返回 Markdown 批改报告。注意：getAnswer API 通道有频控(status 1113)、且不经平台工作流的结构化/否决逻辑，适合单篇批改；需要结构化评分卡、批量批改或学情报告，请用智谱通道。",
    },
    {
        "id": "glm-4-flash",
        "label": "智谱 GLM-4-Flash（直连·永久免费）",
        "provider": "zhipu",
        "model": "glm-4-flash",
        "desc": "用本地《提示词工程化》模板直接拼装并调用，永久免费、可即时验证。",
    },
]

MODEL_BY_ID = {m["id"]: m for m in MODELS}


def get_model(model_id: str) -> dict:
    if model_id not in MODEL_BY_ID:
        raise ValueError(f"未知模型: {model_id}")
    return MODEL_BY_ID[model_id]


# 学科 → 提示词模板文件 + 该学科必备的评分维度（用于本地预校验）
SUBJECTS = {
    "chinese": {
        "label": "语文作文",
        "prompt": "chinese.txt",
        "dimensions": [
            "content_understanding",
            "reality_connection",
            "language_expression",
            "formatting_accuracy",
        ],
        # 该学科批改时需要填充的题面参数（前端表单据此渲染）
        "params": [
            {"key": "语文_阅读材料", "label": "阅读材料", "required": False},
            {"key": "语文_写作任务", "label": "写作任务/题目", "required": True},
        ],
        "homework_var": "学生作业",
    },
    "math": {
        "label": "数学解答题",
        "prompt": "math.txt",
        "dimensions": [
            "logic_and_steps",
            "calculation_accuracy",
            "expression_standard",
        ],
        "params": [
            {"key": "数学_题目", "label": "题目", "required": True},
            {"key": "数学_标准答案或关键步骤", "label": "标准答案/关键步骤", "required": False},
        ],
        "homework_var": "学生解答内容",
    },
    "english": {
        "label": "英语作文",
        "prompt": "english.txt",
        "dimensions": [
            "content_completion",
            "language_accuracy",
            "vocabulary_structure",
            "coherence_organization",
        ],
        "params": [
            {"key": "英语_写作题目", "label": "写作题目", "required": True},
            {"key": "英语_写作要求", "label": "写作要求", "required": False},
        ],
        "homework_var": "学生作文内容",
    },
}
