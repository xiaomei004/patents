from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.db_models import AnalysisTaskDB, ReferencePatentDB, SearchResultDB, SourceDocumentDB
from app.models.schemas import AnalysisTaskCreate


def list_tasks(db: Session) -> list[dict]:
    tasks = db.execute(select(AnalysisTaskDB).order_by(AnalysisTaskDB.created_at.desc())).scalars().all()
    return [
        {
            "id": task.id,
            "task_name": task.task_name,
            "invention_title": task.invention_title,
            "status": task.status,
            "created_at": task.created_at.isoformat() if task.created_at else "",
            "documents_count": len(task.documents),
            "references_count": len(task.references),
        }
        for task in tasks
    ]


def create_task(db: Session, payload: AnalysisTaskCreate) -> dict:
    task_id = f"task_{uuid4().hex[:8]}"
    default_title = payload.invention_title or "待识别发明名称"
    default_task_name = payload.task_name or f"{default_title}-分析任务"
    task = AnalysisTaskDB(
        id=task_id,
        task_name=default_task_name,
        invention_title=default_title,
        case_no=payload.case_no,
        tech_field=payload.tech_field,
        application_type=payload.application_type,
        analysis_depth=payload.analysis_depth,
        analysis_goal=payload.analysis_goal,
        status="draft",
        created_at=datetime.utcnow(),
    )
    db.add(task)
    db.commit()
    return {
        "id": task_id,
        "status": "draft",
    }


def get_task(db: Session, task_id: str) -> dict | None:
    task = db.get(AnalysisTaskDB, task_id)
    if not task:
        return None

    return {
        "id": task.id,
        "task_name": task.task_name,
        "invention_title": task.invention_title,
        "tech_field": task.tech_field,
        "status": task.status,
        "documents": [
            {
                "id": doc.id,
                "document_role": doc.document_role,
                "file_name": doc.file_name,
                "file_type": doc.file_type,
                "raw_text": doc.raw_text,
            }
            for doc in task.documents
        ],
        "parse_result": task.parse_result,
        "search_config": task.search_config,
        "search_results": [
            {
                "id": item.id,
                "title": item.title,
                "publication_no": item.publication_no,
                "applicant": item.applicant,
                "abstract": item.abstract,
                "similarity_score": item.similarity_score,
                "matched_innovations": item.matched_innovations,
            }
            for item in task.search_results
        ],
        "references": [
            {
                "search_result_id": item.search_result_id,
                "reference_level": item.reference_level,
                "selection_reason": item.selection_reason,
            }
            for item in task.references
        ],
        "analysis": task.analysis,
        "report": task.report,
    }


def add_document(
    db: Session,
    task_id: str,
    file_name: str,
    raw_text: str,
    file_type: str,
    document_role: str = "source",
) -> dict:
    document = SourceDocumentDB(
        id=f"doc_{uuid4().hex[:8]}",
        task_id=task_id,
        document_role=document_role,
        file_name=file_name,
        file_type=file_type,
        raw_text=raw_text,
    )
    db.add(document)
    db.commit()
    return {"id": document.id, "file_name": document.file_name, "document_role": document.document_role}


def update_task_metadata(
    db: Session,
    task_id: str,
    *,
    task_name: str | None = None,
    invention_title: str | None = None,
    tech_field: str | None = None,
) -> None:
    task = db.get(AnalysisTaskDB, task_id)
    if not task:
        return
    if invention_title:
        task.invention_title = invention_title
    if task_name:
        task.task_name = task_name
    if tech_field:
        task.tech_field = tech_field
    db.commit()


def save_parse_result(db: Session, task_id: str, parse_result: dict) -> None:
    task = db.get(AnalysisTaskDB, task_id)
    task.parse_result = parse_result
    task.status = "parsed"
    db.commit()


def save_search_config(db: Session, task_id: str, config: dict) -> dict:
    task = db.get(AnalysisTaskDB, task_id)
    task.search_config = config
    task.status = "keywords_ready"
    db.commit()
    return config


def save_search_results(db: Session, task_id: str, results: list[dict]) -> None:
    db.execute(delete(SearchResultDB).where(SearchResultDB.task_id == task_id))
    for item in results:
        db.add(
            SearchResultDB(
                id=item["id"],
                task_id=task_id,
                title=item["title"],
                publication_no=item["publication_no"],
                applicant=item["applicant"],
                abstract=item["abstract"],
                similarity_score=item["similarity_score"],
                matched_innovations=item["matched_innovations"],
            )
        )
    task = db.get(AnalysisTaskDB, task_id)
    task.status = "searching"
    db.commit()


def add_reference(db: Session, task_id: str, reference: dict) -> None:
    existing = db.execute(
        select(ReferencePatentDB).where(
            ReferencePatentDB.task_id == task_id,
            ReferencePatentDB.search_result_id == reference["search_result_id"],
        )
    ).scalar_one_or_none()
    if not existing:
        db.add(
            ReferencePatentDB(
                task_id=task_id,
                search_result_id=reference["search_result_id"],
                reference_level=reference["reference_level"],
                selection_reason=reference.get("selection_reason"),
            )
        )
    else:
        existing.reference_level = reference["reference_level"]
        existing.selection_reason = reference.get("selection_reason")
    task = db.get(AnalysisTaskDB, task_id)
    task.status = "references_selected"
    db.commit()


def remove_reference(db: Session, task_id: str, search_result_id: str) -> None:
    existing = db.execute(
        select(ReferencePatentDB).where(
            ReferencePatentDB.task_id == task_id,
            ReferencePatentDB.search_result_id == search_result_id,
        )
    ).scalar_one_or_none()
    if existing:
        db.delete(existing)
        db.commit()


def save_analysis(db: Session, task_id: str, analysis: dict) -> None:
    task = db.get(AnalysisTaskDB, task_id)
    task.analysis = analysis
    task.status = "analyzed"
    db.commit()


def save_report(db: Session, task_id: str, report: dict) -> None:
    task = db.get(AnalysisTaskDB, task_id)
    task.report = report
    task.status = "report_generated"
    db.commit()
