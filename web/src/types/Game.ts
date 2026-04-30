import type { MapData } from './Map';
import type { General, Unit } from './Unit';
import type { GameEvent } from './Event';

export interface Campaign {
    id: string;
    name: string;
    map_id: string;
    dialogue_intro: string;
    dialogue_outro: string;
    units: any[];
    win_condition: { type: string; target: string };
    loss_condition: { type: string; target: string };
}

export interface Chapter {
    id: string;
    name: string;
    description: string;
    campaigns: string[]; // List of campaign IDs
}

export interface GameState {
    current_map: MapData;
    player_units: General[];
    enemy_units: Unit[];
    turn: number;
    alignment: number;
    events: GameEvent[];
    current_chapter_id: string;
    current_campaign_id: string;
}
