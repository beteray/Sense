import { animate } from "./wave.js";
const $ = (s) => document.querySelector(s);
const el = (name, cls, text) => {
  const node = document.createElement(name);
  if (cls) node.className = cls;
  if (text) node.textContent = text;
  return node;
};
const paths = {
  pin: "M4 4h16v16H4zM10 11h7v6h-7z",
  new: "M13 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-8 M9 15l1-4 9-9 3 3-9 9z",
  history: "M3 4v5h5 M3.5 9a9 9 0 1 1 .8 8 M12 7v5l3 2",
  settings:
    "M3 7h3m4 0h11M3 17h11m4 0h3 M10 7a2.5 2.5 0 1 0-5 0 2.5 2.5 0 1 0 5 0M19 17a2.5 2.5 0 1 0-5 0 2.5 2.5 0 1 0 5 0",
  silent: "M11 4 5 9H2v6h3l6 5z M16 9l6 6m-6 0 6-6",
  sound: "M11 4 5 9H2v6h3l6 5z M15 8a6 6 0 0 1 0 8 M18 5a10 10 0 0 1 0 14",
  screen: "M4 3h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V5q0-2 2-2zM12 17v4M8 21h8",
  timer: "M20 14a8 8 0 1 1-16 0 8 8 0 1 1 16 0M10 2h4M12 6V3m6 5 2-2M12 14l3-3",
  spark: "M10 4Q11 12 19 13 11 14 10 22 9 14 1 13 9 12 10 4ZM19 2v6m-3-3h6",
  plus: "M12 4v16M4 12h16",
  x: "M6 6l12 12M6 18 18 6",
  mic: "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 10v2a7 7 0 0 0 14 0v-2m-7 9v3",
  wave: "M3 10v4m4.5-8v12M12 3v18m4.5-13v8M21 10v4",
  send: "M12 20V4m-7 7 7-7 7 7",
  stop: "M6 6h12v12H6z",
  copy: "M10 9h9a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-9a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2ZM4 15H3V5q0-2 2-2h10v2",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [k, v] of Object.entries({
    viewBox: "0 0 24 24",
    fill: name === "stop" ? "currentColor" : "none",
    stroke: "currentColor",
    "stroke-width": 1.75,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    "aria-hidden": true,
  }))
    svg.setAttribute(k, v);
  const p = document.createElementNS(svg.namespaceURI, "path");
  p.setAttribute("d", paths[name]);
  svg.append(p);
  return svg;
}
function label(node, title, symbol) {
  if (title) node.title = node.ariaLabel = title;
  node.replaceChildren(icon(symbol));
}
function button(text, fn, cls = "pill") {
  const b = el("button", cls, text);
  b.onclick = fn;
  return b;
}
const state = {
  lang: "pl",
  mic: false,
  level: 0,
  busy: false,
  talk: false,
  sound: false,
  speaking: false,
  connected: false,
};
const tr = (a, b) => (state.lang === "pl" ? a : b);
const field = $("#text"),
  modal = $("#modal"),
  content = $("#content"),
  chat = $("#chat"),
  messages = $("#messages");
const ws = new WebSocket("ws://" + location.host + "/ws", $("meta[name=session]").content);
ws.binaryType = "arraybuffer";
let toastId,
  active,
  lastQuestion,
  past = [],
  endpoint,
  alarm,
  statusInfo,
  t0,
  first;
