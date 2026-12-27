# Beacon Bay
## 1.1 · Bring three crews home
As skipper, I need to see the whole route so I can save every crew and still reach the lighthouse.

- [ ] Open index.html offline without a build, server, external assets or dependencies. A full-screen midnight chart shows illustrated shores, depth contours, luminous beacons and a distinct cutter at home.
- [ ] Start with 4 fuel and 0/3 crews. All three rescue stops and home are directly connected. Selecting any other stop moves the cutter there and spends exactly 1 fuel. Selecting the current stop spends nothing.
- [ ] First arrival at each rescue stop picks up its crew automatically. The marker and counter update once. Revisiting never duplicates a pickup.
- [ ] Home → A → B → C → home wins with 0 fuel in any crew order. Home → A → home → B → C loses with 0 fuel despite having every crew aboard.
- [ ] Show the outcome and freeze movement after either ending. Reset restores the opening state during play and after either ending.

## 1.2 · Tidal crossings
As skipper, I need to compare fuel costs before committing to a crossing.

- [ ] Keep 1.1 as the default. Switching missions starts fresh with 4 fuel. Reset keeps the selected mission.
- [ ] In the optional tide mission, home ↔ East Shoal (B) and Gull Rock (A) ↔ Drift Reef (C) cost 2 each way. All other hops cost 1.
- [ ] Show each destination’s current cost before every move, including unaffordable stops. After home → B → A, C costs 2 against 1 remaining and cannot be selected. Returning home loses.
- [ ] Only home → A → B → C → home and its reverse win. Home → A → C → B strands all three rescued crews with 0 fuel.

## 1.3 · Steer by touch or keyboard
As skipper, I need to know where I am, who still needs rescue and what each crossing costs.

- [ ] At 320×568 and 568×320 in both missions, controls, gauges, stop names, fares and dispatch fit without scrolling, clipping or covering one another. Hide or reposition the compass clear of dispatch. Give stops and Reset separate tap targets at least 44×44 CSS pixels.
- [ ] Use only the keyboard to select a mission, sail and reset. Focus stays visible on the chosen stop during play and moves to Reset on win or loss.
- [ ] Expose stop name, current location or fare, crew pickup state and any fuel shortfall to screen readers. After B → A in Tides, C still shows a 2-fuel fare and indicates it is unavailable with 1 left.
- [ ] After each crossing, one live status update gives location, remaining fuel, crews aboard and any outcome. Revisits never announce a new rescue.

## 1.4 · Follow the cutter’s wake
As skipper, I want to trace my voyage and see the cutter sail between stops.

- [ ] Draw one luminous wake segment per accepted crossing, including revisits. Keep the trail distinct from fare lines, aligned after resizing and visible through either ending. Rejected moves add nothing.
- [ ] Glide to the latest stop within 500 ms. Rapid taps or keystrokes update fuel, pickups, focus, dispatch and trail immediately for every valid move. Keep labels legible and targets usable on phones.
- [ ] Reduced motion, including a change mid-crossing, places the cutter immediately at its destination and keeps the static trail.
- [ ] Reset or mission switch mid-glide clears the trail and places the cutter at home immediately. No old movement resumes.

## 1.5 · Collect all eight voyages
As skipper, I want to see which routes I’ve mastered and what remains to discover.

- [ ] A visible Logbook control shows progress out of 8. Group collected routes by mission, with Calm out of 6 and Tides out of 2. Explain that reloading clears the log.
- [ ] Reward each win as a new or repeat route. Count each winning crew order once per mission. Losses add nothing. Celebrate all eight when the collection is complete.
- [ ] After a win or loss, show the latest outcome and sailed order in the log by full place name, starting at Beacon Light and including every revisit. Keep Reset focused at the ending.
- [ ] Reset and mission changes retain the collection. Opening the log preserves the voyage. Close or Escape returns focus to its control. Keep the log readable on both phone orientations.
