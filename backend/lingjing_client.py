"""灵境矩阵 / 文心智能体平台 —— getAnswer 外部调用封装（隔离模块）。

按官方 getAnswer 真实格式实现（参见 agents.baidu.com「API 调用」页）：

  POST https://agentapi.baidu.com/assistant/getAnswer?appId=<appId>&secretKey=<secretKey>
  body = {
    "message": {"content": {"type": "text", "value": {"showText": <文本>}}},
    "source": <agent id>,
    "from":   <from 值>,
    "openId": <用户标识，可自定义>
  }
  resp = {"status": 0, "message": "succ", "data": {"content": [{"data": "<回答文本>"}]}}

对外暴露 chat(prompt) -> str，返回 agent 回答的纯文本
（即模板定义的「统一 JSON 包装」字符串），交给上层 grader 统一解析。
若平台返回结构有出入，只需改本文件，不影响其余代码。
"""
import time

import requests

import config

# 平台限流码：status=1113「query hit 3s dict」——高频/重复查询被挡，可退避重试。
RATE_LIMIT_STATUS = 1113
MAX_RETRIES = 3
BACKOFF_BASE = 5  # 秒；第 n 次重试等待 BACKOFF_BASE*n


def _require_creds() -> None:
    # API 页只给 appId + secretKey；source / from 视平台版本可选，有则附带。
    missing = [
        name
        for name, val in (
            ("LINGJING_APP_ID", config.LINGJING_APP_ID),
            ("LINGJING_SECRET_KEY", config.LINGJING_SECRET_KEY),
        )
        if not val
    ]
    if missing:
        raise RuntimeError(
            "灵境矩阵凭据缺失：" + ", ".join(missing) + "。请在 .env 中按 agent「API 调用」页填入。"
        )


def chat(prompt: str, open_id: str = "homework-assistant") -> str:
    _require_creds()
    url = config.LINGJING_BASE_URL
    params = {
        "appId": config.LINGJING_APP_ID,
        "secretKey": config.LINGJING_SECRET_KEY,
    }
    payload = {
        "message": {
            "content": {
                "type": "text",
                "value": {"showText": prompt},
            }
        },
        "openId": open_id,
    }
    # source / from 仅在配置了的时候才带上（部分平台版本不需要）
    if config.LINGJING_SOURCE:
        payload["source"] = config.LINGJING_SOURCE
    if config.LINGJING_FROM:
        payload["from"] = config.LINGJING_FROM

    last_status, last_msg = None, None
    for attempt in range(MAX_RETRIES + 1):
        resp = requests.post(
            url,
            params=params,
            json=payload,
            timeout=config.REQUEST_TIMEOUT,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()

        # 成功
        if data.get("status") == 0 and data.get("message") == "succ":
            return _extract_text(data)

        last_status, last_msg = data.get("status"), data.get("message")

        # 限流：退避后重试
        is_rate = last_status == RATE_LIMIT_STATUS or "dict" in str(last_msg or "")
        if is_rate and attempt < MAX_RETRIES:
            time.sleep(BACKOFF_BASE * (attempt + 1))
            continue

        # 限流且已重试到上限 → 给出清晰可操作的提示
        if is_rate:
            raise RuntimeError(
                f"灵境矩阵触发平台限流（status={last_status}: {last_msg}）。"
                "该接口对高频/重复请求有频控，已退避重试多次仍被拦截；"
                "请降低请求频率、避免短时间内重复提交相同内容，或稍后再试。"
            )

        # 其他错误：直接报清晰原因
        raise RuntimeError(
            f"灵境矩阵返回错误：status={last_status} message={last_msg}"
        )

    raise RuntimeError(
        f"灵境矩阵调用失败：status={last_status} message={last_msg}"
    )


def _extract_text(data: dict) -> str:
    """从 data.content[*].data 拼接回答文本。"""
    content = (data.get("data") or {}).get("content") or []
    parts = []
    for item in content:
        if isinstance(item, dict):
            piece = item.get("data")
            if isinstance(piece, str):
                parts.append(piece)
            elif piece is not None:
                # 兜底：content 项里可能直接是结构化对象
                parts.append(str(piece))
    text = "".join(parts).strip()
    if not text:
        raise RuntimeError("灵境矩阵返回内容为空（data.content 无可用文本）")
    return text
