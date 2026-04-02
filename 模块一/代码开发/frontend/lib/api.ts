const API_BASE = "http://localhost:8000/api/module1";

async function readErrorMessage(response: Response, fallback: string): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    try {
      const text = await response.text();
      if (text.trim()) return text;
    } catch {
      // ignore
    }
  }
  return fallback;
}

function toStringValue(value: unknown, fallback = ""): string {
  if (typeof value === "string") return value;
  if (value == null) return fallback;
  return String(value);
}

function toStringArray(value: unknown): string[] {
  if (Array.isArray(value)) {
    return value.map((item) => toStringValue(item).trim()).filter(Boolean);
  }
  if (typeof value === "string") {
    return value
      .split(/\r?\n|[，、；;,]/)
      .map((item) => item.trim())
      .filter(Boolean);
  }
  return [];
}

export type TaskListItem = {
  id: string;
  task_name: string;
  invention_title: string;
  status: string;
  created_at: string;
  documents_count: number;
  references_count: number;
};

export type TaskDetail = {
  id: string;
  task_name: string;
  invention_title: string;
  tech_field?: string;
  status: string;
  documents?: Array<{
    id: string;
    document_role?: string;
    file_name: string;
    file_type?: string;
    raw_text?: string;
  }>;
  parse_result?: {
    tech_summary: string;
    core_technical_content: string[];
    technical_effects: string[];
    body_content_segments: string[];
    other_content_segments: string[];
    risk_notes: string[];
  } | null;
  search_config?: {
    keywords: string[];
    synonyms: string[];
    effect_keywords: string[];
    search_expression: string;
    ipc_codes: string[];
    cpc_codes: string[];
    result_limit: number;
  } | null;
  search_results?: Array<{
    id: string;
    title: string;
    publication_no: string;
    applicant: string;
    abstract: string;
    similarity_score: number;
    matched_innovations: string[];
  }>;
  references?: Array<{
    search_result_id: string;
    reference_level: string;
    selection_reason?: string;
  }>;
  analysis?: {
    technical_field_comparison: string;
    technical_problem_comparison: string;
    technical_solution_comparison: string;
    innovation_feature_comparison: string;
    closest_prior_art: string;
    distinguishing_features: string[];
    technical_teaching_judgment: string;
    novelty_result: string;
    novelty_reason: string;
    novelty_rule_basis: string;
    inventiveness_result: string;
    inventiveness_reason: string;
    inventiveness_rule_basis: string;
    practicality_result: string;
    practicality_reason: string;
    practicality_rule_basis: string;
    overall_risk_level: string;
    application_recommendation: string;
    strategy_suggestion: string;
  } | null;
  report?: {
    report_title: string;
    report_markdown: string;
    excel_tsv: string;
    version: number;
  } | null;
};

