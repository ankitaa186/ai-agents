(() => {
  "use strict";
  const { labels, initial, move, cost } = window.Beacon;
  const byId = id => document.getElementById(id);
  let state = initial();
  let trip = ["home"];
  let latest;
  const collection = { calm: new Set(), tide: new Set() };
  const total = () => collection.calm.size + collection.tide.size;
  const itinerary = stops => stops.map(id => labels[id]).join(" → ");

  function recordVoyage() {
    const mission = state.mission || "calm";
    latest = { mission, outcome: state.status, stops: [...trip] };
    if (state.status !== "won") return;
    const routes = collection[mission];
    const order = state.rescued.join("");
    if (routes.has(order)) return "Repeat route. Try a different order.";
    routes.add(order);
    byId("progress").textContent = `${total()}/8`;
    return total() === 8 ? "New route! All 8 routes collected!" : `New route! ${total()}/8 collected.`;
  }

  const log = byId("logbook");
  byId("log-open").addEventListener("click", () => {
    byId("log-summary").textContent = total() === 8 ? "All 8 routes collected, skipper!" :
      `${total()} of 8 routes collected`;
    if (latest) {
      const result = latest.outcome === "won" ? "Won" : "Lost";
      const mission = latest.mission === "tide" ? "Tides" : "Calm";
      byId("log-latest").querySelector("p").textContent =
        `${mission} · ${result} — ${itinerary(latest.stops)}`;
    }
    for (const [mission, routes] of Object.entries(collection)) {
      const section = byId("log-" + mission);
      section.querySelector("span").textContent = `${routes.size}/${mission === "tide" ? 2 : 6}`;
      section.querySelector("p").hidden = routes.size > 0;
      const list = section.querySelector("ul");
      list.replaceChildren();
      for (const order of routes) {
        const item = document.createElement("li");
        item.dataset.order = order;
        item.textContent = itinerary([...order]);
        list.append(item);
      }
    }
    log.showModal();
    log.querySelector(".log-pages").scrollTop = 0;
  });
  byId("log-close").addEventListener("click", () => log.close());
  log.addEventListener("close", () => byId("log-open").focus({ preventScroll: true }));

  const lighthouse = `<svg class="light" viewBox="0 0 100 108" aria-hidden="true">
    <path fill="#ffd66e" opacity=".23" d="M49 25L-100 -6V29ZM51 25L200 -27V9Z"/>
    <path fill="#0c2634" stroke="#b3d8c2" stroke-width="2" d="M6 90L18 78 38 74 60 76 82 87 94 97 59 102 44 98 23 100Z"/>
    <g stroke="#112637" stroke-width="2.5" stroke-linejoin="round">
      <path fill="#f8edc7" d="M39 34H61L69 86H31Z"/>
      <path fill="#f56c54" stroke="none" d="M38 42L63 52 65 65 36 54ZM34 67L67 80 68 85H48L33 79Z"/>
      <path fill="#081d2e" d="M46 86V74Q50 70 54 74V86M48 55v-6h4v6"/>
      <path fill="#ffcf5b" d="M40 16H60V32H40Z"/>
      <path fill="#f7664f" d="M34 17L50 5 66 17ZM33 31H67V37H33Z"/>
      <path d="M50 5V0M32 31V24H68V31" fill="none"/>
    </g>
    <circle cx="50" cy="24" r="6" fill="#fffaaf" class="beam"/>
  </svg>`;
  const cutter = byId("cutter");
  const wake = byId("wake");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let glide;
  reducedMotion.addEventListener("change", () => glide?.cancel());

  cutter.innerHTML = `<svg viewBox="0 0 65 65">
    <g transform="rotate(49 32 32)" stroke="#09202c" stroke-width="2" stroke-linejoin="round">
      <path d="M15 53Q9 41 17 26M49 53Q55 41 47 26M24 57L23 61M41 57L42 61" fill="none" stroke="#b4f3e9"/>
      <path d="M32 3Q53 19 44 54L20 54Q12 20 32 3Z" fill="#ffd45c"/>
      <path d="M32 9Q42 19 42 29H22Q22 19 32 9Z" fill="#fa8637"/>
      <rect x="22" y="24" width="20" height="19" rx="4" fill="#ffefc6"/>
      <path d="M25 30H39M25 47H39M32 25V16" fill="none"/>
      <rect x="29" y="33" width="6" height="6" stroke="none" fill="#f88635"/>
    </g>
  </svg>`;
  function position(el, id) {
    const [x, y] = Chart.points[id];
    el.style.left = x / 14 + "%";
    el.style.top = y / 9 + "%";
  }
  function sail(id) {
    const next = move(state, id);
    if (next === state) return;

    const start = cutter.getBoundingClientRect();
    glide?.cancel();
    const [x1, y1] = Chart.points[state.at];
    const [x2, y2] = Chart.points[next.at];
    const leg = document.createElementNS("http://www.w3.org/2000/svg", "line");
    for (const [key, value] of Object.entries({ x1, y1, x2, y2 })) leg.setAttribute(key, value);
    wake.append(leg);

    const pickup = next.rescued.length > state.rescued.length;
    state = next;
    trip.push(id);
    const reward = state.status === "playing" ? null : recordVoyage();
    render(pickup, reward);
    if (state.status !== "playing") byId("reset").focus({ preventScroll: true });

    // The destination is already committed. Animate only the visual offset.
    const end = cutter.getBoundingClientRect();
    const dx = end.left - start.left, dy = end.top - start.top;
    const heading = Math.atan2(dy, dx) * 180 / Math.PI + 41;
    cutter.firstElementChild.style.transform = `rotate(${heading}deg)`;
    if (reducedMotion.matches || !cutter.animate) return;
    glide = cutter.animate([
      { transform: `translate(-50%, -50%) translate(${-dx}px, ${-dy}px)` },
      { transform: "translate(-50%, -50%) translate(0, 0)" }
    ], { duration: 360, easing: "ease-out" });
  }

  const buttons = Object.entries(labels).map(([id, name]) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.stop = id;
    button.innerHTML = (id === "home" ? lighthouse : '<span class="signal" aria-hidden="true"></span>') +
      `<span class="label">${name}<small class="fare"></small></span>`;
    position(button, id);
    button.addEventListener("click", () => sail(id));
    byId("stops").append(button);
    return button;
  });
  function restart(mission) {
    glide?.cancel();
    wake.replaceChildren();
    cutter.firstElementChild.style.transform = "";
    trip = ["home"];
    state = initial(mission);
    render();
  }
  byId("mission").addEventListener("change", event => restart(event.target.value));
  byId("reset").addEventListener("click", () => restart(state.mission));

  function render(pickup = false, reward = null) {
    const {at, fuel, rescued, status} = state;
    const tide = state.mission === "tide";
    byId("mission").value = state.mission || "calm";
    document.body.classList.toggle("tide", tide);
    byId("fuel").textContent = fuel;
    byId("count").textContent = rescued.length;
    byId("gauge").innerHTML = Array.from({length: 4}, (_, i) =>
      `<i class="${i < fuel ? "full" : ""}"></i>`).join("");
    position(cutter, at);
    cutter.classList.toggle("docked", at === "home");
    for (const button of buttons) {
      const id = button.dataset.stop;
      button.setAttribute("aria-current", String(id === at));
      const fare = cost(state, id);
      const blocked = fare > fuel && status === "playing";
      button.disabled = blocked || status !== "playing";
      button.classList.toggle("blocked", blocked);
      const quote = fare ? `${fare} fuel` : "Here";
      button.querySelector(".fare").textContent = quote;
      const saved = rescued.includes(id);
      const crew = id === "home" ? "home station" : saved ? "crew rescued" : "crew waiting";
      const shortfall = blocked ? `, unavailable, ${fuel} fuel left` : "";
      button.setAttribute("aria-label", `${labels[id]}, ${quote}, ${crew}${shortfall}`);
      if (id === "home") continue;
      button.classList.toggle("saved", saved);
      button.querySelector(".signal").textContent = saved ? "✓" : "!";
    }
    const ending = status !== "playing";
    byId("channel").textContent = ending ? "Voyage report" : "Radio dispatch";
    const [title, hint] = status === "won" ? ["All crews home!", reward] :
      status === "lost" ? ["Out of fuel", "Rescue failed. Reset to try a different route."] :
      rescued.length === 3 ? ["All crews aboard", "Return to Beacon Light to bring everyone home."] :
      fuel === 4 ? ["Rescue all three crews", tide ? "Return home. Gold routes cost 2 fuel." : "Select each signal, then return home."] :
      [pickup ? labels[at] + " crew aboard" : "Back at " + labels[at],
       `${3 - rescued.length} still waiting. ${tide ? "Gold routes cost 2 fuel." : "Each crossing costs 1 fuel."}`];
    byId("message").textContent = title;
    byId("hint").textContent = hint;
    // Keep the live region to a single accessible text change per crossing.
    byId("announcement").textContent =
      `${title}. ${labels[at]}. ${fuel} fuel left. ${rescued.length} of 3 crews aboard. ${hint}`;
  }
  render();
})();
