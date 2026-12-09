// Minimal shell: settings round trip, segmented control, command palette, toasts.
const $ = (selector) => document.querySelector(selector);

export function toast(message, { error = false } = {}) {
  const node = document.createElement("div");
  node.className = error ? "toast error" : "toast";
  node.textContent = message;
  $("#toasts").append(node);
  setTimeout(() => node.remove(), 3000);
}

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || "요청에 실패했습니다.");
  return body;
}

async function loadSettings() {
  try {
    const settings = await api("/api/settings");
    $("#display-name").value = settings.displayName || "";
    $("#status").textContent = settings.displayName ? "저장된 값을 불러왔습니다." : "아직 저장된 값이 없습니다.";
  } catch (error) {
    toast(error.message, { error: true });
  }
}

$("#settings-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api("/api/settings", { method: "PUT", body: JSON.stringify({ displayName: $("#display-name").value }) });
    $("#status").textContent = "저장했습니다.";
    toast("저장했습니다.");
  } catch (error) {
    toast(error.message, { error: true });
  }
});

document.querySelectorAll(".segmented").forEach((group) => {
  group.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    group.querySelectorAll("button").forEach((item) => item.classList.toggle("is-selected", item === button));
  });
});

// Command palette (Ctrl+K). Register commands here as features grow.
const commands = [
  { name: "설정 저장", run: () => $("#settings-form").requestSubmit() },
  { name: "표시 이름 입력으로 이동", run: () => $("#display-name").focus() },
];
let selected = 0;

function renderPalette() {
  const query = $("#palette-input").value.trim().toLowerCase();
  const matches = commands.filter((command) => command.name.toLowerCase().includes(query));
  selected = Math.min(selected, Math.max(matches.length - 1, 0));
  $("#palette-list").replaceChildren(...matches.map((command, index) => {
    const item = document.createElement("li");
    item.textContent = command.name;
    item.setAttribute("aria-selected", String(index === selected));
    item.addEventListener("click", () => runCommand(command));
    return item;
  }));
  return matches;
}

function openPalette() {
  $("#palette").hidden = false;
  $("#palette-input").value = "";
  selected = 0;
  renderPalette();
  $("#palette-input").focus();
}

function closePalette() {
  $("#palette").hidden = true;
}

function runCommand(command) {
  closePalette();
  command.run();
}

document.addEventListener("keydown", (event) => {
  if (event.isComposing) return; // Do not break Korean IME composition.
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    $("#palette").hidden ? openPalette() : closePalette();
  } else if (!$("#palette").hidden) {
    const matches = renderPalette();
    if (event.key === "Escape") closePalette();
    if (event.key === "ArrowDown") { selected = (selected + 1) % Math.max(matches.length, 1); renderPalette(); event.preventDefault(); }
    if (event.key === "ArrowUp") { selected = (selected - 1 + matches.length) % Math.max(matches.length, 1); renderPalette(); event.preventDefault(); }
    if (event.key === "Enter" && matches[selected]) runCommand(matches[selected]);
  }
});
$("#palette-input").addEventListener("input", () => { selected = 0; renderPalette(); });
$("#palette").addEventListener("click", (event) => { if (event.target.id === "palette") closePalette(); });

loadSettings();
