const $ = (id) => document.getElementById(id);

async function j(url, opt) {
  const r = await fetch(url, opt);
  const type = r.headers.get("Content-Type") || "";
  if (!type.includes("json")) {
    return { blob: await r.blob(), status: r.status, type };
  }
  const data = await r.json();
  if (data && typeof data === "object") data._status = r.status;
  return data;
}

function showLast(label, data) {
  $("last").textContent = label + ": " + JSON.stringify(data, null, 2);
}

function cell(k, v) {
  return `<div class="cell"><b>${k}</b>${v}</div>`;
}

function draw(pos, target) {
  const c = $("track");
  const ctx = c.getContext("2d");
  ctx.clearRect(0, 0, c.width, c.height);
  ctx.strokeStyle = "#3a4a5a";
  ctx.beginPath();
  ctx.moveTo(20, 70);
  ctx.lineTo(c.width - 20, 70);
  ctx.stroke();
  for (let i = 0; i <= 10; i++) {
    const x = 20 + (c.width - 40) * (i / 10);
    ctx.fillStyle = "#8aa";
    ctx.fillRect(x - 1, 58, 2, 24);
    ctx.fillText(i === 0 ? "HOME" : "M" + i, x - 10, 40);
  }
  const x = (p) => 20 + (c.width - 40) * Math.max(0, Math.min(25, p || 0)) / 25;
  if (target != null) {
    ctx.fillStyle = "#f0b429";
    ctx.beginPath();
    ctx.arc(x(target), 70, 6, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = "#3dd6c6";
  ctx.beginPath();
  ctx.arc(x(pos), 70, 9, 0, Math.PI * 2);
  ctx.fill();
}

async function refresh() {
  const plant = await j("/demo/plant");
  $("motion").innerHTML = [
    cell("позиція, м", plant.position_m),
    cell("ціль, м", plant.target_m),
    cell("швидкість, м/с", plant.speed_mps),
    cell("прискорення", plant.accel_mps2),
    cell("залишок, м", plant.remaining_m),
    cell("кадри Owner", plant.owner_frames),
  ].join("");
  $("states").innerHTML = [
    cell("ARM", plant.armed),
    cell("HOLD", plant.hold),
    cell("SERVICE", plant.service),
    cell("гальма", plant.brake),
    cell("STOP", plant.stop),
    cell("DEMO", "так"),
  ].join("");
  draw(plant.position_m, plant.target_m);
  try {
    const st = await j("/demo/backend-state");
    $("backend").textContent = JSON.stringify({
      transport: st.transport,
      phase: st.phase,
      stop: st.stop,
      armed: st.armed,
      service: st.service,
      plan: st.plan,
      fresh: st.fresh,
    }, null, 2);
  } catch (e) {
    $("backend").textContent = "Backend недоступний";
  }
}

const missions = {
  "home-m4": { name: "HOME-M4", map_id: "ugv1-demo-corridor-25m", type: "GO_TO_MARKER", marker_id: 4 },
  "m4-m2": { name: "M4-M2", map_id: "ugv1-demo-corridor-25m", type: "GO_TO_MARKER", marker_id: 2 },
  "m2-127": { name: "M2-12.7", map_id: "ugv1-demo-corridor-25m", type: "GO_TO_DISTANCE", m: 12.7 },
  "127-home": { name: "HOME", map_id: "ugv1-demo-corridor-25m", type: "RETURN_HOME" },
};

document.body.addEventListener("click", async (ev) => {
  const t = ev.target;
  if (t.dataset.plan) {
    const data = await j("/demo/operator", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "PLAN", mission: missions[t.dataset.plan] }) });
    showLast("PLAN " + t.dataset.plan, data);
  } else if (t.dataset.act) {
    const data = await j("/demo/operator", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: t.dataset.act }) });
    showLast(t.dataset.act, data);
  } else if (t.dataset.fault) {
    const name = t.dataset.fault;
    const data = await j("/demo/fault", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(name === "clear" ? { name: "clear" } : { name, enabled: true }) });
    showLast("FAULT " + name, data);
  } else if (t.dataset.log === "zip") {
    const data = await j("/demo/logs/engineering?format=zip");
    if (data.blob) {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(data.blob);
      a.download = "ugv1-demo-diagnostic.zip";
      a.click();
      $("logs").textContent = "ZIP DEMO: " + data.blob.size + " байт, статус " + data.status;
    } else {
      $("logs").textContent = JSON.stringify(data, null, 2);
    }
  } else if (t.dataset.log) {
    const data = await j("/demo/logs/" + t.dataset.log);
    const rows = Array.isArray(data) ? data : [];
    $("logs").textContent = t.dataset.log + " · показано останні " + rows.length + " записів\n" + JSON.stringify(rows.slice(-8), null, 2);
  }
  refresh();
});

setInterval(refresh, 250);
refresh();
