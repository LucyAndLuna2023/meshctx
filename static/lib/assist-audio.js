// Capture only after a local speech session is granted. Send 80 ms blocks of PCM16.
class AssistCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.index = 0;
    this.buffer = new Int16Array(1280);
    this.active = false;
  }
  process(inputs) {
    const data = inputs[0][0];
    if (!data) return true;
    let power = 0;
    for (const sample of data) {
      power += sample * sample;
      this.buffer[this.index++] = Math.round(Math.max(-1,Math.min(1,sample))*32767);
      if (this.index === this.buffer.length) {
        this.port.postMessage(this.buffer.buffer, [this.buffer.buffer]);
        this.buffer = new Int16Array(1280);
        this.index = 0;
      }
    }
    const active = power > data.length * 0.0004;
    if (active && !this.active) this.port.postMessage("speech");
    this.active = active;
    return true;
  }
}
registerProcessor("assist-capture", AssistCapture);
