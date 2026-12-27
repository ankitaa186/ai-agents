# Beacon Bay · Epic 1
## 1.1 · Rescue and return
- Open index.html via file URL. Use deferred classic scripts in order, engine.js before game.js. No imports, fetch, storage or server required.
- engine.js exposes the same DOM-free API as window.Beacon and guarded module.exports for require('./engine.js'). Export labels keyed by home, a, b, c for visible and accessible names.
- initial() returns a fresh {at:'home', fuel:4, rescued:[], status:'playing'}. rescued holds unique pickup IDs in visit order.
- move(state,id) is pure. Unknown, current and terminal selections return the unchanged state. Every other destination is directly reachable for one fuel.
- On arrival append an unseen non-home ID once. Keep crews aboard on early returns. Set status to 'won' at home with three crews, else 'lost' at zero fuel, else 'playing'.
- game.js owns current state. Use a native button per destination above the decorative SVG, with click handling for pointer and keyboard. Render cutter, markers, fuel, count and outcome from state. Reset always calls initial().
- Tess can test all six winning orders ending home at zero, loss via a → home → b → c, repeated pickups, invalid selections, terminal freeze and fresh reset. Check the chart and controls offline in a browser.
- Direct travel keeps the first chart simple. Revisit a weighted graph only when missions require different costs or blocked passages.

## 1.2 · Tidal crossings
- Preserve 1.1 exactly. Tests compare entire objects, so only initial('tide') adds mission:'tide'. Carry it through moves. Switching starts fresh, reset calls initial(state.mission).
- Add cost(state,id) to both exports. Return 0 for current or invalid IDs, otherwise the quoted fare even when unaffordable. Only in tide, home ↔ b and a ↔ c cost 2. All other crossings cost 1.
- move uses that quote. Zero quote, terminal state or insufficient fuel returns the same object. Otherwise subtract once, then apply 1.1 pickup and win-before-loss rules.
- Show the active mission and both tidal pairs. Render numeric costs on destination controls before travel, refresh on each move and include them in accessible names. Disable unaffordable destinations without hiding their fare.
- From home, ABC and CBA return home for 4. ACB, BAC, BCA and CAB each require 6. Each stop has two unit-cost exits, so positive fuel always permits a move, and every move reduces fuel.
- Test home → b → a (4 → 2 → 1). Attempting c leaves state intact. Going home instead loses with two crews and zero fuel. Rerun all 1.1 checks.

## 1.3 · Touch and keyboard
- V2 forces a 560px chart at 568×320. Override both height floors in short landscape, compact header and dispatch, and place labels beside markers where needed. Keep shared chart anchors, hide the compass when crowded, and reserve separate 44×44px stop and Reset targets.
- Retain native controls and visible focus. Reuse button nodes, keep keyboard focus on arrival, then focus Reset when terminal buttons disable. Include name, Here or fare, waiting or rescued and any shortfall in accessible names. Preserve visible blocked fares.
- Keep one atomic, polite #dispatch status. Include arrival, fuel, crew total and outcome, with visually hidden details if needed. Announce a pickup only when rescued.length increases. No engine changes.
- Tess supplies tests/browser.cjs exporting async function(page). John passes a loaded file page at 320×568, 568×320, 390×844, 844×390 and 1440×900. Use built-in assertions, no package install.
- Before actions can auto-scroll, check document extents, viewport bounds, target sizes, center hit tests and intersections of .label (including .fare), controls and #dispatch in both missions. Check visible compass clearance.
- Tab to Mission, choose Tides with arrows, use Tab/Shift+Tab and Space/Enter for B → A. Assert focus ring, current stop, status and disabled C with 2 fuel quoted. Return home to lose, reset and win via ABC → home. Check Reset focus at both endings and a Calm revisit. DOM checks cannot prove audible speech.

## 1.4 · Sailed route and cutter
- Leave engine.js unchanged. Only when move returns a new object, append one SVG line to #sea #wake from Chart.points[old.at] to Chart.points[next.at]. Include revisits and terminal legs. Use non-scaling mint strokes distinct from dashed fares, below labels and outside hit testing.
- Commit state, wake, status and focus synchronously. Keep one visual animation on #cutter. Measure its current screen position, cancel any glide, render the destination including docking offset, then animate the translate delta to zero over 360 ms with ease-out. Preserve the existing centering transform. Never gate input or change state on finish.
- Reset and mission switch cancel motion, empty #wake and render home immediately. Skip motion under prefers-reduced-motion or absent animation support. Cancel on a live change to reduce while keeping the route and latest location.
- Tess can inspect #wake line coordinates and #cutter.getAnimations() in the same browser evaluation as rapid A → B. Check both legs, fuel 2, one active glide ≤500 ms and correct final position. Await animation completion without sleeps. Interrupt separate trips with Reset, mission switch and reduced motion. Verify unchanged legs on no-ops and blocked moves, retained final route, instant reduced travel and 1.3 regressions.
- After resizing, compare each endpoint transformed by the SVG screen matrix with its matching stop center. Keep stop labels stacked above the gliding cutter.

## 1.5 · Ship’s log
- Keep page-local data in game.js. Start each trip with home, append only accepted destinations in sail(), and snapshot mission, outcome and a copy of the full trip on either ending. restart() resets only the active trip. No engine or storage change.
- On win only, choose the calm or tide Set using state.mission or calm by default. Check membership before adding rescued.join('') once. Derive all totals from Set sizes. Use the existing hint and announcement for new, repeat or eighth-route feedback. Preserve Reset focus.
- Visible #log-open shows Logbook N/8. Give it a 44px target above #stops with pointer events enabled. Compact the header on narrow screens. Open a named native #logbook dialog only on request, focus #log-close and return focus to the opener on Close or Escape.
- Use a midnight panel, gold numerals and mint checkmarks. Wrap names and scroll inside the viewport with Close reachable. Explain reload clearing. Show #log-latest with outcome and full itinerary via labels. Group collected names in #log-calm and #log-tide with N/6 and N/2. Use one li per collected order with data-order such as abc, scoped by section. Refresh lists without duplicate IDs.
- Tess starts collection checks on a fresh reload because the existing browser suite wins Tides. Verify a loss with revisits, repeat ABC, ABC in both modes, all eight orders, Reset and switch retention, fresh reload, and keyboard and tap dismissal mid-voyage. Check focus, unchanged fuel and wake, and compact layout including 720×540.
