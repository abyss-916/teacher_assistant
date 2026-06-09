"""读图（OCR）层：图片 → 文字。

用智谱 GLM-4V-Flash（免费视觉模型，复用 ZHIPU_API_KEY，不自部署）识别图片中的
作业文字。识别结果回到现有批改流程，与文档/粘贴文字共用同一套链路。
"""
import base64

import requests

import config

VISION_MODEL = "glm-4v-flash"  # 智谱免费视觉模型

_OCR_PROMPT = (
    "请识别并输出这张图片中的全部文字内容（这是学生作业）。"
    "要求：保持原始的换行与分段；只输出文字本身，"
    "不要添加任何说明、标题、解释或评论；不要批改，不要打分。"
)

_MIME = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "bmp": "image/bmp",
}


def is_image(filename: str) -> bool:
    name = (filename or "").lower()
    return any(name.endswith("." + ext) for ext in _MIME)


def _mime_of(filename: str) -> str:
    ext = (filename or "").lower().rsplit(".", 1)[-1]
    return _MIME.get(ext, "image/jpeg")


def image_to_text(filename: str, raw: bytes) -> str:
    if not config.ZHIPU_API_KEY:
        raise RuntimeError("读图需要 ZHIPU_API_KEY（GLM-4V-Flash 免费），请在 .env 中填入。")
    b64 = base64.b64encode(raw).decode("ascii")
    data_url = f"data:{_mime_of(filename)};base64,{b64}"

    url = f"{config.ZHIPU_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {config.ZHIPU_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": VISION_MODEL,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": _OCR_PROMPT},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        ],
        "temperature": 0.1,
    }
    resp = requests.post(url, headers=headers, json=body, timeout=config.REQUEST_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    return (data["choices"][0]["message"]["content"] or "").strip()
