import type { StageDef } from '../../core/types';
import { STAGE_01 } from './stage01';

export const STAGES: StageDef[] = [STAGE_01];

export function getStage(id: string): StageDef {
  const stage = STAGES.find((entry) => entry.id === id);
  if (!stage) throw new Error(`Unknown stage "${id}"`);
  return stage;
}

export function getStageIndex(id: string): number {
  return STAGES.findIndex((entry) => entry.id === id);
}
