from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.schemas import (
    AnalysisResponse,
    AnalysisTaskCreate,
    AnalysisTaskResponse,
    ParseResult,
    ReferenceCreate,
    ReportResponse,
    SearchConfig,
    SearchConfigResponse,
    SearchResultItem,
    TaskDetailResponse,
    TaskListItem,
    TaskMetadataUpdate,
)
from app.services import document_parser, pipeline, report_exporter, store


router = APIRouter()
ALLOWED_DOCUMENT_ROLES = {"source", "semantic_result", "comparison"}


@router.post("/module1/tasks", response_model=AnalysisTaskResponse)
def create_task(payload: AnalysisTaskCreate, db: Session = Depends(get_db)) -> AnalysisTaskResponse:
    task = store.create_task(db, payload)
    return AnalysisTaskResponse(task_id=task["id"], status=task["status"])


@router.get("/module1/tasks", response_model=list[TaskListItem])
def list_tasks(db: Session = Depends(get_db)) -> list[TaskListItem]:
    tasks = store.list_tasks(db)
    return [TaskListItem(**item) for item in tasks]


@router.get("/module1/tasks/{task_id}", response_model=TaskDetailResponse)
def get_task(task_id: str, db: Session = Depends(get_db)) -> TaskDetailResponse:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskDetailResponse(**task)


@router.put("/module1/tasks/{task_id}/metadata", response_model=TaskDetailResponse)
def update_task_metadata(
    task_id: str, payload: TaskMetadataUpdate, db: Session = Depends(get_db)
) -> TaskDetailResponse:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    store.update_task_metadata(
        db,
        task_id,
        task_name=payload.task_name.strip() if payload.task_name else None,
        invention_title=payload.invention_title.strip() if payload.invention_title else None,
        tech_field=payload.tech_field.strip() if payload.tech_field else None,
    )
    updated_task = store.get_task(db, task_id)
    if not updated_task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskDetailResponse(**updated_task)


@router.post("/module1/tasks/{task_id}/documents")
async def upload_document(
    task_id: str,
    file: UploadFile = File(...),
    document_role: str = Form("source"),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if document_role not in ALLOWED_DOCUMENT_ROLES:
        raise HTTPException(status_code=400, detail="Invalid document role")

    content = await file.read()
    try:
        text, file_type = document_parser.extract_document_text(file.filename, content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"文档解析失败: {exc}") from exc

    document = store.add_document(db, task_id, file.filename, text, file_type, document_role=document_role)
    return {"document_id": document["id"], "parse_status": "success"}


@router.post("/module1/tasks/{task_id}/documents/batch")
async def upload_documents_batch(
    task_id: str,
    files: list[UploadFile] = File(...),
    document_role: str = Form("semantic_result"),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if document_role not in ALLOWED_DOCUMENT_ROLES:
        raise HTTPException(status_code=400, detail="Invalid document role")

    uploaded: list[dict[str, str]] = []
    for file in files:
        content = await file.read()
        try:
            text, file_type = document_parser.extract_document_text(file.filename, content)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"文档解析失败: {exc}") from exc
        document = store.add_document(
            db,
            task_id,
            file.filename,
            text,
            file_type,
            document_role=document_role,
        )
        uploaded.append(
            {
                "document_id": document["id"],
                "file_name": file.filename,
                "document_role": document_role,
            }
        )

    return {"count": len(uploaded), "documents": uploaded}


@router.post("/module1/tasks/{task_id}/parse", response_model=ParseResult)
def parse_task(task_id: str, db: Session = Depends(get_db)) -> ParseResult:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    source_docs = [doc for doc in task.get("documents", []) if doc.get("document_role", "source") == "source"]
    if not source_docs:
        raise HTTPException(status_code=400, detail="Source document required first")
    result = pipeline.parse_technical_solution(task)
    store.save_parse_result(db, task_id, result)
    return ParseResult(**result)


@router.post("/module1/tasks/{task_id}/search-config/generate", response_model=SearchConfigResponse)
def generate_search_config(task_id: str, db: Session = Depends(get_db)) -> SearchConfigResponse:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if not task.get("parse_result"):
        raise HTTPException(status_code=400, detail="Parse result required first")
    semantic_docs = [doc for doc in task.get("documents", []) if doc.get("document_role") == "semantic_result"]
    if not semantic_docs:
        raise HTTPException(status_code=400, detail="Semantic search result documents required first")
    config = pipeline.generate_search_config(task)
    store.save_search_config(db, task_id, config)
    return SearchConfigResponse(**config)


@router.put("/module1/tasks/{task_id}/search-config", response_model=SearchConfigResponse)
def update_search_config(
    task_id: str, payload: SearchConfig, db: Session = Depends(get_db)
) -> SearchConfigResponse:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    config = store.save_search_config(db, task_id, payload.model_dump())
    return SearchConfigResponse(**config)


@router.post("/module1/tasks/{task_id}/search", response_model=list[SearchResultItem])
def run_search(task_id: str, db: Session = Depends(get_db)) -> list[SearchResultItem]:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    config = task.get("search_config")
    if not config:
        raise HTTPException(status_code=400, detail="Search config required first")
    results = pipeline.run_patent_search(task)
    store.save_search_results(db, task_id, results)
    return [SearchResultItem(**item) for item in results]


@router.post("/module1/tasks/{task_id}/references")
def add_reference(
    task_id: str, payload: ReferenceCreate, db: Session = Depends(get_db)
) -> dict[str, str]:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    store.add_reference(db, task_id, payload.model_dump())
    return {"status": "saved"}


@router.delete("/module1/tasks/{task_id}/references/{search_result_id}")
def delete_reference(
    task_id: str, search_result_id: str, db: Session = Depends(get_db)
) -> dict[str, str]:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    store.remove_reference(db, task_id, search_result_id)
    return {"status": "deleted"}


@router.post("/module1/tasks/{task_id}/analyze", response_model=AnalysisResponse)
def analyze_task(task_id: str, db: Session = Depends(get_db)) -> AnalysisResponse:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    comparison_docs = [doc for doc in task.get("documents", []) if doc.get("document_role") == "comparison"]
    if not comparison_docs:
        raise HTTPException(status_code=400, detail="At least one comparison document is required")
    analysis = pipeline.analyze_patentability(task)
    store.save_analysis(db, task_id, analysis)
    return AnalysisResponse(**analysis)


@router.post("/module1/tasks/{task_id}/report/generate", response_model=ReportResponse)
def generate_report(task_id: str, db: Session = Depends(get_db)) -> ReportResponse:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if not task.get("analysis"):
        raise HTTPException(status_code=400, detail="Analysis required first")
    report = pipeline.generate_report(task)
    store.save_report(db, task_id, report)
    return ReportResponse(**report)


@router.get("/module1/tasks/{task_id}/report/export")
def export_report(
    task_id: str,
    format: str = Query(default="md", pattern="^(md|txt|docx|pdf)$"),
    db: Session = Depends(get_db),
) -> Response:
    task = store.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    report = task.get("report")
    if not report:
        raise HTTPException(status_code=400, detail="Report required first")

    content, media_type, extension = report_exporter.export_report_content(
        report["report_markdown"], format
    )
    filename = f"{task['invention_title']}-专利性分析报告.{extension}"

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