function normalizeTaskDetail(raw: any): TaskDetail {
  const parseResult = raw?.parse_result
    ? {
        tech_summary: toStringValue(raw.parse_result.tech_summary),
        core_technical_content: toStringArray(
          raw.parse_result.core_technical_content ??
            raw.parse_result.technical_features ??
            raw.parse_result.core_innovations,
        ),
        technical_effects: toStringArray(raw.parse_result.technical_effects),
        body_content_segments: toStringArray(raw.parse_result.body_content_segments),
        other_content_segments: toStringArray(raw.parse_result.other_content_segments),
        risk_notes: toStringArray(raw.parse_result.risk_notes),
      }
    : null;

  const searchConfig = raw?.search_config
    ? {
        keywords: toStringArray(raw.search_config.keywords),
        synonyms: toStringArray(raw.search_config.synonyms),
        effect_keywords: toStringArray(raw.search_config.effect_keywords),
        search_expression: toStringValue(raw.search_config.search_expression),
        ipc_codes: toStringArray(raw.search_config.ipc_codes),
        cpc_codes: toStringArray(raw.search_config.cpc_codes),
        result_limit: Number(raw.search_config.result_limit ?? 10) || 10,
      }
    : null;

  return {
    id: toStringValue(raw?.id),
    task_name: toStringValue(raw?.task_name),
    invention_title: toStringValue(raw?.invention_title),
    tech_field: toStringValue(raw?.tech_field),
    status: toStringValue(raw?.status),
    documents: Array.isArray(raw?.documents)
      ? raw.documents.map((doc: any) => ({
          id: toStringValue(doc?.id),
          document_role: toStringValue(doc?.document_role, "source"),
          file_name: toStringValue(doc?.file_name),
          file_type: toStringValue(doc?.file_type),
          raw_text: toStringValue(doc?.raw_text),
        }))
      : [],
    parse_result: parseResult,
    search_config: searchConfig,
    search_results: Array.isArray(raw?.search_results)
      ? raw.search_results.map((item: any) => ({
          id: toStringValue(item?.id),
          title: toStringValue(item?.title),
          publication_no: toStringValue(item?.publication_no),
          applicant: toStringValue(item?.applicant),
          abstract: toStringValue(item?.abstract),
          similarity_score: Number(item?.similarity_score ?? 0) || 0,
          matched_innovations: toStringArray(item?.matched_innovations),
        }))
      : [],
    references: Array.isArray(raw?.references)
      ? raw.references.map((item: any) => ({
          search_result_id: toStringValue(item?.search_result_id),
          reference_level: toStringValue(item?.reference_level, "candidate"),
          selection_reason: toStringValue(item?.selection_reason),
        }))
      : [],
    analysis: raw?.analysis
      ? {
          technical_field_comparison: toStringValue(raw.analysis.technical_field_comparison),
          technical_problem_comparison: toStringValue(raw.analysis.technical_problem_comparison),
          technical_solution_comparison: toStringValue(raw.analysis.technical_solution_comparison),
          innovation_feature_comparison: toStringValue(raw.analysis.innovation_feature_comparison),
          closest_prior_art: toStringValue(raw.analysis.closest_prior_art),
          distinguishing_features: toStringArray(raw.analysis.distinguishing_features),
          technical_teaching_judgment: toStringValue(raw.analysis.technical_teaching_judgment),
          novelty_result: toStringValue(raw.analysis.novelty_result),
          novelty_reason: toStringValue(raw.analysis.novelty_reason),
          novelty_rule_basis: toStringValue(raw.analysis.novelty_rule_basis),
          inventiveness_result: toStringValue(raw.analysis.inventiveness_result),
          inventiveness_reason: toStringValue(raw.analysis.inventiveness_reason),
          inventiveness_rule_basis: toStringValue(raw.analysis.inventiveness_rule_basis),
          practicality_result: toStringValue(raw.analysis.practicality_result),
          practicality_reason: toStringValue(raw.analysis.practicality_reason),
          practicality_rule_basis: toStringValue(raw.analysis.practicality_rule_basis),
          overall_risk_level: toStringValue(raw.analysis.overall_risk_level),
          application_recommendation: toStringValue(raw.analysis.application_recommendation),
          strategy_suggestion: toStringValue(raw.analysis.strategy_suggestion),
        }
      : null,
    report: raw?.report
      ? {
          report_title: toStringValue(raw.report.report_title),
          report_markdown: toStringValue(raw.report.report_markdown),
          excel_tsv: toStringValue(raw.report.excel_tsv),
          version: Number(raw.report.version ?? 1) || 1,
        }
      : null,
  };
}

export async function createTask(payload?: {
  task_name?: string;
  invention_title?: string;
  tech_field?: string;
}) {
  const response = await fetch(`${API_BASE}/tasks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload ?? {}),
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "创建任务失败"));
  }
  return response.json() as Promise<{ task_id: string }>;
}

export async function listTasks(): Promise<TaskListItem[]> {
  const response = await fetch(`${API_BASE}/tasks`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "获取任务列表失败"));
  }
  return response.json();
}

export async function getTask(taskId: string): Promise<TaskDetail> {
  const response = await fetch(`${API_BASE}/tasks/${taskId}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "获取任务失败"));
  }
  const raw = await response.json();
  return normalizeTaskDetail(raw);
}

export async function uploadDocument(taskId: string, file: File) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("document_role", "source");
  const response = await fetch(`${API_BASE}/tasks/${taskId}/documents`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "上传源文件失败"));
  }
  return response.json();
}

export async function uploadDocumentsBatch(
  taskId: string,
  files: File[],
  documentRole: "semantic_result" | "comparison",
) {
  const formData = new FormData();
  files.forEach((file) => formData.append("files", file));
  formData.append("document_role", documentRole);
  const response = await fetch(`${API_BASE}/tasks/${taskId}/documents/batch`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "批量上传文件失败"));
  }
  return response.json();
}

export async function parseTask(taskId: string) {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/parse`, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "解析源文件失败"));
  }
  return response.json() as Promise<TaskDetail["parse_result"]>;
}

export async function generateSearchConfig(taskId: string) {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/search-config/generate`, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "生成关键词结果失败"));
  }
  return response.json() as Promise<TaskDetail["search_config"]>;
}

export async function updateSearchConfig(
  taskId: string,
  payload: {
    keywords: string[];
    synonyms: string[];
    effect_keywords: string[];
    search_expression: string;
    ipc_codes: string[];
    cpc_codes: string[];
    result_limit: number;
  },
) {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/search-config`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "保存关键词结果失败"));
  }
  return response.json() as Promise<TaskDetail["search_config"]>;
}

export async function analyzeTask(taskId: string) {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/analyze`, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "执行对比分析失败"));
  }
  return response.json() as Promise<TaskDetail["analysis"]>;
}

export async function generateReport(taskId: string) {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/report/generate`, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "生成报告失败"));
  }
  return response.json() as Promise<TaskDetail["report"]>;
}

export async function exportReport(taskId: string, format: "xls") {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/report/export?format=${format}`);
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, "导出报告失败"));
  }
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition");
  const matched = disposition?.match(/filename="?([^"]+)"?/i);
  const filename = matched?.[1] ?? `report.${format}`;
  return { blob, filename };
}
