// The browser can deliver 60 animation callbacks a second while the GPU is
// still working on frames several mouse positions behind the current one.
export class LockedFrameBudget {
  private samples = 0
  private slow = 0
  private busy = 0
  private stalled = 0
  private useFences = true
  private readonly pending: WebGLSync[] = []
  limit = Infinity

  private readonly gl?: WebGL2RenderingContext
  constructor(gl?: WebGL2RenderingContext) {
    this.gl = gl
  }

  reset() {
    this.samples = this.slow = this.busy = 0
    this.limit = Infinity
    this.resetFences(true)
  }

  private resetFences(enabled: boolean) {
    this.stalled = 0
    this.useFences = enabled
    for (const fence of this.pending) this.gl?.deleteSync(fence)
    this.pending.length = 0
  }

  // Poll without waiting. At most two world frames may be pending. A single
  // buffer would force many 60 Hz displays down to 30 world updates per second.
  begin(seconds: number, pixelRatio: number) {
    const gl = this.gl
    if (gl && this.useFences) {
      while (this.pending.length) {
        const fence = this.pending[0]
        const result = gl.clientWaitSync(fence, 0, 0)
        if (result === gl.TIMEOUT_EXPIRED) break
        if (result === gl.WAIT_FAILED) {
          this.resetFences(false)
          break
        }
        gl.deleteSync(fence)
        this.pending.shift()
      }
    }
    this.observe(seconds, pixelRatio)
    this.stalled = this.pending.length < 2 ? 0 : this.stalled + seconds
    // A stuck fence must never suppress the battlefield indefinitely.
    // Fall back to normal browser scheduling until the next reset.
    if (this.stalled >= 0.15) this.resetFences(false)
    return this.pending.length < 2
  }

  submitted() {
    const gl = this.gl
    if (!gl || !this.useFences) return
    const fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0)
    if (fence) this.pending.push(fence)
    else this.resetFences(false)
  }

  observe(seconds: number, pixelRatio: number) {
    if (pixelRatio <= 1 || seconds <= 0 || seconds >= 0.1) return
    if (seconds > 0.02 || this.pending.length === 2) this.slow++
    if (this.pending.length) this.busy++
    if (++this.samples < 36) return
    // Also react when nearly every previous frame is still in flight. Leave
    // lights, shadows and UI intact, and never downscale past one CSS pixel.
    if (this.slow >= 9 || this.busy >= 31) this.limit = Math.max(1, pixelRatio * 0.75)
    this.samples = this.slow = this.busy = 0
  }
}