function toast(message) {
  const n = $("#toast");
  n.textContent = message;
  n.hidden = false;
  clearTimeout(toastId);
  toastId = setTimeout(() => (n.hidden = true), 3700);
}
function send(type, data = {}) {
  if (!state.connected)
    return toast(tr("Brak połączenia. Uruchom Sense ponownie.", "Disconnected. Restart Sense."));
  ws.send(JSON.stringify({ type, lang: state.lang, turn: generation, ...data }));
}
function translate() {
  document.documentElement.lang = state.lang;
  for (const item of document.querySelectorAll("[data-pl], [data-i]")) {
    const text = item.dataset[state.lang],
      sym = item.dataset.i;
    if (sym) label(item, text, sym);
    if (!item.classList.contains("icon") && text) {
      if (sym) item.append(document.createTextNode(text));
      else item.textContent = text;
    }
  }
  field.ariaLabel = tr("Wiadomość", "Message");
  render();
}
function render() {
  const busy = state.busy || state.speaking || state.mic || state.opening;
  const mode = busy ? "stop" : field.value.trim() ? "send" : "wave";
  label(
    $("#submit"),
    busy
      ? tr("Zatrzymaj", "Stop")
      : mode === "send"
        ? tr("Wyślij", "Send")
        : tr("Rozmowa głosowa", "Voice conversation"),
    mode,
  );
  $("#mic").setAttribute("aria-pressed", String(state.mic));
  $("#sound").setAttribute("aria-pressed", String(state.sound));
  label(
    $("#sound"),
    state.sound ? tr("Wyłącz odczyt", "Mute replies") : tr("Czytaj odpowiedzi", "Read aloud"),
    state.sound ? "sound" : "silent",
  );
  field.placeholder = state.mic
    ? tr("Słucham…", "Listening…")
    : tr("Napisz do Sense…", "Message Sense…");
  const hint = $("#hint");
  hint.replaceChildren();
  if (state.mic) hint.textContent = tr("Słucham · pauza kończy wypowiedź", "Listening · pause to send");
  else if (state.opening) hint.textContent = tr("Włączam mikrofon…", "Starting microphone…");
  else if (state.speaking)
    hint.textContent = tr("Odczytuję odpowiedź · Esc, aby przerwać", "Speaking · Esc to interrupt");
  else if (state.busy) hint.textContent = tr("Pracuję lokalnie…", "Working locally…");
  else {
    for (const key of state.hotkey ? ["Ctrl", "Alt"] : ["Alt"]) hint.append(el("kbd", "", key));
    hint.append(
      el("kbd", "", state.hotkey ? tr("Spacja", "Space") : "M"),
      document.createTextNode(tr(" aby mówić", " to speak")),
    );
  }
  $("#new").hidden = chat.hidden;
}
function dialog(title) {
  $("#modal h2").textContent = title;
  content.replaceChildren();
  if (!modal.open) modal.showModal();
}
$(".dialogHead button").onclick = () => modal.close();
modal.onclick = (e) => {
  if (e.target === modal) modal.close();
};
function row(key, control) {
  const line = el("label", "row");
  line.append(el("span", "", key), control);
  content.append(line);
}
function shortcuts(msg) {
  dialog(tr("Moje skróty", "My shortcuts"));
  if (msg.invalid) {
    content.append(
      el(
        "p",
        "",
        tr(
          "Nie można odczytać shortcuts.json. Dane pozostały bez zmian.",
          "Cannot read shortcuts.json. Your data is unchanged.",
        ),
      ),
    );
    return;
  }
  content.append(
    el(
      "p",
      "",
      tr(
        "Wpisz własną frazę i do czterech poleceń, po jednym w wierszu. Po zapisaniu wypowiedz frazę, aby wykonać wszystkie kroki.",
        "Type a phrase and up to four commands, one per line. After saving, say the phrase to run all steps.",
      ),
    ),
  );
  const name = el("input"),
    steps = el("textarea");
  name.id = "phrase";
  name.maxLength = 70;
  name.ariaLabel = tr("Moja fraza", "My phrase");
  name.placeholder = tr("Tryb skupienia", "Focus mode");
  steps.id = "steps";
  steps.rows = 3;
  steps.maxLength = 483;
  steps.ariaLabel = tr("Polecenia", "Commands");
  steps.placeholder = tr(
    "Otwórz Notatnik\nUstaw minutnik na 25 minut",
    "Open Notepad\nSet timer for 25 minutes",
  );
  const save = button(
    tr("Zapisz na tym komputerze", "Save on this computer"),
    () => {
      send("bind", {
        name: name.value.trim(),
        steps: steps.value
          .split("\n")
          .map((v) => v.trim())
          .filter(Boolean),
      });
    },
    "pill",
  );
  save.id = "savePhrase";
  content.append(
    name,
    steps,
    el(
      "p",
      "",
      tr(
        "Dostępne są aplikacje, multimedia, minutnik, czas, data i obliczenia.",
        "Supports apps, media, timer, time, date and math.",
      ),
    ),
    save,
  );
  for (const [key, values] of Object.entries(msg.entries)) {
    const line = el("div", "row recipe"),
      details = el("div");
    details.append(el("strong", "", key), el("p", "", values.join(" → ")));
    const remove = button(tr("Usuń", "Delete"), () => {
      remove.textContent = tr("Potwierdź", "Confirm");
      remove.onclick = () => send("forget", { name: key });
    });
    line.append(details, remove);
    content.append(line);
  }
}

