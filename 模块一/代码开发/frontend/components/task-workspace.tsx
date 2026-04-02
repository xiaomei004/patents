"use client";

import { useMemo, useState } from "react";

import {
  analyzeTask,
  exportReport,
  generateReport,
  generateSearchConfig,
  getTask,
  parseTask,
  TaskDetail,
  updateSearchConfig,
  uploadDocument,
  uploadDocumentsBatch,
} from "@/lib/api";

type TaskWorkspaceProps = {
  initialTask: TaskDetail;
};

type KeywordBucket = {
  keep: string[];
  review: string[];
};

const INNOVATION_HINTS = ["模型", "网络", "分析", "算法", "LSTM", "BNN", "GNSS", "北斗", "降水", "预报"];
const SYNONYM_HINTS = ["近义", "同义", "替代", "相关", "对应", "对齐"];
const EFFECT_HINTS = ["精度", "准确", "稳定", "效率", "鲁棒", "参数", "周期", "性能"];

export function TaskWorkspace({ initialTask }: TaskWorkspaceProps) {
  const [task, setTask] = useState(initialTask);
  const [loading, setLoading] = useState("");
  const [error, setError] = useState("");
  const [copyMessage, setCopyMessage] = useState("");
  const [configDraft, setConfigDraft] = useState(() => ({
    keywords: (initialTask.search_config?.keywords ?? []).join("\n"),
    synonyms: (initialTask.search_config?.synonyms ?? []).join("\n"),
    effectKeywords: (initialTask.search_config?.effect_keywords ?? []).join("\n"),
    searchExpression: initialTask.search_config?.search_expression ?? "",
    ipcCodes: (initialTask.search_config?.ipc_codes ?? []).join("\n"),
    cpcCodes: (initialTask.search_config?.cpc_codes ?? []).join("\n"),
    resultLimit: String(initialTask.search_config?.result_limit ?? 10),
  }));

  const sourceDocs = useMemo(
    () => (task.documents ?? []).filter((doc) => (doc.document_role ?? "source") === "source"),
    [task.documents],
  );
  const semanticDocs = useMemo(
    () => (task.documents ?? []).filter((doc) => doc.document_role === "semantic_result"),
    [task.documents],
  );
  const comparisonDocs = useMemo(
    () => (task.documents ?? []).filter((doc) => doc.document_role === "comparison"),
    [task.documents],
  );

  async function refreshTask() {
    const nextTask = await getTask(task.id);
    setTask(nextTask);
    if (nextTask.search_config) {
      setConfigDraft({
        keywords: (nextTask.search_config.keywords ?? []).join("\n"),
        synonyms: (nextTask.search_config.synonyms ?? []).join("\n"),
        effectKeywords: (nextTask.search_config.effect_keywords ?? []).join("\n"),
        searchExpression: nextTask.search_config.search_expression ?? "",
        ipcCodes: (nextTask.search_config.ipc_codes ?? []).join("\n"),
        cpcCodes: (nextTask.search_config.cpc_codes ?? []).join("\n"),
        resultLimit: String(nextTask.search_config.result_limit ?? 10),
      });
    }
  }

  async function withAction<T>(
    key: string,
    action: () => Promise<T>,
    options?: { skipRefresh?: boolean; refreshErrorMessage?: string },
  ) {
    try {
      setLoading(key);
      setError("");
      setCopyMessage("");
      const result = await action();
      if (!options?.skipRefresh) {
        try {
          await refreshTask();
        } catch (refreshError) {
          setError(
            options?.refreshErrorMessage ||
              (refreshError instanceof Error ? refreshError.message : "刷新任务详情失败"),
          );
        }
      }
      return result;
    } catch (actionError) {
      setError(actionError instanceof Error ? actionError.message : "操作失败");
    } finally {
      setLoading("");
    }
  }

  function splitLines(value: string) {
    return value
      .split("\n")
      .map((item) => item.trim())
      .filter(Boolean);
  }

  function renderTextBlocks(value: string, emptyText = "暂无内容。") {
    const blocks = value
      .split(/\n{2,}/)
      .map((item) => item.trim())
      .filter(Boolean);

    if (blocks.length === 0) {
      return <p className="muted">{emptyText}</p>;
    }

    return blocks.map((block, index) => (
      <p key={`${block.slice(0, 24)}-${index}`} style={{ whiteSpace: "pre-wrap", margin: 0 }}>
        {block}
      </p>
    ));
  }

  function renderMarkdownPreview(value: string) {
    const lines = value.split("\n");
    return (
      <div
        style={{
          background: "#f8fafc",
          borderRadius: 12,
          padding: 12,
          border: "1px solid #e5e7eb",
          maxHeight: 420,
          overflow: "auto",
        }}
      >
        {lines.map((line, index) => {
          const trimmed = line.trim();
          if (!trimmed) {
            return <div key={`blank-${index}`} style={{ height: 10 }} />;
          }
          if (trimmed.startsWith("# ")) {
            return (
              <h3 key={index} style={{ margin: "0 0 8px", fontSize: 18 }}>
                {trimmed.replace(/^#\s+/, "")}
              </h3>
            );
          }
          if (trimmed.startsWith("## ")) {
            return (
              <h4 key={index} style={{ margin: "8px 0 6px", fontSize: 16 }}>
                {trimmed.replace(/^##\s+/, "")}
              </h4>
            );
          }
          if (trimmed.startsWith("### ")) {
            return (
              <strong key={index} style={{ display: "block", marginTop: 6 }}>
                {trimmed.replace(/^###\s+/, "")}
              </strong>
            );
          }
          if (trimmed.startsWith("|")) {
            return (
              <pre key={index} style={{ margin: 0, whiteSpace: "pre-wrap", fontSize: 12, background: "transparent" }}>
                {line}
              </pre>
            );
          }
          return (
            <p key={index} style={{ whiteSpace: "pre-wrap", margin: "0 0 8px" }}>
              {line}
            </p>
          );
        })}
      </div>
    );
  }

  function renderStatusBadge(value: string, kind: "result" | "risk" = "result") {
    const normalized = value.trim().toLowerCase();

    let label = value || "暂无内容";
    let background = "#e5e7eb";
    let color = "#374151";

    if (kind === "result") {
      if (normalized === "pass") {
        label = "通过";
        background = "#dcfce7";
        color = "#166534";
      } else if (normalized === "risk") {
        label = "有风险";
        background = "#fee2e2";
        color = "#991b1b";
      }
    }

    if (kind === "risk") {
      if (normalized === "high") {
        label = "高";
        background = "#fee2e2";
        color = "#991b1b";
      } else if (normalized === "medium") {
        label = "中";
        background = "#fef3c7";
        color = "#92400e";
      } else if (normalized === "low") {
        label = "低";
        background = "#dcfce7";
        color = "#166534";
      }
    }

    return (
      <span
        style={{
          display: "inline-flex",
          alignItems: "center",
          padding: "2px 10px",
          borderRadius: 999,
          background,
          color,
          fontSize: 12,
          fontWeight: 700,
          width: "fit-content",
        }}
      >
        {label}
      </span>
    );
  }

  function removeLine(value: string, target: string) {
    return splitLines(value)
      .filter((item) => item !== target)
      .join("\n");
  }

  function bucketKeywords(items: string[], hints: string[]): KeywordBucket {
    return items.reduce<KeywordBucket>(
      (acc, item) => {
        const normalized = item.toLowerCase();
        const matched = hints.some((hint) => normalized.includes(hint.toLowerCase()));
        if (matched || (item.length >= 2 && item.length <= 14)) {
          acc.keep.push(item);
        } else {
          acc.review.push(item);
        }
        return acc;
      },
      { keep: [], review: [] },
    );
  }

  function renderTags(
    title: string,
    value: string,
    onRemove: (item: string) => void,
    tone: "default" | "effect" = "default",
  ) {
    const items = splitLines(value);
    return (
      <div className="stack" style={{ gap: 8 }}>
        <div className="row" style={{ justifyContent: "space-between", alignItems: "center" }}>
          <strong>{title}</strong>
          <span className="muted">共 {items.length} 项</span>
        </div>
        <div className="tag-group">
          {items.length > 0 ? (
            items.map((item) => (
              <button
                type="button"
                key={item}
                className={`tag-chip${tone === "effect" ? " effect" : ""}`}
                onClick={() => onRemove(item)}
                title="点击移除"
              >
                <span>{item}</span>
                <span className="tag-chip-close">×</span>
              </button>
            ))
          ) : (
            <span className="muted">当前还没有内容，可以在下方文本框手动补充。</span>
          )}
        </div>
      </div>
    );
  }

  function renderBucket(title: string, bucket: KeywordBucket, emptyText: string) {
    return (
      <div className="card stack" style={{ padding: 16 }}>
        <strong>{title}</strong>
        <div className="stack" style={{ gap: 8 }}>
          <span className="muted">建议保留</span>
          <div className="tag-group">
            {bucket.keep.length > 0 ? (
              bucket.keep.map((item) => (
                <span key={`${title}-keep-${item}`} className="tag-chip static">
                  {item}
                </span>
              ))
            ) : (
              <span className="muted">{emptyText}</span>
            )}
          </div>
          <span className="muted">建议复核</span>
          <div className="tag-group">
            {bucket.review.length > 0 ? (
              bucket.review.map((item) => (
                <span key={`${title}-review-${item}`} className="tag-chip effect static">
                  {item}
                </span>
              ))
            ) : (
              <span className="muted">当前没有需要额外复核的词。</span>
            )}
          </div>
        </div>
      </div>
    );
  }

  function renderDocumentList(
    title: string,
    docs: NonNullable<TaskDetail["documents"]>,
    emptyText: string,
  ) {
    return (
      <div className="card stack" style={{ padding: 16 }}>
        <strong>{title}</strong>
        {docs.length > 0 ? (
          docs.map((doc) => (
            <details key={doc.id} className="card" style={{ padding: 12 }}>
              <summary style={{ cursor: "pointer", fontWeight: 600 }}>
                {doc.file_name}
                {doc.file_type ? ` (${doc.file_type})` : ""}
              </summary>
              <p className="muted" style={{ marginBottom: 8 }}>
                提取文本长度：{doc.raw_text?.length ?? 0} 字
              </p>
              <pre
                style={{
                  whiteSpace: "pre-wrap",
                  background: "#f8fafc",
                  borderRadius: 12,
                  padding: 12,
                  border: "1px solid #e5e7eb",
                  maxHeight: 220,
                  overflow: "auto",
                  margin: 0,
                }}
              >
                {doc.raw_text || "暂无提取文本"}
              </pre>
            </details>
          ))
        ) : (
          <p className="muted">{emptyText}</p>
        )}
      </div>
    );
  }

  async function handleSourceUpload(file: File | undefined) {
    if (!file) return;
    await withAction("upload-source", async () => {
      await uploadDocument(task.id, file);
    });
  }

  async function handleBatchUpload(files: FileList | null, documentRole: "semantic_result" | "comparison") {
    if (!files || files.length === 0) return;
    await withAction(`upload-${documentRole}`, async () => {
      await uploadDocumentsBatch(task.id, Array.from(files), documentRole);
    });
  }

  async function handleParse() {
    const result = await withAction("parse", async () => parseTask(task.id), {
      skipRefresh: true,
      refreshErrorMessage: "解析已完成，但刷新任务详情失败，请手动刷新页面。",
    });
    if (result) {
      setTask((prev) => ({ ...prev, status: "parsed", parse_result: result }));
      try {
        await refreshTask();
      } catch {
        setError("解析已完成，但刷新任务详情失败，请手动刷新页面。");
      }
    }
  }

  async function copySemanticSearchMaterial() {
    if (!task.parse_result) return;
    const content = [
      "核心技术内容：",
      ...task.parse_result.core_technical_content.map((item) => `- ${item}`),
      "",
      "技术效果：",
      ...task.parse_result.technical_effects.map((item) => `- ${item}`),
    ].join("\n");
    try {
      await navigator.clipboard.writeText(content);
      setCopyMessage("已复制，可粘贴到外部平台做语义检索。");
      setError("");
    } catch {
      setError("复制失败，请手动复制步骤 2 的内容。");
    }
  }

  async function handleGenerateKeywords() {
    const result = await withAction("search-config", async () => generateSearchConfig(task.id), {
      skipRefresh: true,
    });
    if (result) {
      setTask((prev) => ({ ...prev, search_config: result }));
      setConfigDraft({
        keywords: (result.keywords ?? []).join("\n"),
        synonyms: (result.synonyms ?? []).join("\n"),
        effectKeywords: (result.effect_keywords ?? []).join("\n"),
        searchExpression: result.search_expression ?? "",
        ipcCodes: (result.ipc_codes ?? []).join("\n"),
        cpcCodes: (result.cpc_codes ?? []).join("\n"),
        resultLimit: String(result.result_limit ?? 10),
      });
      try {
        await refreshTask();
      } catch {
        // ignore
      }
    }
  }

  async function handleSaveSearchConfig() {
    await withAction("save-search-config", async () => {
      await updateSearchConfig(task.id, {
        keywords: splitLines(configDraft.keywords),
        synonyms: splitLines(configDraft.synonyms),
        effect_keywords: splitLines(configDraft.effectKeywords),
        search_expression: configDraft.searchExpression.trim(),
        ipc_codes: splitLines(configDraft.ipcCodes),
        cpc_codes: splitLines(configDraft.cpcCodes),
        result_limit: Math.max(1, Number(configDraft.resultLimit || "10") || 10),
      });
    });
  }

  async function handleAnalyze() {
    const result = await withAction("analyze", async () => analyzeTask(task.id), {
      skipRefresh: true,
      refreshErrorMessage: "对比分析已完成，但刷新任务详情失败，请手动刷新页面。",
    });
    if (result) {
      setTask((prev) => ({ ...prev, status: "analyzed", analysis: result }));
      try {
        await refreshTask();
      } catch {
        setError("对比分析已完成，但刷新任务详情失败，请手动刷新页面。");
      }
    }
  }

  async function handleGenerateReport() {
    const result = await withAction("report", async () => generateReport(task.id), {
      skipRefresh: true,
      refreshErrorMessage: "报告已生成，但刷新任务详情失败，请手动刷新页面。",
    });
    if (result) {
      setTask((prev) => ({ ...prev, status: "reported", report: result }));
      try {
        await refreshTask();
      } catch {
        setError("报告已生成，但刷新任务详情失败，请手动刷新页面。");
      }
    }
  }

  async function handleExport(format: "xls") {
    try {
      setLoading(`export-${format}`);
      setError("");
      const { blob, filename } = await exportReport(task.id, format);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (exportError) {
      setError(exportError instanceof Error ? exportError.message : "导出失败");
    } finally {
      setLoading("");
    }
  }

  const innovationItems = splitLines(configDraft.keywords);
  const synonymItems = splitLines(configDraft.synonyms);
  const effectItems = splitLines(configDraft.effectKeywords);
  const innovationBucket = bucketKeywords(innovationItems, INNOVATION_HINTS);
  const synonymBucket = bucketKeywords(synonymItems, SYNONYM_HINTS);
  const effectBucket = bucketKeywords(effectItems, EFFECT_HINTS);

  return (
    <main className="container stack">
      <header className="card stack">
        <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start", gap: 24 }}>
          <div className="stack" style={{ flex: 1 }}>
            <span className="badge">{task.status || "draft"}</span>
            <h1>{task.invention_title || "未填写发明名称"}</h1>
            <p className="muted">任务名称：{task.task_name || "未填写"}</p>
            <p className="muted">技术领域：{task.tech_field || "未填写"}</p>
          </div>
          <div className="card stack" style={{ width: 360, padding: 16 }}>
            <strong>当前人工协同流程</strong>
            <p className="muted">1. AI整理核心技术内容及技术效果</p>
            <p className="muted">2. 你手动到外部平台做语义检索并下载专利</p>
            <p className="muted">3. 上传语义检索结果，AI提取步骤 4 的检索信息</p>
            <p className="muted">4. 你用最终检索组合继续找对比文件</p>
            <p className="muted">5. AI做对比分析并生成专利性分析报告</p>
          </div>
        </div>
        {error ? <p style={{ color: "#b91c1c" }}>{error}</p> : null}
        {copyMessage ? <p style={{ color: "#0f766e" }}>{copyMessage}</p> : null}
      </header>

      <section className="card stack">
        <h2>步骤 1：上传源文件</h2>
        <p className="muted">请上传技术交底书或源文件。系统会先提取原始文本，再用于后续解析。</p>
        <div className="row">
          <input type="file" accept=".doc,.docx,.pdf,.md,.txt" onChange={(event) => handleSourceUpload(event.target.files?.[0])} />
          <button className="button" type="button" onClick={handleParse} disabled={loading === "parse" || sourceDocs.length === 0}>
            {loading === "parse" ? "解析中..." : "解析源文件"}
          </button>
        </div>
        <p className="muted">当前已上传 {sourceDocs.length} 篇源文件。</p>
        {renderDocumentList("源文件", sourceDocs, "暂未上传源文件。")}
      </section>

      <section className="card stack">
        <h2>步骤 2：AI整理核心技术内容及技术效果</h2>
        <div className="row">
          <button className="button" type="button" onClick={copySemanticSearchMaterial} disabled={!task.parse_result}>
            复制步骤 2 内容
          </button>
        </div>
        {task.parse_result ? (
          <>
            <div className="card stack" style={{ padding: 16 }}>
              <strong>核心技术内容</strong>
              {task.parse_result.core_technical_content.length > 0 ? (
                <ul>{task.parse_result.core_technical_content.map((item) => <li key={item}>{item}</li>)}</ul>
              ) : (
                <p className="muted">暂无内容。</p>
              )}
            </div>
            <div className="card stack" style={{ padding: 16 }}>
              <strong>技术效果</strong>
              {task.parse_result.technical_effects.length > 0 ? (
                <ul>{task.parse_result.technical_effects.map((item) => <li key={item}>{item}</li>)}</ul>
              ) : (
                <p className="muted">暂无内容。</p>
              )}
            </div>
          </>
        ) : (
          <p className="muted">请先完成源文件解析。</p>
        )}
      </section>

      <section className="card stack">
        <h2>步骤 3：上传语义检索结果文件</h2>
        <p className="muted">请将语义检索下载的专利文件上传到这里。上传 1 篇即可继续，建议 3-10 篇提高质量。</p>
        <input type="file" accept=".doc,.docx,.pdf,.md,.txt" multiple onChange={(event) => handleBatchUpload(event.target.files, "semantic_result")} />
        <p className="muted">当前已上传 {semanticDocs.length} 篇语义检索结果文档。</p>
        {renderDocumentList("语义检索结果文档", semanticDocs, "暂未上传语义检索结果文档。")}
      </section>

      <section className="card stack">
        <h2>步骤 4：生成检索信息</h2>
        <p className="muted">这一步只保留你真正要拿去外部平台检索的结果：核心创新点关键词、技术效果关键词、关键词同义词/近义词组合、IPC 分类号，以及最终检索组合。</p>
        <div className="row">
          <button className="button" type="button" onClick={handleGenerateKeywords} disabled={semanticDocs.length < 1 || loading === "search-config"}>
            {loading === "search-config" ? "生成中..." : "AI提取关键词与分类号"}
          </button>
          <button className="button secondary" type="button" onClick={handleSaveSearchConfig} disabled={!task.search_config || loading === "save-search-config"}>
            {loading === "save-search-config" ? "保存中..." : "保存关键词结果"}
          </button>
        </div>

        <div className="grid grid-3">
          {renderBucket("核心创新点关键词", innovationBucket, "当前未识别到建议保留词，可在下方手动调整。")}
          {renderBucket("同义词 / 近义词", synonymBucket, "当前未识别到建议保留词。")}
          {renderBucket("技术效果关键词", effectBucket, "当前未识别到建议保留词。")}
        </div>

        {renderTags("核心创新点关键词", configDraft.keywords, (item) =>
          setConfigDraft((prev) => ({ ...prev, keywords: removeLine(prev.keywords, item) })),
        )}
        <textarea className="textarea" rows={6} value={configDraft.keywords} onChange={(event) => setConfigDraft((prev) => ({ ...prev, keywords: event.target.value }))} />

        {renderTags("关键词的同义词 / 近义词组合", configDraft.synonyms, (item) =>
          setConfigDraft((prev) => ({ ...prev, synonyms: removeLine(prev.synonyms, item) })),
        )}
        <textarea className="textarea" rows={5} value={configDraft.synonyms} onChange={(event) => setConfigDraft((prev) => ({ ...prev, synonyms: event.target.value }))} />

        {renderTags("技术效果关键词", configDraft.effectKeywords, (item) =>
          setConfigDraft((prev) => ({ ...prev, effectKeywords: removeLine(prev.effectKeywords, item) }))
        , "effect")}
        <textarea className="textarea" rows={5} value={configDraft.effectKeywords} onChange={(event) => setConfigDraft((prev) => ({ ...prev, effectKeywords: event.target.value }))} />

        <label className="stack">
          <strong>IPC 分类号</strong>
          <textarea className="textarea" rows={5} value={configDraft.ipcCodes} onChange={(event) => setConfigDraft((prev) => ({ ...prev, ipcCodes: event.target.value }))} />
        </label>

        <label className="stack">
          <strong>最终检索组合</strong>
          <textarea className="textarea" rows={4} value={configDraft.searchExpression} onChange={(event) => setConfigDraft((prev) => ({ ...prev, searchExpression: event.target.value }))} />
        </label>
      </section>

      <section className="card stack">
        <h2>步骤 5：上传待对比文件</h2>
        <p className="muted">请根据步骤 4 的最终检索组合继续检索并上传待对比文件。上传 1 篇即可开始对比，建议 3-10 篇提高分析质量。</p>
        <input type="file" accept=".doc,.docx,.pdf,.md,.txt" multiple onChange={(event) => handleBatchUpload(event.target.files, "comparison")} />
        <p className="muted">当前已上传 {comparisonDocs.length} 篇待对比文件。</p>
        {renderDocumentList("待对比文件", comparisonDocs, "暂未上传待对比文件。")}
      </section>

      <section className="card stack">
        <h2>步骤 6：AI对比分析</h2>
        <div className="row">
          <button className="button" type="button" onClick={handleAnalyze} disabled={comparisonDocs.length < 1 || loading === "analyze"}>
            {loading === "analyze" ? "分析中..." : "开始对比源文件与待对比文件"}
          </button>
        </div>

        {task.analysis ? (
          <div className="stack">
            <div className="card stack" style={{ padding: 16 }}>
              <strong>1. 技术领域与技术问题对比</strong>
              {renderTextBlocks(task.analysis.technical_field_comparison)}
              {renderTextBlocks(task.analysis.technical_problem_comparison)}
            </div>
            <div className="card stack" style={{ padding: 16 }}>
              <strong>2. 技术方案整体对比</strong>
              {renderTextBlocks(task.analysis.technical_solution_comparison)}
            </div>
            <div className="card stack" style={{ padding: 16 }}>
              <strong>3. 创新点与技术特征对比</strong>
              {renderTextBlocks(task.analysis.innovation_feature_comparison)}
              <strong>区别技术特征</strong>
              {task.analysis.distinguishing_features.length > 0 ? (
                <ul>{task.analysis.distinguishing_features.map((item) => <li key={item}>{item}</li>)}</ul>
              ) : (
                <p className="muted">暂无内容。</p>
              )}
              <strong>最接近的现有技术</strong>
              {renderTextBlocks(task.analysis.closest_prior_art)}
              <strong>技术启示判断</strong>
              {renderTextBlocks(task.analysis.technical_teaching_judgment)}
            </div>
            <div className="grid grid-3">
              <div className="card stack" style={{ padding: 16 }}>
                <strong>4. 新颖性</strong>
                <div className="row" style={{ alignItems: "center", gap: 8 }}>
                  <span>结论：</span>
                  {renderStatusBadge(task.analysis.novelty_result || "")}
                </div>
                <p>{task.analysis.novelty_reason || "暂无内容。"}</p>
                <p className="muted">判断依据：{task.analysis.novelty_rule_basis || "暂无内容。"}</p>
              </div>
              <div className="card stack" style={{ padding: 16 }}>
                <strong>5. 创造性</strong>
                <div className="row" style={{ alignItems: "center", gap: 8 }}>
                  <span>结论：</span>
                  {renderStatusBadge(task.analysis.inventiveness_result || "")}
                </div>
                <p>{task.analysis.inventiveness_reason || "暂无内容。"}</p>
                <p className="muted">判断依据：{task.analysis.inventiveness_rule_basis || "暂无内容。"}</p>
              </div>
              <div className="card stack" style={{ padding: 16 }}>
                <strong>6. 实用性</strong>
                <div className="row" style={{ alignItems: "center", gap: 8 }}>
                  <span>结论：</span>
                  {renderStatusBadge(task.analysis.practicality_result || "")}
                </div>
                <p>{task.analysis.practicality_reason || "暂无内容。"}</p>
                <p className="muted">判断依据：{task.analysis.practicality_rule_basis || "暂无内容。"}</p>
              </div>
            </div>
            <div className="card stack" style={{ padding: 16 }}>
              <strong>7. 综合建议</strong>
              <div className="row" style={{ alignItems: "center", gap: 8 }}>
                <span>整体风险等级：</span>
                {renderStatusBadge(task.analysis.overall_risk_level || "", "risk")}
              </div>
              <p>申请建议：{task.analysis.application_recommendation || "暂无内容。"}</p>
              <p>策略建议：{task.analysis.strategy_suggestion || "暂无内容。"}</p>
            </div>
          </div>
        ) : (
          <p className="muted">尚未生成对比分析结果。</p>
        )}
      </section>

      <section className="card stack">
        <h2>步骤 7：报告输出</h2>
        <div className="row">
          <button className="button" type="button" onClick={handleGenerateReport} disabled={!task.analysis || loading === "report"}>
            {loading === "report" ? "生成中..." : "生成《专利性分析报告》"}
          </button>
          <button className="button secondary" type="button" onClick={() => handleExport("xls")} disabled={!task.report || loading === "export-xls"}>
            {loading === "export-xls" ? "导出中..." : "导出 Excel 表格"}
          </button>
        </div>
        {task.report ? (
          <div className="card stack" style={{ padding: 16 }}>
            <strong>{task.report.report_title}</strong>
            <p className="muted">报告预览如下，Excel 表格将通过“导出 Excel 表格”按钮下载。</p>
            {renderMarkdownPreview(task.report.report_markdown)}
          </div>
        ) : (
          <p className="muted">尚未生成报告。</p>
        )}
      </section>
    </main>
  );
}
