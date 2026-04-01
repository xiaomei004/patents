import { listTasks } from "@/lib/api";
import Link from "next/link";

export default async function HomePage() {
  const tasks = await listTasks();

  return (
    <main className="container stack">
      <section className="card stack">
        <span className="badge">模块一 · 无 RAG MVP</span>
        <h1>专利检索与可专利性分析工作台</h1>
        <p className="muted">
          当前版本先跑通任务创建、技术方案解析、检索配置、对比文件筛选、三性分析和报告生成的最小闭环。
        </p>
        <div className="row">
          <Link className="button" href="/tasks/new">
            新建分析任务
          </Link>
        </div>
      </section>

      <section className="card stack">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <h2 style={{ margin: 0 }}>任务列表</h2>
          <span className="badge">{tasks.length} 个任务</span>
        </div>
        {tasks.length > 0 ? (
          <div className="stack">
            {tasks.map((task) => (
              <div key={task.id} className="card stack" style={{ padding: 16 }}>
                <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
                  <div className="stack" style={{ gap: 6 }}>
                    <strong>{task.invention_title}</strong>
                    <span className="muted">{task.task_name}</span>
                    <div className="row">
                      <span className="badge">{task.status}</span>
                      <span className="muted">文档 {task.documents_count}</span>
                      <span className="muted">对比文件 {task.references_count}</span>
                    </div>
                  </div>
                  <Link className="button secondary" href={`/tasks/${task.id}`}>
                    进入任务
                  </Link>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted">还没有任务，先创建一个分析任务吧。</p>
        )}
      </section>
    </main>
  );
}