function settings() {
  dialog(tr("Ustawienia", "Settings"));
  const custom = button(tr("Moje skróty", "My shortcuts"), () => send("shortcuts"));
  custom.id = "shortcuts";
  content.append(custom);
  const lang = el("select");
  for (const [v, t] of [
    ["pl", "Polski"],
    ["en", "English"],
  ])
    lang.add(new Option(t, v, false, v === state.lang));
  lang.onchange = () => {
    state.lang = lang.value;
    translate();
    settings();
  };
  row(tr("Język interfejsu", "Interface language"), lang);
  const sound = el("input");
  sound.type = "checkbox";
  sound.checked = state.sound;
  sound.onchange = () => $("#sound").click();
  row(tr("Czytaj odpowiedzi", "Read answers aloud"), sound);
  for (const [key, name] of [
    ["asr", "Whisper small"],
    ["tts", "Piper PL / EN"],
    ["model", "Qwen3 VL · 8B"],
    ["windows", "Windows 11"],
  ]) {
    const ok = statusInfo?.[key];
    const v = el(
      "span",
      "",
      statusInfo ? (ok ? tr("Dostępny ", "Available ") : tr("Brak ", "Unavailable ")) : "…",
    );
    v.append(el("i", "dot" + (ok ? "" : " off")));
    row(name, v);
  }
  content.append(
    el(
      "p",
      "",
      tr(
        "Dźwięk i obrazy przetwarzane są na tym komputerze. Rozmowy znikają po zamknięciu aplikacji. Model pobierzesz przez Setup.cmd.",
        "Audio and images are processed on this computer. Chats disappear when you close the app. Use Setup.cmd to install the model.",
      ),
    ),
  );
  content.append(button(tr("Sprawdź ponownie", "Check again"), () => send("status")));
}
$("#prefs").onclick = $("#status").onclick = () => {
  settings();
  send("status");
};
$("#past").onclick = () => {
  dialog(tr("Historia sesji", "Session history"));
  if (!past.length)
    content.append(
      el(
        "p",
        "",
        tr(
          "Tutaj zobaczysz swoje pytania i odpowiedzi z tej sesji.",
          "Your questions and answers from this session will appear here.",
        ),
      ),
    );
  for (const item of past.slice().reverse()) {
    const line = el("div", "log");
    line.append(el("strong", "", item.q), el("p", "", item.a));
    content.append(line);
  }
  if (past.length)
    content.append(
      button(tr("Wyczyść całą historię", "Clear all history"), () => {
        past = [];
        reset();
        modal.close();
      }),
    );
};
function showChat() {
  $("#home").hidden = true;
  chat.hidden = false;
  render();
}
function scroll() {
  chat.scrollTop = chat.scrollHeight;
}
function createReply(q) {
  showChat();
  lastQuestion = q;
  if (q) messages.append(el("div", "user", q));
  const card = el("div", "reply"),
    logo = el("img"),
    body = el("div");
  logo.src = "/mark.svg";
  logo.alt = "Sense";
  const p = el("p", "waiting");
  body.append(p);
  card.append(logo, body);
  messages.append(card);
  active = { p, body, card };
  scroll();
  first = 0;
}
function finish(msg) {
  if (!active) createReply("");
  const ref = active;
  ref.p.textContent = msg.text;
  ref.p.classList.remove("waiting");
  if (msg.type === "error") ref.card.classList.add("error");
  else if (lastQuestion) {
    past.push({ q: lastQuestion, a: msg.text });
    if (past.length > 60) past.shift();
    const meta = el("div", "meta");
    if (Number.isFinite(msg.ms)) {
      const ms = msg.ms < 1 ? "<1" : Math.round(msg.ms);
      const route = msg.route === "local" ? tr("Polecenie", "Command") : "Qwen3 VL";
      meta.append(el("span", "", route + " · " + ms + " ms"));
      meta.title = tr("Czas silnika bez mowy i interfejsu", "Engine time excluding speech and UI");
      if (first)
        meta.title += tr(" · Pierwszy fragment ", " · First chunk ") + Math.round(first) + " ms";
    }
    const copy = button(
      "",
      async () => {
        try {
          await navigator.clipboard.writeText(msg.text);
          toast(tr("Skopiowano", "Copied"));
        } catch {
          toast(tr("Brak dostępu do schowka", "Clipboard unavailable"));
        }
      },
      "icon",
    );
    label(copy, tr("Kopiuj", "Copy"), "copy");
    const play = button(
      "",
      () => {
        if (!state.busy) {
          halt();
          speak(msg.text, msg.lang);
        }
      },
      "icon",
    );
    label(play, tr("Odczytaj", "Read aloud"), "sound");
    meta.append(copy, play);
    ref.body.append(meta);
  }
  active = null;
  state.busy = false;
  render();
  scroll();
  if (msg.type === "error") state.talk = false;
  if ((state.sound || state.talk) && !modal.open && !$(".actions") && msg.type !== "error")
    enqueue(msg.text, msg.lang, true);
  else {
    state.talk = false;
    stopAudio();
    render();
  }
}
function detach() {
  $("#attached").hidden = true;
  $("#attached img").removeAttribute("src");
  send("detach");
}
function reset() {
  halt();
  detach();
  send("clear");
  messages.replaceChildren();
  chat.hidden = true;
  $("#home").hidden = false;
  field.value = "";
  resize();
  field.focus();
}
$("#new").onclick = reset;
$("#pin").onclick = () => ws.send(JSON.stringify({ type: "pin" }));
$("#attached img").onclick = () => {
  dialog($("#attached span").textContent);
  const img = el("img", "preview large");
  img.src = $("#attached img").src;
  img.alt = $("#attached span").textContent;
  content.append(img);
};
$("#guide").onchange = () => {
  if ($("#guide").checked) {
    field.value = "";
    field.placeholder = tr("Jaki jest Twój cel w tym oknie?", "What’s your goal in this window?");
    toast(
      tr(
        "Wskażę przycisk. Kliknięcie wymaga potwierdzenia.",
        "I’ll suggest a control. You confirm each click.",
      ),
    );
    field.focus();
  } else render();
};
$("#attached button").onclick = detach;
function resize() {
  field.style.height = "46px";
  field.style.height = Math.max(46, field.scrollHeight) + "px";
  render();
}
field.oninput = resize;
field.onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    if (field.value.trim()) ask(field.value);
  }
};
function ask(value) {
  if (!value.trim() || !state.connected) return;
  halt();
  state.busy = true;
  field.value = "";
  resize();
  $("#attached").hidden = true;
  $("#attached img").removeAttribute("src");
  createReply(value.trim());
  t0 = performance.now();
  send("ask", { text: value.trim(), guide: $("#guide").checked });
}
$("#box").onsubmit = (e) => {
  e.preventDefault();
  if (state.busy || state.speaking || state.mic || state.opening) halt();
  else if (field.value.trim()) ask(field.value);
  else listen(true);
};
$("#clock").onclick = () => {
  dialog(tr("Ustaw minutnik", "Set a timer"));
  for (const n of [1, 5, 10, 15, 25, 60])
    content.append(
      button(
        n + " min",
        () => {
          modal.close();
          ask(
            tr(
              "Ustaw minutnik na " + n + (n === 1 ? " minutę" : " minut"),
              "Set timer for " + n + " minutes",
            ),
          );
        },
        "entry",
      ),
    );
};
$("#help").onclick = () => ask(tr("Co potrafisz?", "What can you do?"));
$("#look").onclick = $("#attach").onclick = () => {
  halt();
  state.busy = true;
  render();
  send("windows");
};
$("#timer button").onclick = () => ask(tr("Anuluj minutnik", "Cancel timer"));
function updateTimer(seconds) {
  clearInterval(alarm);
  $("#timer").hidden = !seconds;
  if (!seconds) return;
  endpoint = performance.now() + seconds * 1000;
  const tick = () => {
    const s = Math.max(0, Math.ceil((endpoint - performance.now()) / 1000));
    $("#timer strong").textContent = [Math.floor(s / 60), s % 60]
      .map((n) => String(n).padStart(2, "0"))
      .join(":");
  };
  tick();
  alarm = setInterval(tick, 250);
}
let audio,
  recording,
  player,
  generation = 0,
  playedURL,
  playTimer;
