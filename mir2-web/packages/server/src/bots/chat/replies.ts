// Not Delphi: what the bots answer when they hear a line (user request 2026-12-02: conversations). A bot line comes
// with its kind (lines.ts), a human line only with its text (keywords). The manager picks the nearby bots that
// answer and when.
import type { Vars } from './engine';
import type { ChatKind } from './lines';

/** A line a bot heard: its text, and for a bot line its kind and facts. */
export interface Heard {
  text: string;
  human: boolean;
  kind?: ChatKind;
  vars?: Vars;
}

/** An answer: its kind and facts, the chance (0..100) that each nearby bot answers, and at most how many do. */
export interface Answer {
  kind: ChatKind;
  vars: Vars;
  chance: number;
  max: number;
}

/** Replies to the kinds of bot lines. */
const BOT_REACTIONS: Partial<Record<ChatKind, { kind: ChatKind; chance: number; max: number }>> = {
  level: { kind: 'reactLevel', chance: 20, max: 1 },
  levelBig: { kind: 'reactLevel', chance: 60, max: 2 },
  rareDrop: { kind: 'reactDrop', chance: 50, max: 2 },
  bossKill: { kind: 'reactDrop', chance: 40, max: 2 },
  dead: { kind: 'reactDeath', chance: 15, max: 1 },
  greet: { kind: 'reactGreet', chance: 35, max: 1 },
  askParty: { kind: 'answerParty', chance: 35, max: 2 },
  idleChatty: { kind: 'reactLaugh', chance: 5, max: 1 },
};

/** Keyword replies to human lines, tried in order. */
const HUMAN_RULES: readonly { re: RegExp; kind: ChatKind; chance: number; max: number }[] = [
  { re: /(怎么走|怎么去|在哪|在哪里|咋走|咋去)/, kind: 'answerRoute', chance: 100, max: 1 },
  { re: /(组队|组个队|带我|带带|一起打|一起练)/, kind: 'answerParty', chance: 70, max: 2 },
  { re: /(药|太阳水).*(卖|买|多少|价)|(卖|买|多少|价).*(药|太阳水)/, kind: 'answerPotion', chance: 80, max: 1 },
  { re: /(几点|什么时间|啥时候了)/, kind: 'answerTime', chance: 80, max: 1 },
  { re: /(这是哪|这是什么地方|这是啥地方|这里是哪)/, kind: 'answerWhere', chance: 80, max: 1 },
  { re: /(几级|多少级|什么等级)/, kind: 'answerLevel', chance: 70, max: 2 },
  { re: /(谢谢|多谢|3q|thx|thanks)/i, kind: 'answerThanks', chance: 60, max: 1 },
  { re: /(恭喜|666|厉害|牛)/, kind: 'reactLaugh', chance: 25, max: 1 },
  { re: /(升级了|升了|级了)/, kind: 'reactLevel', chance: 60, max: 2 },
  { re: /(你好|大家好|嗨|hi|hello|在吗|早上好|晚上好)/i, kind: 'reactGreet', chance: 70, max: 2 },
  { re: /(哈哈|嘿嘿|233|hhh|笑死)/i, kind: 'reactLaugh', chance: 30, max: 1 },
];

/**
 * The answer to a heard say or shout (null = nobody answers). `mapIn(text)` finds a map title named in a human
 * line (for 怎么走 questions).
 */
export function answerFor(h: Heard, mapIn: (text: string) => string | undefined): Answer | null {
  if (!h.human) {
    if (h.kind === 'askRoute' && h.vars?.askMap) return { kind: 'answerRoute', vars: { askMap: h.vars.askMap }, chance: 70, max: 1 };
    const r = h.kind ? BOT_REACTIONS[h.kind] : undefined;
    return r ? { kind: r.kind, vars: {}, chance: r.chance, max: r.max } : null;
  }
  for (const rule of HUMAN_RULES) {
    if (!rule.re.test(h.text)) continue;
    if (rule.kind === 'answerRoute') {
      const askMap = mapIn(h.text);
      if (!askMap) continue;
      return { kind: 'answerRoute', vars: { askMap }, chance: rule.chance, max: rule.max };
    }
    return { kind: rule.kind, vars: {}, chance: rule.chance, max: rule.max };
  }
  return null;
}

/** The kind of a bot's whisper reply to a human. */
export function whisperKind(text: string): ChatKind {
  if (/(你好|在吗|嗨|hi|hello)/i.test(text)) return 'whisperHello';
  if (/(组队|一起|带我|带带)/.test(text)) return 'whisperParty';
  if (/(卖|买|多少钱|价|收)/.test(text)) return 'whisperTrade';
  if (/(在哪|哪里|几级|干嘛|做什么|干什么)/.test(text)) return 'whisperBusy';
  return 'whisperDefault';
}
