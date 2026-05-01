import type { SaveSlot, SerializableGameState } from '../types/Game';
import type { Unit, UnitActionState, UnitOwner } from '../types/Unit';

const SAVE_PREFIX = 'ccz-save:';

interface StoredSave {
    savedAt: string;
    state: SerializableGameState;
}

const slotKey = (slotName: string): string => `${SAVE_PREFIX}${slotName.trim()}`;

const getLocalStorage = (): Storage | null => {
    if (typeof window === 'undefined') return null;

    try {
        return window.localStorage ?? null;
    } catch {
        return null;
    }
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
    typeof value === 'object' && value !== null;

const isStringArray = (value: unknown): value is string[] =>
    Array.isArray(value) && value.every((entry) => typeof entry === 'string');

const isPosition = (value: unknown): value is [number, number] =>
    Array.isArray(value) &&
    value.length === 2 &&
    value.every((entry) => typeof entry === 'number' && Number.isFinite(entry));

const unitOwners: UnitOwner[] = ['player', 'enemy'];
const actionStates: UnitActionState[] = ['not_yet', 'selected', 'moved_pending', 'attack_pending', 'done'];

const isUnit = (value: unknown): value is Unit => {
    if (!isRecord(value) || !isRecord(value.stats)) return false;

    return (
        typeof value.id === 'string' &&
        typeof value.name === 'string' &&
        typeof value.classType === 'string' &&
        typeof value.stats.hp === 'number' &&
        (value.stats.maxHp === undefined || typeof value.stats.maxHp === 'number') &&
        typeof value.stats.mp === 'number' &&
        (value.stats.maxMp === undefined || typeof value.stats.maxMp === 'number') &&
        typeof value.stats.attack === 'number' &&
        typeof value.stats.defense === 'number' &&
        typeof value.stats.move === 'number' &&
        typeof value.level === 'number' &&
        typeof value.exp === 'number' &&
        isStringArray(value.equipment) &&
        isPosition(value.position) &&
        unitOwners.includes(value.owner as UnitOwner) &&
        actionStates.includes(value.actionState as UnitActionState) &&
        (value.loyalty === undefined || typeof value.loyalty === 'number') &&
        (value.skills === undefined || isStringArray(value.skills))
    );
};

const isSerializableGameState = (value: unknown): value is SerializableGameState => {
    if (!isRecord(value)) return false;

    return (
        typeof value.currentChapterId === 'string' &&
        isStringArray(value.visitedChapters) &&
        isStringArray(value.unlockedChapters) &&
        typeof value.coins === 'number' &&
        Array.isArray(value.playerUnits) &&
        value.playerUnits.every(isUnit) &&
        Array.isArray(value.enemyUnits) &&
        value.enemyUnits.every(isUnit) &&
        unitOwners.includes(value.turnPhase as UnitOwner) &&
        typeof value.gridCurrentTurn === 'number' &&
        typeof value.message === 'string'
    );
};

const isStoredSave = (value: unknown): value is StoredSave =>
    isRecord(value) &&
    typeof value.savedAt === 'string' &&
    isSerializableGameState(value.state);

export const listSaveSlots = (): SaveSlot[] => {
    const localStorage = getLocalStorage();
    if (!localStorage) return [];

    const slots: SaveSlot[] = [];
    const keys = Array.from({ length: localStorage.length }, (_, index) => localStorage.key(index));
    for (const key of keys) {
        if (!key?.startsWith(SAVE_PREFIX)) continue;

        const raw = localStorage.getItem(key);
        if (!raw) continue;

        try {
            const parsed = JSON.parse(raw) as unknown;
            if (!isStoredSave(parsed)) {
                localStorage.removeItem(key);
                continue;
            }

            slots.push({
                name: key.slice(SAVE_PREFIX.length),
                savedAt: parsed.savedAt,
            });
        } catch {
            localStorage.removeItem(key);
        }
    }

    return slots.sort((a, b) => b.savedAt.localeCompare(a.savedAt));
};

export const loadSaveSlot = (slotName: string): SerializableGameState | null => {
    const localStorage = getLocalStorage();
    if (!localStorage) return null;

    const raw = localStorage.getItem(slotKey(slotName));
    if (!raw) return null;

    try {
        const parsed = JSON.parse(raw) as unknown;
        if (!isStoredSave(parsed)) {
            localStorage.removeItem(slotKey(slotName));
            return null;
        }
        return parsed.state;
    } catch {
        localStorage.removeItem(slotKey(slotName));
        return null;
    }
};

export const saveToSlot = (slotName: string, state: SerializableGameState): SaveSlot => {
    const normalizedName = slotName.trim();
    const savedAt = new Date().toISOString();
    const localStorage = getLocalStorage();
    if (!localStorage || !normalizedName) {
        return { name: normalizedName, savedAt };
    }

    const stored: StoredSave = { savedAt, state };
    localStorage.setItem(slotKey(normalizedName), JSON.stringify(stored));
    return { name: normalizedName, savedAt };
};