function halt() {
  generation++;
  state.talk = false;
  state.opening = false;
  stopRecording();
  stopAudio();
  if (state.connected) send("cancel");
  if (active) {
    active.p.classList.remove("waiting");
    if (!active.p.textContent) active.p.textContent = tr("Przerwano.", "Cancelled.");
    active = null;
  }
  $(".actions")?.remove();
  state.busy = false;
  render();
}
function stopRecording() {
  if (recording) {
    recording.node.port.onmessage = null;
    recording.node.disconnect();
    recording.stream.getTracks().forEach((t) => t.stop());
    recording.ctx.close();
    recording = null;
  }
  state.mic = false;
  state.level = 0;
}
let spoken = 0,
  pendingLine = false,
  finished = false;
const lines = [],
  waves = [];
function stopAudio() {
  clearTimeout(playTimer);
  if (player) {
    player.onended = null;
    player.pause();
    player = null;
  }
  if (playedURL) URL.revokeObjectURL(playedURL);
  playedURL = null;
  state.speaking = false;
  spoken = 0;
  pendingLine = false;
  finished = false;
  lines.length = 0;
  waves.length = 0;
}
// Start voicing complete sentences while the next tokens are still arriving.
// Buffer one synthesized clip ahead, keeping cancellation responsive.
function enqueue(text, lang, final) {
  while (spoken < text.length) {
    const rest = text.slice(spoken);
    const boundary = rest.search(/[.!?](?=\s)|\n/);
    let count = boundary >= 0 ? boundary + 1 : rest.length;
    if (count > 400) {
      count = rest.lastIndexOf(" ", 400);
      if (count < 50) count = 400;
    } else if (!final && boundary < 0) break;
    spoken += count;
    const phrase = rest.slice(0, count).trim();
    if (/[\p{L}\p{N}]/u.test(phrase)) lines.push({ text: phrase, lang: lang || state.lang });
  }
  finished = final;
  pump();
}
function speak(text, lang) {
  stopAudio();
  enqueue(text, lang, true);
}
function speechFailed() {
  stopAudio();
  state.talk = false;
  state.sound = false;
  render();
  toast(
    tr(
      "Odtwarzanie niedostępne. Sprawdź model głosu i głośnik.",
      "Cannot play speech. Check your voice model and speakers.",
    ),
  );
}
function play(data) {
  if (!pendingLine) return;
  pendingLine = false;
  waves.push(data);
  pump();
}
function pump() {
  if (!player && waves.length) {
    playedURL = URL.createObjectURL(new Blob([waves.shift()], { type: "audio/wav" }));
    const clip = new Audio(playedURL);
    player = clip;
    clip.onended = () => {
      URL.revokeObjectURL(playedURL);
      playedURL = null;
      player = null;
      pump();
    };
    clip.play().catch(() => {
      if (player === clip) speechFailed();
    });
  }
  if (!pendingLine && lines.length && !waves.length) {
    pendingLine = true;
    if (!state.speaking) {
      state.speaking = true;
      render();
    }
    send("speak", lines.shift());
  }
  if (finished && !pendingLine && !player && !lines.length) {
    stopAudio();
    render();
    if (state.talk) playTimer = setTimeout(() => listen(true), 240);
  }
}
$("#sound").onclick = () => {
  state.sound = !state.sound;
  if (!state.sound && state.speaking) {
    state.talk = false;
    stopAudio();
  }
  render();
};
async function listen(continuous = false) {
  halt();
  if (!state.connected) return;
  state.talk = continuous;
  state.opening = true;
  render();
  const id = generation;
  let stream, ctx;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
    });
    if (id !== generation) {
      stream.getTracks().forEach((t) => t.stop());
      return;
    }
    ctx = new AudioContext({ sampleRate: 16000 });
    await ctx.audioWorklet.addModule("/pcm.js");
    await ctx.resume();
    if (id !== generation) {
      stream.getTracks().forEach((t) => t.stop());
      ctx.close();
      return;
    }
    const source = ctx.createMediaStreamSource(stream),
      node = new AudioWorkletNode(ctx, "sense-input");
    recording = { node, ctx, stream };
    state.opening = false;
    state.mic = true;
    render();
    const frames = [];
    let voice = 0,
      quiet = 0,
      blocks = 0,
      noise = 0.002;
    function done() {
      if (id !== generation || !state.mic) return;
      stopRecording();
      if (voice < 4) {
        halt();
        toast(tr("Nie wykryto mowy.", "No speech detected."));
        return;
      }
      const pcm = new Int16Array(frames.length * 512);
      frames.forEach((f, i) => pcm.set(f, 512 * i));
      state.busy = true;
      render();
      send("voiceSettings", { guide: $("#guide").checked });
      ws.send(pcm);
    }
    recording.done = done;
    node.port.onmessage = ({ data }) => {
      if (id !== generation || !state.mic) return;
      frames.push(data);
      blocks++;
      let power = 0;
      for (const v of data) power += v * v;
      const rms = Math.sqrt(power / data.length) / 32768;
      state.level = rms;
      if (rms > Math.max(0.009, noise * 3.1)) {
        voice++;
        quiet = 0;
      } else {
        quiet++;
        noise = noise * 0.94 + Math.min(0.01, rms) * 0.06;
      }
      if (voice < 4 && quiet > 4) voice = 0;
      if (!voice && frames.length > 10) frames.shift();
      if ((voice >= 4 && quiet >= 17) || frames.length >= 770 || (!voice && blocks > 330)) done();
    };
    source.connect(node);
    node.connect(ctx.destination);
    stream.getAudioTracks()[0].onended = () => {
      if (id === generation) halt();
    };
  } catch {
    stream?.getTracks().forEach((t) => t.stop());
    ctx?.close();
    if (id === generation) {
      halt();
      toast(tr("Nie można włączyć mikrofonu. Sprawdź uprawnienia.", "Check microphone access."));
    }
  }
}
function toggleMic() {
  if (modal.open) return;
  if (state.mic) recording.done();
  else if (state.opening) halt();
  else listen(false);
}
$("#mic").onclick = toggleMic;
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !modal.open) {
    halt();
    return;
  }
  if (modal.open || e.repeat) return;
  if (e.altKey && e.code === "KeyM") {
    e.preventDefault();
    toggleMic();
  }
  if (e.ctrlKey && e.shiftKey && e.code === "KeyO") {
    e.preventDefault();
    reset();
  }
});
function preview(msg) {
  const img = el("img", "preview");
  img.alt = msg.title + " · " + msg.label;
  img.src = "data:image/jpeg;base64," + msg.image;
  img.onclick = () => img.classList.toggle("large");
  active.body.append(img);
  if (!msg.token) return;
  const actions = el("div", "actions");
  actions.append(
    button(tr("Kliknij", "Click") + " · " + msg.label, () => {
      actions.remove();
      state.busy = true;
      createReply("");
      send("confirm", { token: msg.token });
    }),
    button(tr("Anuluj", "Cancel"), halt),
  );
  active.body.append(actions);
  setTimeout(() => actions.remove(), 25000);
}
function beep() {
  try {
    audio ??= new AudioContext();
    audio.resume();
    const tone = audio.createOscillator(),
      gain = audio.createGain();
    tone.frequency.value = 740;
    gain.gain.setValueAtTime(0.14, audio.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + 0.85);
    tone.connect(gain);
    gain.connect(audio.destination);
    tone.start();
    tone.stop(audio.currentTime + 0.9);
  } catch {}
}
ws.onmessage = ({ data }) => {
  if (data instanceof ArrayBuffer) {
    const view = new DataView(data);
    if (view.byteLength >= 4 && view.getUint32(0) === generation) play(data.slice(4));
    return;
  }
  const msg = JSON.parse(data);
  if (msg.turn != null && msg.turn !== generation) return;
  switch (msg.type) {
    case "shortcuts":
      shortcuts(msg);
      break;
    case "shortcutError":
      content.querySelector(".problem")?.remove();
      content.append(
        el(
          "p",
          "problem",
          tr(
            "Sprawdź, czy fraza jest nowa, ma co najmniej trzy znaki i zawiera tylko obsługiwane kroki.",
            "Use a new phrase of at least three characters and supported steps only.",
          ),
        ),
      );
      break;
    case "pinned":
      $("#pin").setAttribute("aria-pressed", String(msg.compact));
      break;
    case "pinError":
      toast(tr("Nie znaleziono okna Sense.", "Sense window unavailable."));
      break;
    case "ready":
      $("#pin").hidden = !msg.pin;
      $("#pin").setAttribute("aria-pressed", String(msg.compact));
      state.connected = true;
      state.hotkey = msg.hotkey;
      render();
      break;
    case "status":
      statusInfo = msg;
      if (modal.open && content.querySelector("select")) settings();
      break;
    case "transcript":
      $("#attached").hidden = true;
      $("#attached img").removeAttribute("src");
      createReply(msg.text);
      t0 = performance.now();
      break;
    case "delta":
      if (!active) return;
      if (!first) first = performance.now() - t0;
      active.p.append(document.createTextNode(msg.text));
      scroll();
      if ((state.sound || state.talk) && !modal.open) enqueue(active.p.textContent, msg.lang, false);
      break;
    case "done":
    case "error":
      finish(msg);
      break;
    case "speechError":
      speechFailed();
      break;
    case "hotkey":
      toggleMic();
      break;
    case "timer":
      updateTimer(msg.seconds);
      break;
    case "alarm":
      updateTimer(0);
      toast(tr("Czas minął!", "Time’s up!"));
      beep();
      break;
    case "windows":
      state.busy = false;
      render();
      dialog(tr("Wybierz okno", "Choose a window"));
      content.append(
        el(
          "p",
          "",
          msg.titles.length
            ? tr(
                "Jednorazowy obraz. Wyślesz go do lokalnego modelu po sprawdzeniu podglądu.",
                "Review a single frame before sending it to the local model.",
              )
            : tr("Brak dostępnych okien.", "No windows available."),
        ),
      );
      msg.titles.forEach((title, index) =>
        content.append(
          button(
            title,
            () => {
              modal.close();
              state.busy = true;
              render();
              send("capture", { index });
            },
            "entry",
          ),
        ),
      );
      break;
    case "attachment":
      $("#guide").checked = false;
      $("#attached").hidden = false;
      $("#attached img").src = "data:image/jpeg;base64," + msg.image;
      $("#attached span").textContent = msg.title;
      if (!field.value.trim())
        field.value = tr("Opisz, co widzisz w tym oknie.", "Describe what you see in this window.");
      state.busy = false;
      resize();
      field.focus();
      field.select();
      break;
    case "preview":
      preview(msg);
      break;
  }
};
ws.onclose = () => {
  state.connected = false;
  halt();
  updateTimer(0);
  $("#status").classList.add("off");
  $("#status span").textContent = tr("Rozłączono", "Disconnected");
  toast(tr("Połączenie zamknięte. Uruchom Sense ponownie.", "Connection closed. Restart Sense."));
};
translate();
animate($("canvas"), state);
