import { ProjectAssetBaseConfig, ProjectManifest } from "shared/project.types";
import { AsyncSingleEventEmitter } from "utils/singleEventEmitter";
import { ProjectRuntime } from "./runtime/project-runtime";
import { ProjectStateRuntime } from "./runtime/project-state-runtime";
import { IFsEntry } from "../common/project.types";
import { IAssetRuntime } from "./asset/asset-runtime";

export namespace ProjectEvents {
  export const Created = new AsyncSingleEventEmitter<ProjectStateRuntime>();
  export const Opened = new AsyncSingleEventEmitter<ProjectStateRuntime>();

  
  export const Hydrated = new AsyncSingleEventEmitter<IFsEntry>();

  
  export const FsEntryUpdated = new AsyncSingleEventEmitter<FsEntryUpdatedEvent>();
  export type FsEntryUpdatedEvent = { fsEntry: IFsEntry, entryPath: string };

  
  export const AfterCreated = new AsyncSingleEventEmitter<AfterCreatedEvent>();
  export type AfterCreatedEvent = { fsEntry: IFsEntry, entryPath: string };

  
  export const AfterRenamed = new AsyncSingleEventEmitter<AfterRenamedEvent>();
  export type AfterRenamedEvent = { fsEntry: IFsEntry, entryPath: string, oldEntryPath: string };

  /**
   * Fires after filesystem entry gets deleted
   */
  export const AfterDeleted = new AsyncSingleEventEmitter<AfterDeletedEvent>();
  export type AfterDeletedEvent = { oldEntryPath: string };
}
