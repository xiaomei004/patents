"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import { createTask } from "@/lib/api";

export default function NewTaskPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [taskName, setTaskName] = useState("");
  const [inventionTitle, setInventionTitle] = useState("");
  const [techField, setTechField] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      setLoading(true);
      setError("");
      const result = await createTask({
        task_name: taskName.trim(),
        invention_title: inventionTitle.trim(),
        tech_field: techField.trim(),
      });
      router.push(`/tasks/${result.task_id}`);
    } catch (submissionError) {
      setError(submissionError instanceof Error ? submissionError.message : "提交失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="container stack">
      <form className="card stack" onSubmit={handleSubmit}>
        <span className="badge">步骤 1</span>
        <h1>新建分析任务</h1>
        <p className="muted">
          请先手动填写任务名称、发明名称和技术领域，再进入任务页上传源文件。系统不再自动回填这些信息。
        </p>
        <label className="stack">
          <strong>任务名称</strong>
          <input
            className="input"
            value={taskName}
            onChange={(event) => setTaskName(event.target.value)}
            placeholder="例如：短临降水模型-分析任务"
            required
          />
        </label>
        <label className="stack">
          <strong>发明名称</strong>
          <input
            className="input"
            value={inventionTitle}
            onChange={(event) => setInventionTitle(event.target.value)}
            placeholder="例如：一种短临降水预报模型"
            required
          />
        </label>
        <label className="stack">
          <strong>技术领域</strong>
          <input
            className="input"
            value={techField}
            onChange={(event) => setTechField(event.target.value)}
            placeholder="例如：人工智能与气象预测"
            required
          />
        </label>
        {error ? <p style={{ color: "#b91c1c" }}>{error}</p> : null}
        <div className="row">
          <button className="button" type="submit" disabled={loading}>
            {loading ? "创建中..." : "创建任务并进入"}
          </button>
        </div>
      </form>
    </main>
  );
}
