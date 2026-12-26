/** Highest btArea with its own library (MShare.pas:174 g_WObjectArr: array[0..14]). */
export const MAX_OBJECT_AREA = 14;

/** MShare.pas:783-800 GetObjs: btArea 0 -> Objects, n -> Objects{n+1}; an area outside 0..14 uses Objects (line 789). */
export function objectLibName(area: number): string {
  return area <= 0 || area > MAX_OBJECT_AREA ? 'objects' : `objects${area + 1}`;
}
