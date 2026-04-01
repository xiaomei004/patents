import { TaskWorkspace } from "@/components/task-workspace";
import { getTask } from "@/lib/api";

type TaskPageProps = {
  params: Promise<{ taskId: string }>;
};

export default async function TaskDetailPage({ params }: TaskPageProps) {
  const { taskId } = await params;
  const task = await getTask(taskId);
  return <TaskWorkspace initialTask={task} />;
}
