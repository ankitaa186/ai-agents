(function () {
  "use strict";

  const labels = Object.freeze({
    home: "Beacon Light",
    a: "Gull Rock",
    b: "East Shoal",
    c: "Drift Reef"
  });

  function initial(mission) {
    const state = { at: "home", fuel: 4, rescued: [], status: "playing" };
    if (mission === "tide") state.mission = mission;
    return state;
  }

  const tidal = { home: "b", b: "home", a: "c", c: "a" };
  function cost(state, id) {
    if (id === state.at || typeof id !== "string" || !Object.hasOwn(labels, id)) return 0;
    return state.mission === "tide" && tidal[state.at] === id ? 2 : 1;
  }

  function move(state, id) {
    const fare = cost(state, id);
    if (state.status !== "playing" || !fare || fare > state.fuel) return state;

    const fuel = state.fuel - fare;
    const rescued = id === "home" || state.rescued.includes(id)
      ? state.rescued : [...state.rescued, id];
    const safe = id === "home" && rescued.length === 3;
    return { ...state, at: id, fuel, rescued, status: safe ? "won" : fuel === 0 ? "lost" : "playing" };
  }

  const api = { labels, initial, move, cost };
  if (typeof window !== "undefined") window.Beacon = api;
  if (typeof module !== "undefined") module.exports = api;
})();
