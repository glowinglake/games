// Browser WebSocket to the game server. One binary message = one batch (spec section 5).
import { decodeBatch, encodeBatch, type GameMessage } from '@mir2/shared/protocol/codec';

/** Same host as the page; Vite proxies /ws to the game server in dev (vite.config.ts). */
export function defaultServerUrl(): string {
  return `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`;
}

export class Connection {
  onMessage: (m: GameMessage) => void = () => {};
  onClose: () => void = () => {};

  private constructor(private readonly ws: WebSocket) {
    ws.binaryType = 'arraybuffer';
    ws.addEventListener('message', (e) => {
      if (!(e.data instanceof ArrayBuffer)) return;
      for (const m of decodeBatch(new Uint8Array(e.data))) this.onMessage(m);
    });
    ws.addEventListener('close', () => this.onClose());
  }

  static open(url = defaultServerUrl()): Promise<Connection> {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(url);
      ws.addEventListener('open', () => resolve(new Connection(ws)), { once: true });
      ws.addEventListener('error', () => reject(new Error(`cannot connect to ${url}`)), { once: true });
    });
  }

  send(...msgs: GameMessage[]): void {
    if (this.ws.readyState === WebSocket.OPEN) this.ws.send(encodeBatch(msgs));
  }

  close(): void {
    this.ws.close();
  }
}
