"""提示词组装层：读取模板文件，把 {花括号变量} 替换为实际内容。"""
from pathlib import Path

import config

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def _load(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def build_grading_prompt(subject: str, params: dict, homework: str) -> str:
    """根据学科拼装批改提示词。

    params: 题面参数字典，键为模板里的中文变量名（不含花括号），如 {"语文_写作任务": "..."}。
    homework: 学生作业正文。
    """
    if subject not in config.SUBJECTS:
        raise ValueError(f"未知学科: {subject}")
    spec = config.SUBJECTS[subject]
    text = _load(spec["prompt"])

    # 替换题面参数
    for p in spec["params"]:
        key = p["key"]
        value = (params or {}).get(key, "") or "（未提供）"
        text = text.replace("{" + key + "}", str(value))

    # 替换学生作业正文
    text = text.replace("{" + spec["homework_var"] + "}", homework or "")
    return text


def build_analysis_prompt(class_data_json: str) -> str:
    """拼装学情分析提示词（直连通道用，含完整模板）。"""
    text = _load("analysis.txt")
    return text.replace("{学情数据}", class_data_json)


# ── 灵境矩阵 Agent 专用：精简消息 ──────────────────────────────
# Agent 内部已内置完整提示词工作流，只需把"学科 + 题面 + 作业"喂进去触发对应节点，
# 切勿叠加完整模板（会超长并命中平台敏感词词典）。

_AGENT_GRADE_TPL = {
    "chinese": "请批改这篇语文作文。\n【写作任务】{语文_写作任务}\n【阅读材料】{语文_阅读材料}\n【学生作业】\n{homework}",
    "math": "请批改这道数学题。\n【题目】{数学_题目}\n【参考答案/关键步骤】{数学_标准答案或关键步骤}\n【学生解答】\n{homework}",
    "english": "请批改这篇英语作文。\n【写作题目】{英语_写作题目}\n【写作要求】{英语_写作要求}\n【学生作文】\n{homework}",
}


def build_agent_grade_message(subject: str, params: dict, homework: str) -> str:
    """灵境矩阵 Agent 批改用的精简消息。"""
    tpl = _AGENT_GRADE_TPL[subject]
    for p in config.SUBJECTS[subject]["params"]:
        key = p["key"]
        tpl = tpl.replace("{" + key + "}", str((params or {}).get(key, "") or "（未提供）"))
    return tpl.replace("{homework}", homework or "")


def build_agent_analysis_message(class_data_json: str) -> str:
    """灵境矩阵 Agent 学情分析用的精简消息。"""
    return "请对以下全班批改结果 JSON 数组进行学情分析，生成学情分析报告：\n" + class_data_json
