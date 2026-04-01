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

const EFFECT_HINTS = ["精度", "参数", "周期", "鲁棒", "泛化", "收敛", "性能", "准确率"];
const MECHANISM_HINTS = ["注意力", "机制", "权重", "模块", "编码器", "解码器", "LoRA", "dropout", "量化"];
const CORE_HINTS = ["Transformer", "多模态", "跨模态", "训练", "联合训练", "低秩", "对齐"];

export function TaskWorkspace({ initialTask }: TaskWorkspaceProps) {
  const [task, setTask] = useState(initialTask);
  const [loading, setLoading] = useState<string>("");
  const [error, setError] = useState("");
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

  async function handleSourceUpload(file: File | undefined) {
    if (!file) return;
    await withAction("upload-source", async () => {
      await uploadDocument(task.id, file);
    });
  }

  async function handleBatchUpload(
    files: FileList | null,
    documentRole: "semantic_result" | "comparison",
  ) {
    if (!files || files.length === 0) return;
    await withAction(`upload-${documentRole}`, async () => {
      await uploadDocumentsBatch(task.id, Array.from(files), documentRole);
    });
  }

  async function handleParse() {
    const result = await withAction(
      "parse",
      async () => parseTask(task.id),
      {
        skipRefresh: true,
        refreshErrorMessage: "解析已完成，但刷新任务详情失败，请手动刷新页面。",
      },
    );
    if (result) {
      setTask((prev) => ({
        ...prev,
        status: "parsed",
        parse_result: result,
      }));
      try {
        await refreshTask();
      } catch {
        setError("解析已完成，但刷新任务详情失败，请手动刷新页面。");
      }
    }
  }

  function splitLines(value: string) {
    return value
      .split("\n")
      .map((item) => item.trim())
      .filter(Boolean);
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
        if (matched || (item.length >= 3 && item.length <= 10)) {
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
            <span className="muted">当前未识别到可用内容，可在下方手动补充。</span>
          )}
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
      setError("");
    } catch {
      setError("复制失败，请手动复制步骤 2 的内容。");
    }
  }

  const keywordItems = splitLines(configDraft.keywords);
  const synonymItems = splitLines(configDraft.synonyms);
  const effectItems = splitLines(configDraft.effectKeywords);
  const coreKeywordBucket = bucketKeywords(keywordItems, CORE_HINTS);
  const mechanismBucket = bucketKeywords(synonymItems, MECHANISM_HINTS);
  const effectBucket = bucketKeywords(effectItems, EFFECT_HINTS);

  return (
    <main className="container stack">
      <section className="card stack">
        <div
          className="row"
          style={{ justifyContent: "space-between", alignItems: "flex-start", gap: 16, flexWrap: "wrap" }}
        >
          <div className="stack" style={{ gap: 6, flex: "1 1 420px", minWidth: 320 }}>
            <span className="badge">{task.status}</span>
            <h1 style={{ margin: 0 }}>{task.invention_title}</h1>
            <p className="muted" style={{ margin: 0 }}>
              {task.task_name}
            </p>
            {task.tech_field ? (
              <p className="muted" style={{ margin: 0 }}>
                ?????{task.tech_field}
              </p>
            ) : null}
          </div>
          <div className="card" style={{ width: 320, maxWidth: "100%", padding: 16, flex: "0 0 320px" }}>
            <strong>????????</strong>
            <ol style={{ margin: "10px 0 0", paddingLeft: 18 }}>
              <li>AI?????????????</li>
              <li>????????????????10?</li>
              <li>????????????AI??????IPC</li>
              <li>??????????????????10?</li>
              <li>?????????AI??????</li>
            </ol>
          </div>
        </div>
        {error ? <p style={{ color: "#b91c1c", margin: 0 }}>{error}</p> : null}
      </section>

      <section className="grid grid-2">
        <div className="card stack">
          <h2>步骤 1：上传源文件并解析</h2>
          <p className="muted">先上传技术交底书或技术说明文档，系统只把它们视为源文件。</p>
          <input
            className="input"
            type="file"
            onChange={(event) => handleSourceUpload(event.target.files?.[0])}
            disabled={loading === "upload-source"}
          />
          <button
            className="button secondary"
            onClick={handleParse}
            disabled={loading !== "" || sourceDocs.length === 0}
          >
            {loading === "parse" ? "解析中..." : "解析源文件"}
          </button>
          {renderDocumentList("源文件", sourceDocs, "当前还没有上传源文件。")}
        </div>

        <div className="card stack">
          <h2>步骤 2：AI整理结果</h2>
          {task.parse_result ? (
            <>
              <div className="row">
                <button className="button secondary" onClick={copySemanticSearchMaterial}>
                  复制给语义检索平台
                </button>
              </div>
              <strong>核心技术内容</strong>
              <div className="stack">
                {task.parse_result.core_technical_content.map((item) => (
                  <span className="badge" key={item}>
                    {item}
                  </span>
                ))}
              </div>
              <strong>技术效果</strong>
              <ul>
                {task.parse_result.technical_effects.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </>
          ) : (
            <p className="muted">尚未生成解析结果。</p>
          )}
        </div>
      </section>

      <section className="grid grid-2">
        <div className="card stack">
          <h2>步骤 3：上传语义检索结果文件夹</h2>
          <p className="muted">
            请先手动将步骤 2 的内容复制到外部检索平台进行语义检索，下载最相关的 10 篇专利后，批量上传到这里。
          </p>
          <input
            className="input"
            type="file"
            multiple
            onChange={(event) => handleBatchUpload(event.target.files, "semantic_result")}
            disabled={loading === "upload-semantic_result"}
          />
          <p className="muted" style={{ margin: 0 }}>
            当前已上传 {semanticDocs.length} / 10 篇语义检索结果文档。
          </p>
          <button
            className="button"
            onClick={() => withAction("config", async () => generateSearchConfig(task.id))}
            disabled={loading !== "" || !task.parse_result || semanticDocs.length < 10}
          >
            {loading === "config" ? "提取中..." : "AI提取关键词与IPC分类"}
          </button>
          {renderDocumentList("语义检索结果文档", semanticDocs, "当前还没有上传语义检索结果文档。")}
        </div>

        <div className="card stack">
          <h2>步骤 4：关键词与分类结果</h2>
          {task.search_config ? (
            <>
              <div className="grid grid-2">
                <div className="card stack" style={{ padding: 16 }}>
                  <strong>核心创新点关键词</strong>
                  <div className="tag-group">
                    {coreKeywordBucket.keep.length > 0 ? (
                      coreKeywordBucket.keep.map((item) => (
                        <span key={item} className="tag-chip recommend">
                          建议保留: {item}
                        </span>
                      ))
                    ) : (
                      <span className="muted">当前未识别到建议保留的核心关键词，可在下方手动补充。</span>
                    )}
                  </div>
                </div>
                <div className="card stack" style={{ padding: 16 }}>
                  <strong>同义词 / 近义词</strong>
                  <div className="tag-group">
                    {mechanismBucket.keep.length > 0 ? (
                      mechanismBucket.keep.map((item) => (
                        <span key={item} className="tag-chip recommend">
                          建议保留: {item}
                        </span>
                      ))
                    ) : (
                      <span className="muted">当前未识别到可用近义词，将优先使用核心关键词。</span>
                    )}
                  </div>
                </div>
              </div>
              <div className="card stack" style={{ padding: 16 }}>
                <strong>技术效果关键词</strong>
                <div className="tag-group">
                  {effectBucket.keep.length > 0 ? (
                    effectBucket.keep.map((item) => (
                      <span key={item} className="tag-chip effect recommend">
                        建议保留: {item}
                      </span>
                    ))
                  ) : (
                    <span className="muted">当前未识别到可用效果词，可手动补充。</span>
                  )}
                </div>
              </div>

              {renderTags("核心创新点关键词", configDraft.keywords, (item) =>
                setConfigDraft((prev) => ({ ...prev, keywords: removeLine(prev.keywords, item) })),
              )}
              <label className="stack">
                <textarea
                  className="textarea"
                  value={configDraft.keywords}
                  onChange={(event) =>
                    setConfigDraft((prev) => ({ ...prev, keywords: event.target.value }))
                  }
                />
              </label>
              {renderTags("同义词 / 近义词", configDraft.synonyms, (item) =>
                setConfigDraft((prev) => ({ ...prev, synonyms: removeLine(prev.synonyms, item) })),
              )}
              <label className="stack">
                <textarea
                  className="textarea"
                  value={configDraft.synonyms}
                  onChange={(event) =>
                    setConfigDraft((prev) => ({ ...prev, synonyms: event.target.value }))
                  }
                />
              </label>
              {renderTags(
                "技术效果关键词",
                configDraft.effectKeywords,
                (item) =>
                  setConfigDraft((prev) => ({
                    ...prev,
                    effectKeywords: removeLine(prev.effectKeywords, item),
                  })),
                "effect",
              )}
              <label className="stack">
                <textarea
                  className="textarea"
                  value={configDraft.effectKeywords}
                  onChange={(event) =>
                    setConfigDraft((prev) => ({ ...prev, effectKeywords: event.target.value }))
                  }
                />
              </label>
              <label className="stack">
                <strong>组合检索表达式</strong>
                <textarea
                  className="textarea"
                  value={configDraft.searchExpression}
                  onChange={(event) =>
                    setConfigDraft((prev) => ({ ...prev, searchExpression: event.target.value }))
                  }
                />
              </label>
              <div className="grid grid-2">
                <label className="stack">
                  <strong>IPC 分类号</strong>
                  <textarea
                    className="textarea"
                    value={configDraft.ipcCodes}
                    onChange={(event) =>
                      setConfigDraft((prev) => ({ ...prev, ipcCodes: event.target.value }))
                    }
                  />
                </label>
                <label className="stack">
                  <strong>CPC 分类号</strong>
                  <textarea
                    className="textarea"
                    value={configDraft.cpcCodes}
                    onChange={(event) =>
                      setConfigDraft((prev) => ({ ...prev, cpcCodes: event.target.value }))
                    }
                  />
                </label>
              </div>
              <button
                className="button secondary"
                onClick={() =>
                  withAction("save-config", async () =>
                    updateSearchConfig(task.id, {
                      keywords: splitLines(configDraft.keywords),
                      synonyms: splitLines(configDraft.synonyms),
                      effect_keywords: splitLines(configDraft.effectKeywords),
                      search_expression: configDraft.searchExpression.trim(),
                      ipc_codes: splitLines(configDraft.ipcCodes),
                      cpc_codes: splitLines(configDraft.cpcCodes),
                      result_limit: Number(configDraft.resultLimit) || 10,
                    }),
                  )
                }
                disabled={loading !== ""}
              >
                {loading === "save-config" ? "保存中..." : "保存关键词结果"}
              </button>
            </>
          ) : (
            <p className="muted">尚未生成关键词、技术效果关键词与 IPC 分类。</p>
          )}
        </div>
      </section>

      <section className="grid grid-2">
        <div className="card stack">
          <h2>步骤 5：上传待对比文件夹</h2>
          <p className="muted">
            请根据上一步的核心创新点关键词、技术效果关键词、同义词/近义词，手动继续检索相关专利，下载 10 篇后批量上传到这里。
          </p>
          <input
            className="input"
            type="file"
            multiple
            onChange={(event) => handleBatchUpload(event.target.files, "comparison")}
            disabled={loading === "upload-comparison"}
          />
          <p className="muted" style={{ margin: 0 }}>
            当前已上传 {comparisonDocs.length} / 10 篇待对比文件。
          </p>
          {renderDocumentList("待对比文件", comparisonDocs, "当前还没有上传待对比文件。")}
        </div>

        <div className="card stack">
          <h2>步骤 6：AI对比分析</h2>
          <button
            className="button"
            onClick={() => withAction("analyze", async () => analyzeTask(task.id))}
            disabled={loading !== "" || comparisonDocs.length < 10 || !task.parse_result}
          >
            {loading === "analyze" ? "分析中..." : "开始对比源文件与待对比文件"}
          </button>
          {task.analysis ? (
            <ul>
              <li>新颖性：{task.analysis.novelty_result}</li>
              <li>新颖性说明：{task.analysis.novelty_reason}</li>
              <li>创造性：{task.analysis.inventiveness_result}</li>
              <li>创造性说明：{task.analysis.inventiveness_reason}</li>
              <li>实用性：{task.analysis.practicality_result}</li>
              <li>实用性说明：{task.analysis.practicality_reason}</li>
              <li>综合风险：{task.analysis.overall_risk_level}</li>
              <li>申请建议：{task.analysis.application_recommendation}</li>
              <li>策略建议：{task.analysis.strategy_suggestion}</li>
            </ul>
          ) : (
            <p className="muted">尚未生成对比分析结果。</p>
          )}
        </div>
      </section>

      <section className="card stack">
        <h2>步骤 7：报告输出</h2>
        <div className="row">
          <button
            className="button"
            onClick={() => withAction("report", async () => generateReport(task.id))}
            disabled={loading !== "" || !task.analysis}
          >
            {loading === "report" ? "生成中..." : "生成分析报告"}
          </button>
          <button
            className="button secondary"
            onClick={() => exportReport(task.id, "md")}
            disabled={loading !== "" || !task.report}
          >
            导出 Markdown
          </button>
          <button
            className="button secondary"
            onClick={() => exportReport(task.id, "docx")}
            disabled={loading !== "" || !task.report}
          >
            导出 DOCX
          </button>
          <button
            className="button secondary"
            onClick={() => exportReport(task.id, "pdf")}
            disabled={loading !== "" || !task.report}
          >
            导出 PDF
          </button>
        </div>
        {task.report ? (
          <pre
            style={{
              whiteSpace: "pre-wrap",
              background: "#f8fafc",
              borderRadius: 12,
              padding: 12,
              border: "1px solid #e5e7eb",
              margin: 0,
            }}
          >
            {task.report.report_markdown}
          </pre>
        ) : (
          <p className="muted">尚未生成报告。</p>
        )}
      </section>
    </main>
  );
}
