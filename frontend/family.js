async function run(action, button) {
  if (button) button.disabled = true;
  $("error").textContent = "";
  try {
    await action();
  } catch (e) {
    $("error").textContent = e.message;
  } finally {
    if (button) button.disabled = false;
  }
}
function submit(key, action) {
  $(key).onsubmit = (e) => {
    e.preventDefault();
    run(() => action(Object.fromEntries(new FormData(e.target))), e.submitter);
  };
}
submit("patient", async (data) => {
  const p = await api("/patients", data);
  location.search = "?patient=" + p.id;
});
submit("manual", async (data) => {
  await api(root + "/doses", data);
  $("manual").reset();
  await refresh();
});
function list(key, items) {
  $(key).replaceChildren();
  if (!items.length)
    $(key).textContent =
      key === "events"
        ? "No reminders yet."
        : "Add a dose or upload a prescription below.";
  for (const item of items) {
    const line = document.createElement("div");
    line.className = "line";
    line.append(
      item.time +
        " · " +
        item.drug +
        " · " +
        item.dose +
        " " +
        (item.with_food === "none" ? "" : item.with_food + " food"),
    );
    const control = document.createElement(item.status ? "span" : "button");
    control.textContent = item.status || "Fire reminder now (demo)";
    control.className = item.status ? "status " + item.status : "secondary";
    if (!item.status)
      control.onclick = () =>
        run(async () => {
          await api(root + "/doses/" + item.id + "/fire", {});
          await refresh();
        }, control);
    line.append(control);
    $(key).append(line);
  }
}
async function refresh() {
  const [events, doses] = await Promise.all(
    ["dashboard", "doses"].map((path) => api(root + "/" + path)),
  );
  list("events", events);
  list("schedule", doses);
  await weather();
}
if (id) {
  $("setup").hidden = true;
  $("home").hidden = false;
  $("elder").hidden = false;
  $("elder").href = "elder.html?patient=" + encodeURIComponent(id);
  const poll = () =>
    refresh().catch((e) => ($("error").textContent = e.message));
  poll();
  setInterval(poll, 5000);
}
let version = 0;
for (const key of ["file", "camera"])
  $(key).onchange = (e) =>
    run(async () => {
      const file = e.target.files[0];
      if (!file) return;
      const token = ++version;
      $("review").hidden = $("preview").hidden = $("read").disabled = true;
      $("result").textContent = "";
      $(key === "file" ? "camera" : "file").value = "";
      if (
        file.size > 4000000 ||
        !["image/png", "image/jpeg"].includes(file.type)
      )
        throw Error("Choose a JPEG or PNG up to 4 MB.");
      const reader = new FileReader();
      reader.onload = () => {
        if (token !== version) return;
        $("preview").src = reader.result;
        $("preview").hidden = $("read").disabled = false;
      };
      reader.readAsDataURL(file);
    });
function addRow(item = {}) {
  const row = document.createElement("fieldset");
  const low =
    (item.confidence ?? 0) < 0.8 || Object.values(item).includes(null);
  row.innerHTML =
    '<legend>Medicine</legend><strong></strong><p></p><label>Medicine<input name="drug" required></label><label>Dose<input name="dose" required></label><label>Times · HH:MM, HH:MM<input name="times" required></label><label>Food<select name="with_food" required><option value="">Check timing</option><option>none</option><option>before</option><option>after</option></select></label><label>Confidence (0–1)<input name="confidence" type="number" step="any" min="0" max="1"></label><label>Source line<input name="source_line"></label><button type="button" class="secondary">Delete row</button>';
  if (low) {
    row.className = "warning";
    row.querySelector("strong").textContent = "Please double check this";
  }
  row.querySelector("p").textContent =
    "Printed line · " + (item.source_line || "Verify against the photo");
  for (const field of row.querySelectorAll("[name]"))
    field.value =
      field.name === "times"
        ? item.times?.join(", ") || ""
        : (item[field.name] ?? "");
  row.querySelector("button").onclick = () => row.remove();
  $("rows").append(row);
}
$("extra").onclick = () => addRow();
$("read").onclick = () =>
  run(async () => {
    const token = version;
    $("review").hidden = true;
    $("result").textContent = "Reading…";
    try {
      const result = await api(root + "/prescription", {
        image: $("preview").src.split(",")[1],
      });
      if (token !== version) return;
      $("title").textContent = result.mock
        ? "Sample draft · mock data, independent of photo"
        : "Draft · review before saving";
      $("ocr").textContent = result.ocr;
      $("rows").replaceChildren();
      result.draft.forEach(addRow);
      $("review").hidden = false;
    } finally {
      $("result").textContent = "";
    }
  }, $("read"));
submit("confirm", async () => {
  const items = Array.from($("rows").children, (row) => {
    const item = Object.fromEntries(
      Array.from(row.querySelectorAll("[name]"), (f) => [
        f.name,
        f.value.trim(),
      ]),
    );
    item.times = item.times.split(",").map((t) => t.trim());
    item.confidence = Number(item.confidence);
    item.source_line ||= null;
    return item;
  });
  const saved = await api(root + "/prescription/confirm", { items });
  $("review").hidden = true;
  $("result").textContent = saved.length + " daily reminders saved.";
  await refresh();
});
async function weather() {
  const { city, days, today } = await api(root + "/weather");
  const w = days[today];
  const cold = ["COLD", "SEVERE_COLD"].includes(w?.level);
  $("forecast").textContent =
    city +
    " · " +
    (cold
      ? "High risk day: cold wave"
      : w?.fog
        ? "Low visibility"
        : w?.level === "NORMAL"
          ? "Normal day"
          : "Forecast unavailable") +
    (w?.simulated ? " · Simulated" : "");
  $("weather").classList.toggle("warning", cold || !!w?.fog);
  $("chips").replaceChildren();
  for (const date of Object.keys(days).sort().reverse()) {
    const chip = document.createElement("span"),
      day = days[date];
    chip.className =
      "status " + (day.level === "NORMAL" && !day.fog ? "TAKEN" : "PENDING");
    chip.textContent =
      date.slice(5) +
      " · " +
      day.level.replace("_", " ") +
      (day.fog ? " · FOG" : "") +
      (day.simulated ? " · simulated" : "");
    $("chips").append(chip);
  }
}
for (const [key, level] of [
  ["simulate", "SEVERE_COLD"],
  ["normal", "NORMAL"],
])
  $(key).onclick = () =>
    run(async () => {
      await api(root + "/weather/simulate", { level });
      await weather();
    }, $(key));
async function digest(generate) {
  const d = await api(root + (generate ? "/digest" : "/digest/latest"));
  if (!d.generated_at) return;
  $("numbers").textContent =
    d.start +
    " – " +
    d.end +
    " · " +
    d.taken +
    "/" +
    d.total +
    " taken · " +
    d.adherence +
    "% · " +
    d.escalations +
    " escalations · Most missed: " +
    (d.most_missed.join(", ") || "none");
  $("summary").textContent = d.summary + " (" + d.source + ")";
}
if (id) run(() => digest(false));
$("generate").onclick = () => run(() => digest(true), $("generate"));
