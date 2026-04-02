from typing import Any

from pydantic import BaseModel, Field


class AnalysisTaskCreate(BaseModel):
    task_name: str | None = None
    invention_title: str | None = None
    case_no: str | None = None
    tech_field: str | None = None
    application_type: str = "invention"
    analysis_depth: str = "standard"
    analysis_goal: str = "balanced"


class AnalysisTaskResponse(BaseModel):
    task_id: str
    status: str


class TaskMetadataUpdate(BaseModel):
    task_name: str | None = None
    invention_title: str | None = None
    tech_field: str | None = None


class TaskListItem(BaseModel):
    id: str
    task_name: str
    invention_title: str
    status: str
    created_at: str
    documents_count: int
    references_count: int


class ParseResult(BaseModel):
    tech_summary: str
    core_technical_content: list[str]
    technical_effects: list[str]
    body_content_segments: list[str]
    other_content_segments: list[str]
    risk_notes: list[str]


class SearchConfig(BaseModel):
    keywords: list[str] = Field(default_factory=list)
    synonyms: list[str] = Field(default_factory=list)
    effect_keywords: list[str] = Field(default_factory=list)
    search_expression: str = ""
    ipc_codes: list[str] = Field(default_factory=list)
    cpc_codes: list[str] = Field(default_factory=list)
    result_limit: int = 10


class SearchConfigResponse(SearchConfig):
    pass


class SearchResultItem(BaseModel):
    id: str
    title: str
    publication_no: str
    applicant: str
    abstract: str
    similarity_score: float
    matched_innovations: list[str]


class ReferenceCreate(BaseModel):
    search_result_id: str
    reference_level: str = "candidate"
    selection_reason: str | None = None


class AnalysisResponse(BaseModel):
    technical_field_comparison: str = ""
    technical_problem_comparison: str = ""
    technical_solution_comparison: str = ""
    innovation_feature_comparison: str = ""
    closest_prior_art: str = ""
    distinguishing_features: list[str] = Field(default_factory=list)
    technical_teaching_judgment: str = ""
    novelty_result: str
    novelty_reason: str
    novelty_rule_basis: str = ""
    inventiveness_result: str
    inventiveness_reason: str
    inventiveness_rule_basis: str = ""
    practicality_result: str
    practicality_reason: str
    practicality_rule_basis: str = ""
    overall_risk_level: str
    application_recommendation: str
    strategy_suggestion: str


class ReportResponse(BaseModel):
    report_title: str
    report_markdown: str
    excel_tsv: str = ""
    version: int


class TaskDetailResponse(BaseModel):
    id: str
    task_name: str
    invention_title: str
    tech_field: str | None = None
    status: str
    documents: list[dict[str, Any]] = Field(default_factory=list)
    parse_result: dict[str, Any] | None = None
    search_config: dict[str, Any] | None = None
    search_results: list[dict[str, Any]] = Field(default_factory=list)
    references: list[dict[str, Any]] = Field(default_factory=list)
    analysis: dict[str, Any] | None = None
    report: dict[str, Any] | None = None
