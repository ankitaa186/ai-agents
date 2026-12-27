const test = require('node:test');
const assert = require('node:assert/strict');
const { initial, move, cost } = require('../engine.js');

const sail = (...stops) => stops.reduce(move, initial());

test('fresh starts, pure moves and free no-ops', () => {
  const start = initial();
  const a = move(start, 'a');
  assert.deepEqual(start, { at: 'home', fuel: 4, rescued: [], status: 'playing' });
  assert.notEqual(initial().rescued, start.rescued);
  assert.deepEqual(a, { at: 'a', fuel: 3, rescued: ['a'], status: 'playing' });
  for (const id of ['a', 'unknown', 'toString', null]) assert.equal(move(a, id), a);
});

test('every crew order wins only upon returning home on the last fuel', () => {
  for (const order of ['abc', 'acb', 'bac', 'bca', 'cab', 'cba']) {
    const aboard = sail(...order);
    assert.deepEqual(aboard, { at: order[2], fuel: 1, rescued: [...order], status: 'playing' });
    const won = move(aboard, 'home');
    assert.deepEqual(won, { at: 'home', fuel: 0, rescued: [...order], status: 'won' });
    assert.equal(move(won, 'a'), won);
  }
});

test('revisits cost fuel but never rescue the same crew twice', () => {
  assert.deepEqual(sail('a', 'b', 'a'), { at: 'a', fuel: 1, rescued: ['a', 'b'], status: 'playing' });
  assert.equal(sail('a', 'b', 'a', 'home').status, 'lost');
});

test('early return keeps crews but zero fuel offshore ends the game', () => {
  const lost = sail('a', 'home', 'b', 'c');
  assert.deepEqual(lost, { at: 'c', fuel: 0, rescued: ['a', 'b', 'c'], status: 'lost' });
  assert.equal(move(lost, 'home'), lost);
  assert.deepEqual(initial(), { at: 'home', fuel: 4, rescued: [], status: 'playing' });
});

const tide = (...stops) => stops.reduce(move, initial('tide'));

test('quotes for both missions match all directions, including free no-ops', () => {
  const stops = ['home', 'a', 'b', 'c'];
  const fares = [[0, 1, 2, 1], [1, 0, 1, 2], [2, 1, 0, 1], [1, 2, 1, 0]];
  for (const [i, from] of stops.entries()) {
    const state = tide(from);
    assert.deepEqual(stops.map(id => cost(state, id)), fares[i]);
    assert.deepEqual(stops.map(id => cost(sail(from), id)), stops.map(id => Number(id !== from)));
    assert.equal(cost(state, 'toString'), 0);
    assert.equal(move(state, from), state);
  }
});

test('tide retains an unaffordable quote and refuses to spend beyond budget', () => {
  const b = tide('b');
  assert.equal(b.fuel, 2);
  const a = move(b, 'a');
  assert.equal(a.fuel, 1);
  assert.equal(cost(a, 'c'), 2);
  assert.equal(move(a, 'c'), a);
  assert.deepEqual(move(a, 'home'), {
    mission: 'tide', at: 'home', fuel: 0, rescued: ['b', 'a'], status: 'lost'
  });
  assert.deepEqual(initial(a.mission), { ...initial(), mission: 'tide' });
});

test('tide permits only two winning routes and can strand every crew', () => {
  const wins = ['abc', 'acb', 'bac', 'bca', 'cab', 'cba']
    .filter(order => tide(...order, 'home').status === 'won');
  assert.deepEqual(wins, ['abc', 'cba']);
  const lost = tide('a', 'c', 'b');
  assert.deepEqual(lost, {
    mission: 'tide', at: 'b', fuel: 0, rescued: ['a', 'c', 'b'], status: 'lost'
  });
  assert.equal(move(lost, 'home'), lost);
});
