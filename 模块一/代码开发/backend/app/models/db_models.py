from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class AnalysisTaskDB(Base):
    __tablename__ = "analysis_tasks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    invention_title: Mapped[str] = mapped_column(String(255), nullable=False)
    case_no: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tech_field: Mapped[str | None] = mapped_column(String(255), nullable=True)
    application_type: Mapped[str] = mapped_column(String(32), nullable=False, default="invention")
    analysis_depth: Mapped[str] = mapped_column(String(32), nullable=False, default="standard")
    analysis_goal: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    parse_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    search_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    report: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    documents: Mapped[list["SourceDocumentDB"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    search_results: Mapped[list["SearchResultDB"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    references: Mapped[list["ReferencePatentDB"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class SourceDocumentDB(Base):
    __tablename__ = "source_documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("analysis_tasks.id"), nullable=False, index=True)
    document_role: Mapped[str] = mapped_column(String(32), nullable=False, default="source")
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)

    task: Mapped[AnalysisTaskDB] = relationship(back_populates="documents")


class SearchResultDB(Base):
    __tablename__ = "search_results"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("analysis_tasks.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    publication_no: Mapped[str] = mapped_column(String(64), nullable=False)
    applicant: Mapped[str] = mapped_column(String(255), nullable=False)
    abstract: Mapped[str] = mapped_column(Text, nullable=False)
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    matched_innovations: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    task: Mapped[AnalysisTaskDB] = relationship(back_populates="search_results")


class ReferencePatentDB(Base):
    __tablename__ = "reference_patents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("analysis_tasks.id"), nullable=False, index=True)
    search_result_id: Mapped[str] = mapped_column(String(32), nullable=False)
    reference_level: Mapped[str] = mapped_column(String(32), nullable=False)
    selection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    task: Mapped[AnalysisTaskDB] = relationship(back_populates="references")
