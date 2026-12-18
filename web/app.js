/* JARVIS Lite: the window. Talks to jarvis.py on this computer only. */
import { Core, Sound } from "/core.js";

const $ = id => document.getElementById(id);
const saved = JSON.parse(localStorage.getItem("jarvis-lite") || "{}");
const state = {
  mode: saved.mode || "jarvis",
  speak: saved.speak ?? true,
  handsfree: false, // never on by itself: the user turns listening on
  modes: {},
  name: "JARVIS",
  history: [],
  busy: false,
};
const save = () => localStorage.setItem("jarvis-lite", JSON.stringify({ mode: state.mode, speak: state.speak }));

/* ---------------------------------------------------------------- the core */
const core = new Core($("core"));
let sound = null;
requestAnimationFrame(function frame(ms) { core.draw(ms); requestAnimationFrame(frame); });

/* ---------------------------------------------------------------- modes */
function setMode(mode, announce = false) {
  if (!state.modes[mode]) mode = "jarvis";
  state.mode = mode;
  const { colour, title } = state.modes[mode];
  globalThis.coreColour = colour;
  document.documentElement.style.setProperty("--c", colour);
  $("name").textContent = mode === "jarvis" ? state.name : title;
  document.title = $("name").textContent;
  for (const b of $("modes").children) b.setAttribute("aria-pressed", b.dataset.mode === mode);
  core.pulse = 1;
  save();
  if (announce) sound?.step();
}

/* ---------------------------------------------------------------- talking */
const VOICE = { jarvis: { pitch: .95, rate: 1.03 }, ultron: { pitch: .55, rate: .92 }, vision: { pitch: 1, rate: .97 } };
let voices = [];
const loadVoices = () => { voices = speechSynthesis.getVoices(); };
if ("speechSynthesis" in window) { loadVoices(); speechSynthesis.onvoiceschanged = loadVoices; }

function pickVoice() {
  const en = voices.filter(v => /^en/i.test(v.lang));
  const like = [/Ryan|Thomas|George|Daniel|UK English Male|Arthur/i, /en-GB/i, /Male|Guy|David|Mark/i];
  for (const r of like) { const v = en.find(v => r.test(v.name) || r.test(v.lang)); if (v) return v; }
  return en[0] || voices[0];
}

let speaking = 0;
function say(text) {
  if (!state.speak || !("speechSynthesis" in window) || !text.trim()) return;
  const u = new SpeechSynthesisUtterance(text.replace(/[*_#`>]/g, ""));
  const v = pickVoice();
  if (v) u.voice = v;
  Object.assign(u, VOICE[state.mode] || VOICE.jarvis);
  u.onstart = () => { speaking++; pauseEars(); };
  u.onboundary = () => { core.talk = 1; };
  u.onend = u.onerror = () => { speaking = Math.max(0, speaking - 1); if (!speaking) resumeEars(); };
  speechSynthesis.speak(u);
}
setInterval(() => { core.talk *= .82; if (speaking) core.talk = Math.max(core.talk, .25 + .25 * Math.random()); }, 60);

/* Speaks a streaming answer sentence by sentence, so the first words come early. */
function speaker() {
  let done = 0;
  return (text, final) => {
    const rest = text.slice(done);
    const m = final ? [rest] : rest.match(/^[\s\S]*?[.!?](?=\s)/);
    if (m && m[0].trim()) { say(m[0]); done += m[0].length; }
  };
}

/* ---------------------------------------------------------------- the log */
function add(kind, text = "") {
  const d = document.createElement("div");
  d.className = "msg " + kind;
  if (kind.startsWith("ai")) d.dataset.who = $("name").textContent;
  d.textContent = text;
  $("log").append(d);
  $("log").scrollTop = $("log").scrollHeight;
  return d;
}
const status = text => { $("status").textContent = text || ""; };

/* ---------------------------------------------------------------- asking */
async function ask(text) {
  text = text.trim();
  if (!text || state.busy) return;
  state.busy = true;
  add("user", text);
  speechSynthesis?.cancel();
  const box = add("ai", "…");
  core.pulse = 1;
  try {
    const r = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, mode: state.mode, history: state.history }),
    });
    if (!r.ok) throw new Error("JARVIS answered " + r.status);
    if ((r.headers.get("Content-Type") || "").startsWith("application/json")) {
      const a = await r.json();
      if (a.mode) setMode(a.mode, true);
      box.dataset.who = $("name").textContent;
      if (a.clear) { state.history = []; $("log").replaceChildren(box); }
      box.textContent = a.reply;
      if (a.error) box.classList.add("err");
      say(a.reply);
      return;
    }
    const reader = r.body.getReader(), dec = new TextDecoder(), talk = speaker();
    let answer = "";
    status("Thinking…");
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      answer += dec.decode(value, { stream: true });
      status("");
      box.textContent = answer.trimStart();
      $("log").scrollTop = $("log").scrollHeight;
      talk(answer, false);
    }
    talk(answer, true);
    state.history.push({ role: "user", content: text }, { role: "assistant", content: answer.trim() });
    state.history = state.history.slice(-12);
  } catch (e) {
    box.textContent = "I can't reach my server. Is jarvis.py still running? (" + e.message + ")";
    box.classList.add("err");
  } finally {
    state.busy = false;
    status("");
  }
}

