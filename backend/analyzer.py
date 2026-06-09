"""学情分析引擎：聚合全班 data 数组 → 学情模板 → Markdown 报告。

输出遵循《提示词工程化》2.3：纯 Markdown，首行标签标识成败：
  <!-- BATCH_ASSIST_SUCCESS -->   成功
  <!-- BATCH_ASSIST_ERROR: ... -->  数据无效
"""
import json
import re

import config
import llm_client
import prompt_engine

SUCCESS_TAG = "<!-- BATCH_ASSIST_SUCCESS -->"
ERROR_TAG = "<!-- BATCH_ASSIST_ERROR"


def analyze(model_id: str, class_data: list) -> dict:
    """class_data: 各篇批改结果的 data 对象列表。返回 {ok, report, error}。"""
    if not class_data:
        return {
            "ok": False,
            "report": "",
            "error": "无结构化批改数据，无法生成学情报告。学情报告需要结构化评分（请用「智谱 GLM-4-Flash」通道批量批改）；灵境矩阵 Agent 当前输出 Markdown，不参与聚合。",
        }

    data_json = json.dumps(class_data, ensure_ascii=False, indent=2)
    provider = config.get_model(model_id)["provider"]
    if provider == "lingjing":
        prompt = prompt_engine.build_agent_analysis_message(data_json)
    else:
        prompt = prompt_engine.build_analysis_prompt(data_json)

    try:
        raw = llm_client.complete(model_id, prompt)
    except Exception as e:
        return {"ok": False, "report": "", "error": f"模型调用失败：{e}"}

    text = (raw or "").strip()
    # 去掉模型可能套上的 ```markdown ... ``` 代码围栏
    fence = re.match(r"^```(?:markdown)?\s*\n(.+?)\n```$", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    first_line = text.splitlines()[0].strip() if text else ""

    if first_line.startswith(ERROR_TAG):
        return {"ok": False, "report": text, "error": "数据校验未通过：" + first_line}

    if SUCCESS_TAG in text:
        # 去掉首行标签后返回正文，便于前端直接渲染
        body = text.replace(SUCCESS_TAG, "", 1).strip()
        return {"ok": True, "report": body, "error": None}

    # 无标签：容错，直接当作正文返回但提示
    return {"ok": True, "report": text, "error": None}
