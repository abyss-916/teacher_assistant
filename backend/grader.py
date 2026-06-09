"""批改引擎：组装提示词 → 调模型 → 解析「统一 JSON 包装」→ 校验。

输出严格遵循《提示词工程化》2.1 规范：
{ success, error_message, data, metadata:{subject, timestamp} }
"""
import json
import re
import time
from datetime import datetime, timezone

import config
import llm_client
import prompt_engine

# 灵境矩阵接口有频控，批量批改时在调用之间留间隔，规避 status=1113。
LINGJING_BATCH_INTERVAL = 4  # 秒


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_json(text: str) -> dict:
    """从模型输出里抽出 JSON 对象，兼容 ```json 代码块包裹的情况。"""
    if not text:
        raise ValueError("模型返回为空")
    t = text.strip()
    # 去掉 ```json ... ``` 围栏
    fence = re.search(r"```(?:json)?\s*(.+?)```", t, re.DOTALL)
    if fence:
        t = fence.group(1).strip()
    # 截取首个 { 到末个 }
    start, end = t.find("{"), t.rfind("}")
    if start != -1 and end != -1 and end > start:
        t = t[start : end + 1]
    return json.loads(t)


def _wrap_error(subject: str, message: str) -> dict:
    return {
        "success": False,
        "error_message": message,
        "data": {},
        "metadata": {"subject": subject, "timestamp": _now_iso()},
    }


def grade_one(model_id: str, subject: str, params: dict, homework: str) -> dict:
    """批改单篇。无论成败都返回统一包装结构，绝不抛裸异常给上层。"""
    if subject not in config.SUBJECTS:
        return _wrap_error(subject, f"错误：不支持的学科 {subject}")
    if not (homework or "").strip():
        return _wrap_error(subject, "错误：作业内容为空")

    # 按通道分流：灵境矩阵 Agent 已内置提示词 → 只发精简消息；
    # 直连模型无内置提示词 → 发完整模板。
    provider = config.get_model(model_id)["provider"]
    if provider == "lingjing":
        prompt = prompt_engine.build_agent_grade_message(subject, params, homework)
    else:
        prompt = prompt_engine.build_grading_prompt(subject, params, homework)

    try:
        raw = llm_client.complete(model_id, prompt)
    except Exception as e:  # 网络/鉴权/额度等
        return _wrap_error(subject, f"模型调用失败：{e}")

    try:
        result = _extract_json(raw)
    except Exception:
        # 通道返回的不是 JSON（如灵境矩阵 Agent 直接输出 Markdown 批改报告）。
        # 不视为错误，按 Markdown 形态返回，前端直接渲染。
        return {
            "success": True,
            "format": "markdown",
            "markdown": raw.strip(),
            "error_message": None,
            "data": {},
            "metadata": {"subject": subject, "timestamp": _now_iso()},
        }

    # 规范化 metadata：subject 以学科为准，timestamp 由服务端盖戳（模型时间不可信）
    meta = result.get("metadata") or {}
    meta["subject"] = subject
    meta["timestamp"] = _now_iso()
    result["metadata"] = meta
    result.setdefault("success", True)
    result.setdefault("error_message", None)
    result.setdefault("data", {})
    result["format"] = "structured"
    return result


def grade_batch(model_id: str, subject: str, params: dict, homeworks: list) -> list:
    """批量批改。homeworks: [{"name":..,"content":..}, ...]，按序返回结果列表。"""
    is_lingjing = config.get_model(model_id)["provider"] == "lingjing"
    results = []
    for idx, item in enumerate(homeworks):
        content = item.get("content", "") if isinstance(item, dict) else str(item)
        # 灵境矩阵频控：相邻调用之间留间隔（首条不等待）
        if is_lingjing and idx > 0:
            time.sleep(LINGJING_BATCH_INTERVAL)
        res = grade_one(model_id, subject, params, content)
        # 若作业本身带文件名/标识，补到结果上，方便前端对应
        if isinstance(item, dict) and item.get("name"):
            res.setdefault("data", {})
            res["_source_name"] = item["name"]
        results.append(res)
    return results


def collect_class_data(results: list) -> list:
    """从一批批改结果中抽取成功项的 data 对象，组成学情分析所需的 JSON 数组。"""
    return [r["data"] for r in results if r.get("success") and r.get("data")]
