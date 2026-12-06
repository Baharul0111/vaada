// Voice path: browser talks directly to Gemini Live with a single-use ephemeral token minted by the server.
// Tool calls are forwarded to the server (/api/tools/{name}); the API key never reaches the browser.
const GENAI_URL = "https://esm.sh/@google/genai@3.4.0/web";

function b64FromBuffer(buf) {
  const bytes = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
function pcm16ToFloat(b64) {
  const bin = atob(b64);
  const n = bin.length >> 1;
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let v = bin.charCodeAt(2 * i) | (bin.charCodeAt(2 * i + 1) << 8);
    if (v >= 0x8000) v -= 0x10000;
    out[i] = v / 0x8000;
  }
  return out;
}

export class VoiceSession {
  constructor(hooks) {
    this.h = hooks;
    this.active = false;
    this.talking = false;
    this.metrics = { latencies: [], toolCalls: [], userTurns: [], botTurns: [] };
    window.vaadaVoice = this;
  }

  toggle() { return this.active ? this.stop("Voice session ended.") : this.start(); }
  setTalking(v) { this.talking = v; if (this.active) this.h.setOrb(v ? "live" : "live", v ? "Listening…" : "Hold the orb or Space to talk"); }

  async start() {
    if (this.starting) return;
    this.starting = true;
    this.h.setOrb("connecting", "Connecting to Gemini Live…");
    let tok;
    try {
      const r = await fetch("/api/live-token", { credentials: "same-origin" });
      tok = await r.json();
      if (!r.ok) throw new Error(tok.error || "Voice is unavailable right now. Please type instead.");
    } catch (e) {
      this.starting = false;
      this.h.setOrb(null, e.message);
      this.h.addMsg("sys", e.message);
      return;
    }
    this.tok = tok;
    try {
      const { GoogleGenAI, Modality } = await import(GENAI_URL);
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      this.micCtx = new AudioContext();
      await this.micCtx.audioWorklet.addModule("/static/audio-worklets/capture.js");
      this.playCtx = new AudioContext({ sampleRate: 24000 });
      this.nextTime = 0;
      this.sources = new Set();
      const ai = new GoogleGenAI({ apiKey: tok.token, httpOptions: { apiVersion: "v1alpha" } });
      this.session = await ai.live.connect({
        model: tok.model,
        config: { responseModalities: [Modality.AUDIO] },
        callbacks: {
          onopen: () => {},
          onmessage: (m) => this.onMessage(m),
          onerror: (e) => { this.h.addMsg("sys", "Voice connection error: " + (e.message || "unknown")); },
          onclose: (e) => { if (this.active) this.stop(e?.reason ? `Voice session closed: ${e.reason}` : "Voice session closed."); },
        },
      });
      const src = this.micCtx.createMediaStreamSource(this.stream);
      this.node = new AudioWorkletNode(this.micCtx, "vaada-capture");
      this.node.port.onmessage = (ev) => this.onMic(ev.data);
      src.connect(this.node);
      this.active = true;
      this.starting = false;
      this.userText = "";
      this.lastRole = null;
      this.h.setOrb("live", this.h.handsFree() ? "Listening… (click the orb to stop)" : "Hold the orb or Space to talk");
      this.h.addMsg("sys", `Voice on · ${tok.model} · max ${Math.round(tok.max_seconds / 60)} min`);
      this.timer = setTimeout(() => this.stop("3-minute voice limit reached (free tier). Press the mic to start again."), tok.max_seconds * 1000);
    } catch (e) {
      this.starting = false;
      const msg = /Permission|NotAllowed/i.test(String(e)) ? "Microphone permission was denied. You can type instead." : "Voice could not start: " + (e.message || e);
      await this.cleanup(e && /model|not found|unsupported/i.test(String(e)) ? tok.model : null);
      this.h.setOrb(null, msg);
      this.h.addMsg("sys", msg);
    }
  }

  onMic(buf) {
    if (!this.active || !this.session) return;
    const pcm = new Int16Array(buf);
    let sum = 0;
    for (let i = 0; i < pcm.length; i++) sum += pcm[i] * pcm[i];
    const rms = Math.sqrt(sum / pcm.length);
    const now = performance.now();
    if (rms > 700) { this.speaking = true; this.lastLoud = now; }
    else if (this.speaking && now - this.lastLoud > 250) { this.speaking = false; this.speechEndAt = this.lastLoud; this.awaitAudio = true; }
    if (!this.h.handsFree() && !this.talking) return;
    try { this.session.sendRealtimeInput({ audio: { data: b64FromBuffer(buf), mimeType: "audio/pcm;rate=16000" } }); } catch { /* closed */ }
  }