$("ask").onsubmit = e => { e.preventDefault(); const t = $("text").value; $("text").value = ""; ask(t); };

/* ---------------------------------------------------------------- listening */
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let ears = null, listening = false, paused = false;

function startEars() {
  if (!Recognition) { status("Speech recognition needs Edge or Chrome. You can still type."); return false; }
  if (ears) return true;
  ears = new Recognition();
  ears.lang = navigator.language || "en-GB";
  ears.interimResults = true;
  ears.continuous = state.handsfree;
  ears.onresult = e => {
    const res = e.results[e.results.length - 1];
    const heard = res[0].transcript.trim();
    if (!res.isFinal) { status("“" + heard + "”"); return; }
    status("");
    if (state.handsfree) {
      const names = [state.name, ...Object.values(state.modes).map(m => m.title)].map(n => n.toLowerCase());
      const low = heard.toLowerCase();
      const hit = names.find(n => low.includes(n));
      if (!hit) return; // not for us
      const rest = heard.slice(low.indexOf(hit) + hit.length).replace(/^[,.!?\s]+/, "");
      if (!rest) { sound?.step(); say("Yes?"); return; }
      ask(heard.slice(low.indexOf(hit)));
    } else {
      ask(heard);
    }
  };
  ears.onerror = e => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") {
      status("The microphone is blocked. Allow it in the browser's site settings.");
      state.handsfree = false; $("handsfree").checked = false;
    } else if (e.error === "network") {
      status("Speech recognition needs an internet connection in this browser.");
    } else if (e.error !== "no-speech" && e.error !== "aborted") {
      status("Hearing problem: " + e.error);
    }
  };
  ears.onend = () => {
    ears = null;
    if (state.handsfree && !paused) setTimeout(() => state.handsfree && !paused && startEars(), 250);
    else setListening(false);
  };
  try { ears.start(); setListening(true); return true; } catch { ears = null; return false; }
}
function stopEars() { paused = false; ears?.abort(); ears = null; setListening(false); }
function pauseEars() { if (ears) { paused = true; ears.abort(); } } // don't hear ourselves
function resumeEars() { if (paused) { paused = false; if (state.handsfree) startEars(); } }
function setListening(on) { listening = on; $("mic").classList.toggle("on", on); $("mic").setAttribute("aria-pressed", on); }

$("mic").onclick = () => { speechSynthesis?.cancel(); listening && !state.handsfree ? stopEars() : startEars(); };
$("handsfree").onchange = e => {
  state.handsfree = e.target.checked;
  stopEars();
  if (state.handsfree) startEars();
};
$("speak").onchange = e => { state.speak = e.target.checked; if (!state.speak) speechSynthesis?.cancel(); save(); };
addEventListener("keydown", e => {
  if (e.code === "Space" && document.activeElement === $("text") && !$("text").value) { e.preventDefault(); $("mic").click(); }
  if (e.key === "Escape") { speechSynthesis?.cancel(); if (!state.handsfree) stopEars(); }
});

/* ---------------------------------------------------------------- start */
async function start() {
  let info;
  try { info = await (await fetch("/api/status")).json(); }
  catch { status("Can't reach jarvis.py."); return; }
  state.name = info.name || "JARVIS";
  state.modes = info.modes;
  for (const [key, m] of Object.entries(info.modes)) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = m.title; b.dataset.mode = key;
    b.onclick = () => setMode(key, true);
    $("modes").append(b);
  }
  setMode(state.mode);
  $("speak").checked = state.speak;
  $("model").textContent = info.model || "no AI model";
  $("model").classList.toggle("bad", !!info.problem);
  if (info.problem) status(info.problem);

  // Browsers only allow sound after a click, so the start-up waits for one.
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  core.want = reduce ? 1 : .15;
  const boot = $("boot");
  boot.hidden = false;
  boot.onclick = async () => {
    boot.remove();
    try { sound = new Sound(); sound.power(); } catch {}
    for (let i = 1; i <= 4 && !reduce; i++) { await new Promise(r => setTimeout(r, 450)); core.set(.15 + i * .2125); sound?.step(); }
    core.set(1);
    setTimeout(() => { core.progress = false; }, reduce ? 0 : 900);
    sound?.ready();
    const h = new Date().getHours();
    const hello = (h < 5 || h >= 18 ? "Good evening" : h < 12 ? "Good morning" : "Good afternoon") +
      (info.problem ? ". " + info.problem : `. ${$("name").textContent} online. How can I help?`);
    add("ai", hello);
    say(hello);
    $("text").focus();
  };
}
start();
