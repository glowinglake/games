// Scripted WebSocket client for simulation tests.
import WebSocket from 'ws';
import { decodeBatch, encodeBatch, type GameMessage } from '@mir2/shared/protocol/codec';

export class FakeClient {
  readonly received: GameMessage[] = [];
  readonly closed: Promise<void>;
  private waiters: (() => void)[] = [];

  private constructor(private readonly ws: WebSocket) {
    this.closed = new Promise((resolve) => ws.once('close', () => resolve()));
    ws.on('message', (data) => {
      const buf = data as Buffer;
      for (const m of decodeBatch(new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength))) this.received.push(m);
      for (const w of this.waiters.splice(0)) w();
    });
  }

  static connect(url: string): Promise<FakeClient> {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(url);
      ws.once('open', () => resolve(new FakeClient(ws)));
      ws.once('error', reject);
    });
  }

  send(...msgs: GameMessage[]): void {
    this.ws.send(encodeBatch(msgs));
  }

  sendRaw(bytes: Uint8Array): void {
    this.ws.send(bytes);
  }

  /** Removes and returns the first received message that matches; waits up to timeoutMs. */
  async take(match: (m: GameMessage) => boolean, timeoutMs = 3000): Promise<GameMessage> {
    const deadline = Date.now() + timeoutMs;
    for (;;) {
      const i = this.received.findIndex(match);
      if (i >= 0) return this.received.splice(i, 1)[0];
      const left = deadline - Date.now();
      if (left <= 0) {
        throw new Error(`no matching message within ${timeoutMs} ms; waiting idents: ${this.received.map((m) => m.ident).join(',')}`);
      }
      await new Promise<void>((resolve) => {
        const t = setTimeout(resolve, left);
        this.waiters.push(() => {
          clearTimeout(t);
          resolve();
        });
      });
    }
  }

  close(): Promise<void> {
    if (this.ws.readyState !== WebSocket.CLOSED) this.ws.close();
    return this.closed;
  }
}
