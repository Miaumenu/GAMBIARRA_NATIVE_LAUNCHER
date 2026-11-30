import { ApiClient } from "backend/api/api-client";
import { ApiContribution } from "backend/api/api.extensions";
import { AppContribution } from "backend/app/app.extensions";
import { inject, injectable } from "inversify";
import { taskReporterApi } from "shared/api.events";
import { TaskData, TaskId } from "shared/task.types";
import { throttle } from "shared/utils";
import { fastRandomId } from "utils/random";

@injectable()
export class TaskReporterService implements ApiContribution, AppContribution {
  getId() {
    return 'TaskReporterService';
  }

  @inject(ApiClient)
  protected readonly apiClient: ApiClient;

  protected tasks: Record<TaskId, Task<any>> = {};

  boot() {
    this.apiClient.onClientConnected.addListener(() => this.ackTasks());
  }

  create<StageType = number>(title: string): Task<StageType> {
    return this.startWithId(fastRandomId(), title);
  }

  
  setProgress(progress: number) {
    const progressString = Math.max(0, Math.min(1, progress)).toFixed(2);

    if (this.progress !== progressString) {
      this.progress = progressString;

      this.emitChange();
    }
  }

  setStage(stage: StageType) {
    if (typeof stage !== 'number') {
      return;
    }

    this.stage = stage;

    this.emitChange();
  }

  done() {
    if (!this.isDone) {
      this.isDone = true;

      this.onDone();
    }
  }

  toTaskData(): TaskData {
    return {
      id: this.id,
      text: this.text,
      stage: this.stage,
      title: this.title,
      progress: Number(this.progress),
    };
  }

  private emitChange() {
    if (this.isDone) {
      return;
    }

    this.doEmitChanges();
  }

  private doEmitChanges = throttle(() => {
    this.apiClient.emit(taskReporterApi.taskChanged, this.toTaskData());
  }, 16);
}
