const API_BASE = "http://localhost:5000";
const $ = (id) => document.getElementById(id);
const id = new URLSearchParams(location.search).get("patient");
const root = "/patients/" + encodeURIComponent(id);
async function api(path, data) {
  const r = await fetch(
    API_BASE + path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const result = await r.json();
  if (!r.ok) throw Error(result.error || "Request failed");
  return result;
}
