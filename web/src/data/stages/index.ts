import type { StageDef } from '../../core/types';
import { STAGE_01 } from './stage01';
import { STAGE_SISHUI } from './sishui';
import { STAGE_HULAO } from './hulao';
import { STAGE_DONGZHUO_CHASE } from './dongzhuo-chase';
import { STAGE_QINGZHOU } from './qingzhou';
import { STAGE_XUZHOU } from './xuzhou';

/** Chapter 1 campaign order (branching is resolved by Campaign.resolveNextStage). */
export const STAGES: StageDef[] = [
  STAGE_01,
  STAGE_SISHUI,
  STAGE_HULAO,
  STAGE_DONGZHUO_CHASE,
  STAGE_QINGZHOU,
  STAGE_XUZHOU,
];

export function getStage(id: string): StageDef {
  const stage = STAGES.find((entry) => entry.id === id);
  if (!stage) throw new Error(`Unknown stage "${id}"`);
  return stage;
}

export function getStageIndex(id: string): number {
  return STAGES.findIndex((entry) => entry.id === id);
}
