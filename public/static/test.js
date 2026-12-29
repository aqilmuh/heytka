// Drafted with AI assistance (Claude).
const form = document.querySelector("#test");
const sections = [...document.querySelectorAll(".question")];
const $ = (s) => document.querySelector(s);
const key = form.dataset.key;
let current = 0;

// Only the Submit button in the confirmation (or the timer) may send the form
form.addEventListener("submit", (e) => e.preventDefault());

function isAnswered(section) {
    if (section.dataset.type === "category") {
        return [...section.querySelectorAll("fieldset")].every((f) => f.querySelector(":checked"));
    }
    return section.querySelector("input:checked") !== null;
}

const isFlagged = (section) => section.querySelector(".flag").getAttribute("aria-pressed") === "true";

function show(i) {
    current = i;
    sections.forEach((s, n) => (s.hidden = n !== i));
    $("#menu").textContent = `Question ${i + 1} of ${sections.length} ▾`;
    $("#back").disabled = i === 0;
    $("#next").textContent = i === sections.length - 1 ? "Submit" : "Next";
    save();
}

// Keep progress if the page is refreshed
function save() {
    const data = {
        current,
        checked: [...form.querySelectorAll("input:checked")].map((x) => `${x.name}=${x.value}`),
        flags: sections.map(isFlagged),
        struck: [...document.querySelectorAll(".row")].map((r) => r.classList.contains("struck")),
        passages: [...document.querySelectorAll(".passage .text")].map((p) => p.innerHTML),
    };
    try { localStorage.setItem(key, JSON.stringify(data)); } catch {}
    sync();
}

// Send answers to the server, one request at a time, and retry after failures
// "queue" chains the requests, so an older save can never overwrite a newer one
let queue = Promise.resolve();
let unsaved = false;
function sync() {
    const body = new URLSearchParams(new FormData(form));
    queue = queue.then(() => fetch(`${location.pathname}/save`, { method: "POST", body, redirect: "error" }))
        .then((r) => {
            if (!r.ok) throw new Error();
            if (unsaved) note("Answers saved.");
            unsaved = false;
        })
        .catch(() => { unsaved = true; note("Not saved yet. Check your connection; we will retry."); });
    return queue;
}
window.addEventListener("online", sync);
setInterval(() => unsaved && sync(), 10000);

function note(text) {
    $("#note").textContent = text;
}

function setStruck(row, on) {
    row.classList.toggle("struck", on);
    const input = row.querySelector("input");
    input.disabled = on;
    row.querySelector(".strike").setAttribute("aria-pressed", on);
    if (on) input.checked = false;
}

// Put back the local copy: ticks, flags, cross-outs and highlights
function restore() {
    let data;
    try { data = JSON.parse(localStorage.getItem(key)); } catch {}
    if (!data) return;
    form.querySelectorAll("input").forEach((x) => (x.checked = data.checked.includes(`${x.name}=${x.value}`)));
    sections.forEach((s, i) => s.querySelector(".flag").setAttribute("aria-pressed", Boolean(data.flags[i])));
    document.querySelectorAll(".row").forEach((r, i) => setStruck(r, data.struck[i]));
    document.querySelectorAll(".passage .text").forEach((p, i) => (p.innerHTML = data.passages[i] ?? p.innerHTML));
    current = data.current;
}

function send() {
    $("#send").classList.add("loading");
    // Crossed-out inputs are already unchecked, so they are not sent
    form.submit();
}

$("#back").onclick = () => show(current - 1);
$("#next").onclick = () => {
    if (current < sections.length - 1) return show(current + 1);
    const empty = sections.filter((s) => !isAnswered(s)).length;
    const flagged = sections.filter(isFlagged).length;
    $("#summary").textContent = `${empty} unanswered, ${flagged} flagged. You cannot change answers after submitting.`;
    $("#confirm").showModal();
};
$("#send").onclick = send;
$("#exit").onclick = async () => {
    $("#saved").textContent = "Saving your answers…";
    $("#leave").showModal();
    await sync();
    $("#saved").textContent = unsaved ? "Your latest answers are not saved yet." : "Your answers are saved.";
};
$("#pause").onclick = async () => {
    await sync();
    if (unsaved) return;
    const r = await fetch(`${location.pathname}/pause`, { method: "POST" }).catch(() => null);
    if (r && r.ok) location.reload();
    else $("#saved").textContent = "Could not pause. Check your connection.";
};
document.querySelectorAll(".close").forEach((b) => (b.onclick = () => b.closest("dialog").close()));

$("#menu").onclick = () => {
    $("#grid").replaceChildren(...sections.map((s, i) => {
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = (i + 1) + (isFlagged(s) ? "⚑" : "");
        b.className = `${isAnswered(s) ? "answered" : ""} ${i === current ? "current" : ""}`;
        b.onclick = () => { $("#map").close(); show(i); };
        return b;
    }));
    $("#map").showModal();
};

form.addEventListener("change", save);
// One click handler for flag, cross-out and "tap a highlight to remove it"
form.addEventListener("click", (e) => {
    const flag = e.target.closest(".flag");
    const strike = e.target.closest(".strike");
    if (flag) flag.setAttribute("aria-pressed", !isFlagged(flag.closest(".question")));
    if (strike) setStruck(strike.parentElement, !strike.parentElement.classList.contains("struck"));
    if (e.target.tagName === "MARK") e.target.replaceWith(...e.target.childNodes);
    if (flag || strike || e.target.tagName === "MARK") save();
});

// Highlight the selected text in the current passage
$("#annotate").onmousedown = (e) => e.preventDefault(); // keep the selection
$("#annotate").onclick = () => {
    const selection = window.getSelection();
    const passage = sections[current].querySelector(".text");
    if (selection.isCollapsed || !passage.contains(selection.anchorNode) || !passage.contains(selection.focusNode)) {
        return note("Select some text in the question first, then press Annotate.");
    }
    try {
        selection.getRangeAt(0).surroundContents(document.createElement("mark"));
    } catch {
        return note("Select text that does not overlap another highlight.");
    }
    selection.removeAllRanges();
    note("");
    save();
};

$("#hide").onclick = () => {
    const timer = $("#timer");
    const hidden = timer.style.visibility !== "hidden";
    timer.style.visibility = hidden ? "hidden" : "visible";
    $("#hide").textContent = hidden ? "Show" : "Hide";
};

// Countdown from the time the server says is left
const end = Date.now() + Number(form.dataset.remaining) * 1000;
let warned = false;
function tick() {
    const left = Math.max(0, Math.round((end - Date.now()) / 1000));
    $("#timer").textContent = Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0");
    if (left <= 300 && left > 0 && !warned) {
        warned = true;
        $("#timer").style.visibility = "visible";
        $("#hide").textContent = "Hide";
        note("5 minutes or less remaining.");
    }
    if (left === 0) {
        clearInterval(timerId);
        send();
    }
}

restore();
show(current);
const timerId = setInterval(tick, 1000);
tick();

// Close Help when clicking elsewhere or pressing Escape
const help = $("header details");
document.addEventListener("click", (e) => { if (!help.contains(e.target)) help.open = false; });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") help.open = false; });
