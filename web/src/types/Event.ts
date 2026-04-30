export interface EventTrigger {
    [key: string]: any;
}

export interface EventAction {
    [key: string]: any;
}

export interface GameEvent {
    id: string;
    trigger: EventTrigger;
    actions: EventAction[];
}
