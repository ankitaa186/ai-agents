const assert = require('node:assert/strict');

async function layout(page) {
  const issues = await page.evaluate(() => {
    const errors = [];
    const root = document.documentElement;
    if (scrollX || scrollY || root.scrollWidth > innerWidth || root.scrollHeight > innerHeight)
      errors.push('page scrolls');
    const boxes = [];
    for (const el of document.querySelectorAll(
      '#mission, #reset, #log-open, .instruments section, [data-stop], .label, .fare, #dispatch, #compass'
    )) {
      const r = el.getBoundingClientRect();
      if (el.id === 'compass' && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
      const name = el.id || el.dataset.stop || el.textContent.trim();
      if (!r.width || !r.height || r.left < -0.5 || r.top < -0.5 ||
          r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5) errors.push(name + ' outside viewport');
      if (el.matches('button') && Math.min(r.width, r.height) < 44) errors.push(name + ' too small');
      if (el.matches('button, select') && !el.contains(document.elementFromPoint(r.x + r.width/2, r.y + r.height/2)))
        errors.push(name + ' obscured');
      for (const b of boxes) {
        if (b.el.contains(el)) continue;
        if (Math.min(r.right, b.r.right) - Math.max(r.left, b.r.left) > 1 &&
            Math.min(r.bottom, b.r.bottom) - Math.max(r.top, b.r.top) > 1)
          errors.push(name + ' overlaps ' + b.name);
      }
      boxes.push({ el, r, name });
    }
    return errors;
  });
  assert.deepEqual(issues, []);
}

module.exports = async function (page) {
  const press = key => page.keyboard.press(key);
  const stop = id => '[data-stop="' + id + '"]';
  const focused = selector => page.locator(selector).evaluate(el => {
    const style = getComputedStyle(el);
    return el.matches(':focus-visible') && parseFloat(style.outlineWidth) > 0;
  });
  async function tabTo(selector, reverse = false) {
    for (let i = 0; i < 10; i++) {
      if (await focused(selector)) return;
      await press(reverse ? 'Shift+Tab' : 'Tab');
    }
    assert.fail('No visible keyboard focus on ' + selector);
  }
  const status = page.locator('#dispatch');
  const names = { a: 'Gull Rock', b: 'East Shoal', c: 'Drift Reef', home: 'Beacon Light' };
  async function sail(id, fuel, crews, key = 'Enter') {
    await tabTo(stop(id), id === 'home' || key === 'Space');
    await press(key);
    assert.ok(await focused(fuel ? stop(id) : '#reset'), 'focus after ' + id);
    const text = await status.textContent();
    for (const fragment of [names[id], fuel + ' fuel left', crews + ' of 3 crews aboard'])
      assert.ok(text.includes(fragment), 'missing ' + fragment + ' in ' + text);
    assert.equal(await page.locator(stop(id)).getAttribute('aria-current'), 'true');
  }

  await layout(page);
  assert.equal(await page.locator('[role="status"]').count(), 1);
  assert.equal(await status.getAttribute('aria-live'), 'polite');
  assert.equal(await status.getAttribute('aria-atomic'), 'true');
  await tabTo('#mission');
  await press('ArrowDown');
  assert.equal(await page.inputValue('#mission'), 'tide');
  await layout(page);
  await sail('b', 2, 1);
  await sail('a', 1, 2, 'Space');
  assert.match(await page.locator(stop('a')).getAttribute('aria-label'), /Gull Rock.*Here.*rescued/i);
  const c = page.locator(stop('c'));
  assert.ok(await c.isDisabled());
  assert.match(await c.locator('.fare').innerText(), /2 fuel/i);
  assert.match(await c.getAttribute('aria-label'), /Drift Reef.*2 fuel.*waiting.*unavailable.*1 fuel left/i);
  await layout(page);
  await c.evaluate(el => el.click());
  await wake(page, ['b', 'a']);
  await sail('home', 0, 2);
  await wake(page, ['b', 'a', 'home']);
  assert.match(await status.textContent(), /out of fuel/i);
  await press('Enter');
  assert.equal(await page.inputValue('#mission'), 'tide');
  await sail('a', 3, 1);
  await sail('b', 2, 2);
  await sail('c', 1, 3);
  await sail('home', 0, 3);
  await wake(page, ['a', 'b', 'c', 'home']);
  assert.match(await status.textContent(), /all crews home/i);
  await tabTo('#mission', true);
  await press('ArrowUp');
  assert.equal(await page.inputValue('#mission'), 'calm');
  await sail('a', 3, 1);
  await sail('b', 2, 2);
  await sail('a', 1, 2, 'Space');
  await wake(page, ['a', 'b', 'a']);
  assert.match(await page.textContent('#message'), /back at Gull Rock/i);
  await tabTo('#reset', true);
  await press('Enter');
  assert.equal(await page.textContent('#fuel'), '4');
  await motion(page);
  await logbook(page, tabTo);
};

async function wake(page, hops, landed = false) {
  await page.evaluate(({ hops, landed }) => {
    const route = ['home', ...hops];
    const lines = document.querySelectorAll('#sea #wake line');
    if (lines.length !== hops.length) throw Error('wrong wake length for ' + route);
    function at(id, point) {
      const box = document.querySelector('[data-stop="' + id + '"]').getBoundingClientRect();
      if (Math.hypot(point.x - box.x - box.width/2, point.y - box.y - box.height/2) > 1)
        throw Error('misaligned at ' + id);
    }
    lines.forEach((line, i) => {
      for (const end of [1, 2]) {
        const p = new DOMPoint(line['x' + end].baseVal.value, line['y' + end].baseVal.value);
        at(route[i + end - 1], p.matrixTransform(line.getScreenCTM()));
      }
    });
    if (!landed) return;
    const boat = document.querySelector('#cutter');
    if (boat.getAnimations().length) throw Error('unexpected motion');
    const box = boat.getBoundingClientRect(), css = getComputedStyle(boat);
    at(route.at(-1), { x: box.x + box.width/2 - parseFloat(css.marginLeft),
                       y: box.y + box.height/2 - parseFloat(css.marginTop) });
  }, { hops, landed });
}

async function motion(page) {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  const cutter = page.locator('#cutter');
  const duration = await cutter.evaluate(boat => {
    for (const id of ['a', 'a', 'b']) document.querySelector('[data-stop="' + id + '"]').click();
    return boat.getAnimations().map(a => a.effect.getComputedTiming().endTime);
  });
  assert.ok(duration.length === 1 && duration[0] > 0 && duration[0] <= 500, 'one short glide');
  assert.equal(await page.textContent('#fuel'), '2');
  assert.equal(await page.textContent('#count'), '2');
  assert.match(await page.textContent('#announcement'), /East Shoal/);
  await cutter.evaluate(boat => Promise.all(boat.getAnimations().map(a => a.finished)).then(() => true));
  await wake(page, ['a', 'b'], true);
  const size = page.viewportSize();
  await page.setViewportSize({ width: size.width + 23, height: size.height + 17 });
  await wake(page, ['a', 'b'], true);
  await page.setViewportSize(size);

  // Interrupt before the frame advances, independent of browser or host speed.
  for (const action of ['reset', 'mission', 'reduce']) {
    await cutter.evaluate((boat, action) => {
      document.querySelector('[data-stop="c"]').click();
      const [glide] = boat.getAnimations();
      if (!glide) throw Error('no glide to interrupt');
      if (action === 'reset') document.querySelector('#reset').click();
      if (action === 'mission') {
        const select = document.querySelector('#mission');
        select.value = 'tide';
        select.dispatchEvent(new Event('change'));
      }
      if (action === 'reduce') glide.pause();
      else if (glide.playState !== 'idle') throw Error(action + ' did not cancel');
    }, action);
    if (action === 'reduce') {
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.waitForFunction(() => !document.querySelector('#cutter').getAnimations().length,
        null, { timeout: 1500 });
      await wake(page, ['c'], true);
    } else await wake(page, [], true);
  }
  await page.locator('[data-stop="b"]').click();
  await wake(page, ['c', 'b'], true);
  await page.locator('#mission').selectOption('calm');
  await wake(page, [], true);
}

async function logbook(page, tabTo) {
  const dialog = page.locator('#logbook');
  const activate = await page.evaluate(() => navigator.maxTouchPoints > 0) ? 'tap' : 'click';
  const progress = async n => {
    const text = await page.innerText('#log-open');
    assert.match(text, /logbook/i);
    assert.ok(text.replace(/\s/g, '').includes(n + '/8'), text);
  };
  async function show(keyboard = false) {
    if (keyboard) {
      await tabTo('#log-open');
      await page.keyboard.press('Enter');
    } else await page.locator('#log-open')[activate]();
    assert.ok(await dialog.evaluate(el => el.matches(':modal') && document.activeElement.id === 'log-close'));
    assert.match(await dialog.innerText(), /reload.*clear/i);
  }
  async function close(keyboard = false) {
    if (keyboard) await page.keyboard.press('Escape');
    else await page.locator('#log-close')[activate]();
    await dialog.waitFor({ state: 'hidden', timeout: 1500 });
    assert.equal(await page.evaluate(() => document.activeElement.id), 'log-open');
  }
  const navigate = ids => page.evaluate(ids => {
    for (const id of ids) document.querySelector('[data-stop="' + id + '"]').click();
  }, ids);

  await progress(1); // Tides ABC from the keyboard checks
  await page.reload();
  await progress(0);
  await navigate(['a']);
  for (const keyboard of [true, false]) {
    await show(keyboard);
    await close(keyboard);
    assert.equal(await page.textContent('#fuel'), '3');
    await wake(page, ['a'], true);
  }
  await navigate(['b', 'a', 'home']);
  await progress(0);
  await show();
  assert.match(await page.innerText('#log-latest'), /Lost.*Beacon Light.*Gull Rock.*East Shoal.*Gull Rock.*Beacon Light/is);
  await close();

  const routes = { calm: ['abc', 'acb', 'bac', 'bca', 'cab', 'cba'], tide: ['abc', 'cba'] };
  let total = 0;
  for (const [mission, orders] of Object.entries(routes)) {
    await page.selectOption('#mission', mission);
    await progress(total);
    for (const [i, order] of ['abc', ...orders].entries()) {
      await page.locator('#reset').evaluate(el => el.click());
      await progress(total);
      await navigate([...order, 'home']);
      assert.equal(await page.evaluate(() => document.activeElement.id), 'reset');
      const repeat = i === 1;
      if (!repeat) total++;
      await progress(total);
      assert.match(await page.innerText('#hint'), repeat ? /repeat route/i : /new route/i);
    }
  }
  assert.match(await page.textContent('#announcement'), /all 8 routes collected/i);
  await layout(page);
  await show();
  assert.match(await page.innerText('#log-latest'), /Won.*Beacon Light.*Drift Reef.*East Shoal.*Gull Rock.*Beacon Light/is);
  for (const [mission, orders] of Object.entries(routes)) {
    const group = page.locator('#log-' + mission);
    assert.ok((await group.innerText()).replace(/\s/g, '').includes(orders.length + '/' + orders.length));
    assert.deepEqual(await group.locator('li').evaluateAll(rows => rows.map(r => r.dataset.order).sort()), orders);
  }
  assert.ok(await dialog.evaluate(el => {
    const box = el.getBoundingClientRect();
    return box.top >= 0 && box.left >= 0 && box.right <= innerWidth && box.bottom <= innerHeight &&
      el.scrollWidth <= el.clientWidth + 1;
  }), 'logbook must fit inside the viewport without horizontal scrolling');
  await close();
}
