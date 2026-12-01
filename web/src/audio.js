// Web Audio API synthesizer: Halal Duff percussion loop + all game SFX

class SoundManager {
  constructor() {
    this.ctx = null;
    this.enabled = true;
    this.duffTimer = null;
    this.duffStep = 0;
  }

  ensureContext() {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) this.ctx = new AudioCtx();
    }
    if (this.ctx && this.ctx.state === "suspended") {
      this.ctx.resume();
    }
    return this.ctx;
  }

  toggle() {
    this.enabled = !this.enabled;
    if (!this.enabled) {
      this.stopDuff();
    }
    return this.enabled;
  }

  _tone(f0, f1, dur, vol = 0.25, type = "sine", delay = 0) {
    if (!this.enabled) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    const t0 = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(f0, t0);
    osc.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t0 + dur);
    gain.gain.setValueAtTime(0.001, t0);
    gain.gain.linearRampToValueAtTime(vol, t0 + 0.008);
    gain.gain.exponentialRampToValueAtTime(0.001, t0 + dur);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(t0);
    osc.stop(t0 + dur + 0.02);
  }

  _noise(dur, vol = 0.22, delay = 0) {
    if (!this.enabled) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    const len = Math.max(1, Math.floor(ctx.sampleRate * dur));
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < len; i++) {
      data[i] = (Math.random() * 2 - 1) * (1 - i / len);
    }
    const src = ctx.createBufferSource();
    src.buffer = buf;
    const gain = ctx.createGain();
    gain.gain.value = vol;
    src.connect(gain);
    gain.connect(ctx.destination);
    src.start(ctx.currentTime + delay);
  }

  play(name) {
    if (!this.enabled) return;
    switch (name) {
      case "reveal":
        this._tone(340, 460, 0.05, 0.09, "sine");
        break;
      case "jump":
        this._tone(240, 520, 0.11, 0.16, "sine");
        break;
      case "dash":
        this._noise(0.12, 0.18);
        this._tone(520, 180, 0.12, 0.12, "triangle");
        break;
      case "shoot":
        this._noise(0.06, 0.22);
        this._tone(240, 65, 0.08, 0.20, "square");
        break;
      case "collect":
        this._tone(523, 523, 0.07, 0.20, "sine", 0);
        this._tone(659, 659, 0.07, 0.20, "sine", 0.07);
        this._tone(784, 784, 0.13, 0.22, "sine", 0.14);
        break;
      case "powerup":
        this._tone(440, 880, 0.09, 0.20, "sine", 0);
        this._tone(660, 1240, 0.14, 0.22, "sine", 0.08);
        break;
      case "trap_arm":
        this._tone(780, 980, 0.08, 0.22, "square", 0);
        this._tone(780, 980, 0.08, 0.22, "square", 0.10);
        break;
      case "dodge":
        this._tone(587, 880, 0.11, 0.18, "sine");
        break;
      case "trap":
        this._tone(260, 95, 0.22, 0.26, "square");
        break;
      case "hurt":
        this._tone(160, 55, 0.24, 0.30, "square");
        break;
      case "enemy_spawn":
        this._tone(330, 330, 0.10, 0.22, "square", 0);
        this._tone(220, 220, 0.18, 0.24, "square", 0.11);
        break;
      case "enemy_roar":
        this._tone(115, 55, 0.26, 0.28, "sawtooth", 0);
        this._tone(92, 46, 0.26, 0.26, "square", 0.06);
        break;
      case "enemy_hit":
        this._noise(0.08, 0.18);
        this._tone(480, 180, 0.08, 0.15, "triangle");
        break;
      case "enemy_kill":
        this._tone(420, 140, 0.09, 0.22, "square", 0);
        this._tone(680, 980, 0.12, 0.20, "sine", 0.08);
        break;
      case "tick":
        this._tone(1100, 950, 0.05, 0.14, "sine");
        break;
      case "level_up":
        this._tone(440, 440, 0.08, 0.20, "sine", 0);
        this._tone(554, 554, 0.08, 0.20, "sine", 0.08);
        this._tone(659, 880, 0.16, 0.24, "sine", 0.16);
        break;
      case "win":
        this._tone(523, 523, 0.09, 0.22, "sine", 0);
        this._tone(659, 659, 0.09, 0.22, "sine", 0.09);
        this._tone(784, 784, 0.09, 0.22, "sine", 0.18);
        this._tone(1046, 1046, 0.26, 0.26, "sine", 0.27);
        break;
      case "lose":
        this._tone(392, 370, 0.14, 0.22, "square", 0);
        this._tone(311, 293, 0.14, 0.22, "square", 0.15);
        this._tone(247, 175, 0.26, 0.25, "square", 0.30);
        break;
    }
  }

  _playDuffHit(isDum, amp) {
    if (!this.enabled) return;
    const ctx = this.ensureContext();
    if (!ctx) return;
    const t0 = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    if (isDum) {
      osc.frequency.setValueAtTime(115, t0);
      osc.frequency.exponentialRampToValueAtTime(62, t0 + 0.16);
      gain.gain.setValueAtTime(0.001, t0);
      gain.gain.linearRampToValueAtTime(amp, t0 + 0.008);
      gain.gain.exponentialRampToValueAtTime(0.001, t0 + 0.22);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + 0.24);
    } else {
      osc.frequency.setValueAtTime(240, t0);
      osc.frequency.exponentialRampToValueAtTime(150, t0 + 0.08);
      gain.gain.setValueAtTime(0.001, t0);
      gain.gain.linearRampToValueAtTime(amp, t0 + 0.005);
      gain.gain.exponentialRampToValueAtTime(0.001, t0 + 0.10);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + 0.11);
    }
  }

  startDuff() {
    if (this.duffTimer || !this.enabled) return;
    this.ensureContext();
    // 8-beat Halal Duff percussion pattern at 250ms per step
    const pattern = [
      [true, 0.14],
      [false, 0.07],
      [false, 0.09],
      [true, 0.11],
      [true, 0.14],
      [false, 0.08],
      [false, 0.09],
      [false, 0.07],
    ];
    this.duffTimer = setInterval(() => {
      if (!this.enabled) return;
      const [isDum, amp] = pattern[this.duffStep % pattern.length];
      this._playDuffHit(isDum, amp);
      this.duffStep++;
    }, 250);
  }

  stopDuff() {
    if (this.duffTimer) {
      clearInterval(this.duffTimer);
      this.duffTimer = null;
    }
  }
}

export const sound = new SoundManager();
