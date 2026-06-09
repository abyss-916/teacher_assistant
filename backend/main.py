"""教师作业批改助手 —— FastAPI 后端入口。

接口：
  GET  /api/health         健康检查 + 凭据可用性
  GET  /api/models         可选模型列表（前端"选模型"下拉）
  GET  /api/subjects       学科及其题面参数（前端"选课程"+表单）
  POST /api/parse          上传文档 → 纯文本
  POST /api/grade          单篇批改
  POST /api/grade/batch    批量批改
  POST /api/report         学情分析报告
前端静态页：GET /  →  ../frontend/index.html
"""
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

import analyzer
import config
import doc_parser
import grader

app = FastAPI(title="教师作业批改助手", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


# ── 数据模型 ──────────────────────────────────────────────
class GradeRequest(BaseModel):
    model_id: str
    subject: str
    params: dict = {}
    homework: str


class HomeworkItem(BaseModel):
    name: Optional[str] = ""
    content: str


class BatchRequest(BaseModel):
    model_id: str
    subject: str
    params: dict = {}
    homeworks: List[HomeworkItem]


class ReportRequest(BaseModel):
    model_id: str
    class_data: List[dict]


# ── 路由 ──────────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "zhipu_key": bool(config.ZHIPU_API_KEY),
        "lingjing_ready": bool(config.LINGJING_APP_ID and config.LINGJING_SECRET_KEY),
    }


@app.get("/api/models")
def list_models():
    return {"models": config.MODELS}


@app.get("/api/subjects")
def list_subjects():
    return {
        "subjects": [
            {
                "id": sid,
                "label": spec["label"],
                "params": spec["params"],
                "homework_var": spec["homework_var"],
            }
            for sid, spec in config.SUBJECTS.items()
        ]
    }


@app.post("/api/parse")
async def parse_doc(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        text = doc_parser.parse(file.filename, raw)
        return {"ok": True, "filename": file.filename, "text": text}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/api/grade")
def grade(req: GradeRequest):
    return grader.grade_one(req.model_id, req.subject, req.params, req.homework)


@app.post("/api/grade/batch")
def grade_batch(req: BatchRequest):
    homeworks = [h.dict() for h in req.homeworks]
    results = grader.grade_batch(req.model_id, req.subject, req.params, homeworks)
    class_data = grader.collect_class_data(results)
    return {"results": results, "class_data": class_data}


@app.post("/api/report")
def report(req: ReportRequest):
    return analyzer.analyze(req.model_id, req.class_data)


@app.get("/")
def index():
    return FileResponse(FRONTEND)
