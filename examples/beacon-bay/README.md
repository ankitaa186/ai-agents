# Beacon Bay

Open [index.html](index.html) in a browser. No server, build, account or network
access is required. This fictional chart is for play only.

## Bring the crews home

Select a distress marker to sail there. You have four fuel. Pick up all three
crews and return to Beacon Light. Reaching home on your last fuel wins.
You can also use Tab and Shift+Tab to navigate, then Enter or Space to sail.

- **Calm** costs one fuel per crossing. Try all six orders.
- **Tides** charges two fuel for the gold crossings. Read the fares before
  committing to a route. Only two orders leave enough fuel to get home.
- **Logbook** keeps your distinct wins across resets and mission changes.
  Reloading or closing this page clears your collection.

## What the team learned

The example started in an empty, disposable Git project. The installer
placed Claude Code and Codex definitions there. The coordinator used the
installed John instructions in the main session and supplied installed
Codex role references to five actual workers. Three could run concurrently.
The same workers resumed for later turns. John recorded reviews and checked
the combined files before accepting each handoff.

All five stories finished. The room recorded 30 accepted assignments and
29 messages between specialists. All 11 questions received an answer from
the addressed teammate. The run used the host's own delegation tools.

| Loop | Finding and change | What was checked |
|---|---|---|
| 1 | Penny and Aria settled whether an empty tank overrides arrival at home. Dave implemented the win check first. | Remy enumerated 81 complete routes. Tess covered all six wins and the offshore loss with all crews aboard. |
| 2 | Every efficient route won, so the team added two costly tidal crossings. | Of 29 terminal routes in Tides, two won. A blocked destination still shows its cost. |
| 3 | A clipped compass and a fixed minimum height made small screens difficult to use. | Tess wrote browser assertions that John ran at five sizes, checking focus, taps, labels, collisions and status text. |
| 4 | A wider sweep found a missed 720×540 layout. The team corrected it and added a trail and interruptible movement. | Six interactive sizes plus a 28-size layout sweep. Reset, mission switching and changing motion preferences interrupt travel safely. |
| 5 | All winning routes spend four fuel, so the team chose a route collection over a fuel leaderboard. | All eight routes, repeats, losses, focus return and reload passed in Chromium. The final geometry sweep passed at 46 sizes. |

The first extended sweep compared the heading's full block width with the
Reset control. That produced false alarms where blank space extended under
the button. Measuring the text itself corrected the check. The extra height
at 720×540 was a genuine layout issue, fixed in loop 4.

See the [acceptance criteria](stories.md) and [technical decisions](design.md).
The checks cover the browser DOM and keyboard behavior. They do not verify
screen-reader speech or native agent discovery in other clients.

## Repeat the checks

From this directory, use Node.js 22 for the engine suite.

```bash
node --test tests/engine.test.js
```

For the optional browser checks, use an environment with Playwright and its
Chromium browser already available. The module accepts a fresh page opened
on the game. Run this from the same directory.

```bash
node <<'NODE'
const { chromium } = require('playwright')
const { pathToFileURL } = require('node:url')
const check = require('./tests/browser.cjs')
async function checkGame() {
  const browser = await chromium.launch()
  try {
    const sizes = [[1440,900], [390,844], [320,568], [568,320], [844,390], [720,540]]
    for (const [width, height] of sizes) {
      const page = await browser.newPage({
        viewport: {width, height}, hasTouch: width < 600, reducedMotion: 'reduce'
      })
      await page.goto(pathToFileURL('index.html').href)
      await check(page)
      console.log('Passed', width, height)
      await page.close()
    }
  } finally {
    await browser.close()
  }
}
checkGame().catch(error => { console.error(error); process.exitCode = 1 })
NODE
```

## Try your own improvement loop

Copy this example into a separate project. Install the team using the
[installation guide](../../README.md#installation) with that project's
absolute path. Start John in the new project and try this prompt.

> Run one improvement loop. Have Penny find one confusing moment in a first
> voyage and ask Aria to challenge the proposed fix. Have Dave and Tess work
> on separate files. Get an independent review from Remy and have Tess verify
> the same files. Show the actual exchange, checks, and one team lesson.
> Keep all changes local.
