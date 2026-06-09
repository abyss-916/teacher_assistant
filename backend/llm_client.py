"""LLM 适配层：统一入口 complete(model_id, prompt) -> str，按 provider 分发。

- zhipu   ：直连智谱开放平台，OpenAI 兼容 /chat/completions。
- lingjing：转交 lingjing_client（灵境矩阵 getAnswer）。
"""
import requests

import config
import lingjing_client


def complete(model_id: str, prompt: str) -> str:
    spec = config.get_model(model_id)
    provider = spec["provider"]
    if provider == "zhipu":
        return _zhipu_chat(spec["model"], prompt)
    if provider == "lingjing":
        return lingjing_client.chat(prompt)
    raise ValueError(f"未知 provider: {provider}")


def _zhipu_chat(model: str, prompt: str) -> str:
    if not config.ZHIPU_API_KEY:
        raise RuntimeError("缺少 ZHIPU_API_KEY，请在 .env 中填入智谱开放平台密钥。")
    url = f"{config.ZHIPU_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {config.ZHIPU_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,  # 批改要稳定、可复现
    }
    resp = requests.post(url, headers=headers, json=body, timeout=config.REQUEST_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]