  bubble(role, text) {
    if (this.lastRole !== role || !this.cur) {
      this.cur = this.h.addMsg(role === "user" ? "user" : "bot", "", role === "user" ? "spoken" : "Vaada (voice)");
      this.curText = "";
      this.lastRole = role;
      if (role === "user") this.userText = "";
    }
    this.curText += text;
    if (role === "user") this.userText += text;
    this.cur.firstChild.nodeValue = this.curText;
    this.cur.parentElement.scrollTop = 1e9;
  }

  onMessage(m) {
    const sc = m.serverContent;
    if (m.toolCall) this.onToolCall(m.toolCall);
    if (!sc) return;
    if (sc.inputTranscription?.text) this.bubble("user", sc.inputTranscription.text);
    if (sc.outputTranscription?.text) this.bubble("bot", sc.outputTranscription.text);
    if (sc.interrupted) { this.flushAudio(); this.h.setOrb("live", "Interrupted — listening"); }
    for (const p of sc.modelTurn?.parts || []) {
      if (p.inlineData?.data) this.play(p.inlineData.data);
    }
    if (sc.turnComplete) {
      if (this.lastRole === "bot") this.metrics.botTurns.push(this.curText);
      this.lastRole = this.lastRole === "bot" ? null : this.lastRole;
    }
  }

  play(b64) {
    const now = performance.now();
    if (this.awaitAudio && this.speechEndAt) {
      const ms = now - this.speechEndAt;
      this.awaitAudio = false;
      this.metrics.latencies.push(Math.round(ms));
      this.h.onLatency?.(ms);
    }
    const data = pcm16ToFloat(b64);
    const buf = this.playCtx.createBuffer(1, data.length, 24000);
    buf.copyToChannel(data, 0);
    const node = this.playCtx.createBufferSource();
    node.buffer = buf;
    node.connect(this.playCtx.destination);
    const t = Math.max(this.playCtx.currentTime + 0.02, this.nextTime);
    node.start(t);
    this.nextTime = t + buf.duration;
    this.sources.add(node);
    this.h.setOrb("speaking", "Vaada is speaking… (talk to interrupt)");
    node.onended = () => {
      this.sources.delete(node);
      if (!this.sources.size && this.active) this.h.setOrb("live", this.h.handsFree() ? "Listening…" : "Hold the orb or Space to talk");
    };
  }

  flushAudio() {
    for (const s of this.sources || []) { try { s.stop(); } catch { /* done */ } }
    this.sources?.clear();
    this.nextTime = 0;
  }

  async onToolCall(tc) {
    const responses = [];
    for (const fc of tc.functionCalls || []) {
      this.metrics.toolCalls.push(fc.name);
      let result;
      try {
        const r = await fetch(`/api/tools/${encodeURIComponent(fc.name)}`, {
          method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ args: fc.args || {}, user_said: this.userText || "" }),
        });
        result = await r.json();
        if (r.status === 429) result = { error: result.error || "The free quota is busy; ask the user to try again in a minute." };
      } catch (e) { result = { error: "Tool failed: " + e.message }; }
      responses.push({ id: fc.id, name: fc.name, response: { result } });
    }
    try { this.session.sendToolResponse({ functionResponses: responses }); } catch { /* closed */ }
    if ((tc.functionCalls || []).some((f) => /confirm|skip|propose|draft|replan|reminder/.test(f.name))) this.h.onAction?.();
  }

  say(text) {
    if (!this.active) return;
    try { this.session.sendRealtimeInput({ text }); } catch { /* closed */ }
  }

  async cleanup(failedModel = null) {
    clearTimeout(this.timer);
    this.active = false;
    try { this.session?.close(); } catch { /* closed */ }
    this.session = null;
    this.stream?.getTracks().forEach((t) => t.stop());
    try { await this.micCtx?.close(); } catch { /* closed */ }
    this.flushAudio();
    try { await this.playCtx?.close(); } catch { /* closed */ }
    if (this.tok?.voice_session_id) {
      fetch("/api/live-end", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ voice_session_id: this.tok.voice_session_id, model_failed: failedModel }) }).catch(() => {});
    }
    this.tok = null;
  }

  async stop(msg) {
    await this.cleanup();
    this.h.setOrb(null, msg || "Press the mic to talk.");
    if (msg) this.h.addMsg("sys", msg);
  }
}
