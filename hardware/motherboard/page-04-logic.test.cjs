'use strict';

// Independent specification model for the proposed page 04 circuit.
// Run: node hardware/motherboard/page-04-logic.test.cjs
// This checks temporal safety properties, not a native schematic/netlist,
// transistor behavior, asynchronous recovery/removal timing, or real firmware.
const assert = require('node:assert/strict');
const { test } = require('node:test');

const TIMER = Object.freeze({
  nominalMs: 32768 * (300000 / 50000) / 1000,
  minMs: 32768 * (300000 / 50000) / 1000 * 0.97 * 0.99 * (1 - 100e-6 * 65),
  watchdogRetryMaxMs: 142,
  porMinMs: 150,
  startupTypicalMs: 3,
});

class StopChain {
  constructor({ arm = false, qualifyMs = TIMER.minMs, gateClock = false, porGate = true } = {}) {
    Object.assign(this, {
      now: 0, powered: true, por: false, wd: true, stop: true, ready: false,
      arm, q: false, wdq: false, qualifierIn: false, initialized: false,
      due: null, prevClock: false, qualifyMs, gateClock, porGate,
    });
    this.evaluate();
  }

  evaluate() {
    if (!this.powered) {
      this.q = false;
      this.wdq = false;
      this.due = null;
      return;
    }
    const input = this.wd && (this.porGate ? this.por : true);
    if (!this.initialized && this.now >= TIMER.startupTypicalMs) {
      // LTC6994 startup copies IN, bypassing its normal edge delay.
      this.initialized = true;
      this.wdq = input;
    } else if (this.initialized) {
      if (!input) {
        this.wdq = false;
        this.due = null;
      } else if (!this.qualifierIn) {
        this.due = this.now + this.qualifyMs;
      }
      if (input && this.due !== null && this.now >= this.due) this.wdq = true;
    }
    this.qualifierIn = input;
    const clock = this.gateClock ? this.arm && this.health : this.arm;
    if (!this.health) this.q = false;
    else if (clock && !this.prevClock) this.q = true;
    this.prevClock = clock;
  }

  at(timeMs, changes = {}) {
    assert.ok(timeMs >= this.now, 'events must be chronological');
    // Process timer events with the OLD external levels, then apply changes.
    // This distinguishes health recovery from an actual ARM edge.
    for (const event of [
      !this.initialized && TIMER.startupTypicalMs,
      this.due,
    ].filter(x => x !== false && x !== null && x > this.now && x <= timeMs).sort((a, b) => a - b)) {
      this.now = event;
      this.evaluate();
    }
    this.now = timeMs;
    this.evaluate();
    Object.assign(this, changes);
    this.evaluate();
    return this;
  }

  get health() { return this.powered && this.stop && this.wdq && this.ready; }
  get permit() { return this.health && this.q; }
  get oeN() { return !this.health; }
  get driver() { return !this.powered || this.oeN ? 'Z' : this.permit ? 'H' : 'L'; }
  // A disabled driver is LOW only because the specified connector pull-down exists.
  get outputs() { return Array(4).fill(this.driver === 'H'); }
}

function healthy({ arm = false, ...options } = {}) {
  const chain = new StopChain({ arm, ...options });
  chain.at(150, { por: true, ready: true });
  chain.at(150 + chain.qualifyMs + 1);
  assert.ok(chain.health);
  return chain;
}

function armFresh(chain) {
  chain.at(chain.now + 1, { arm: false });
  chain.at(chain.now + 1, { arm: true });
  assert.ok(chain.permit);
}

test('cold boot and restored health alone never produce permission', () => {
  const c = healthy();
  assert.equal(c.q, false);
  assert.deepEqual(c.outputs, [false, false, false, false]);
  armFresh(c);
  assert.deepEqual(c.outputs, [true, true, true, true]);
});

test('ARM held during startup must be released and pressed after checks', () => {
  const c = healthy({ arm: true });
  assert.equal(c.permit, false);
  armFresh(c);
});

for (const signal of ['stop', 'ready', 'wd', 'por']) {
  test(`${signal} LOW overrides an armed latch and recovery does not re-arm`, () => {
    const c = healthy();
    armFresh(c);
    c.at(c.now + 1, { [signal]: false });
    assert.equal(c.q, false);
    assert.equal(c.driver, 'Z');
    assert.deepEqual(c.outputs, [false, false, false, false]);
    c.at(c.now + 1, { [signal]: true });
    c.at(c.now + TIMER.minMs + 1);
    assert.equal(c.permit, false, 'held ARM must not re-arm');
    armFresh(c);
  });
}

test('pressing ARM before qualification finishes does not schedule a future arm', () => {
  const c = new StopChain();
  c.at(150, { por: true, ready: true });
  c.at(151, { arm: true });
  c.at(150 + TIMER.minMs + 1);
  assert.ok(c.health);
  assert.equal(c.permit, false);
  armFresh(c);
});

test('short watchdog HIGH windows never accumulate qualification', () => {
  const c = new StopChain({ arm: true });
  c.at(150, { por: true, ready: true, wd: false });
  for (let cycle = 0; cycle < 30; cycle++) {
    c.at(c.now + 1, { wd: true });
    c.at(c.now + 142);
    assert.equal(c.wdq, false);
    assert.equal(c.permit, false);
    c.at(c.now, { wd: false });
    c.at(c.now + 140);
  }
});

test('qualifier falling edge does not impose its recovery delay on stopping', () => {
  const c = healthy();
  armFresh(c);
  const faultAt = c.now + 1;
  c.at(faultAt, { wd: false });
  assert.equal(c.now, faultAt);
  assert.equal(c.wdq, false);
  assert.equal(c.permit, false);
});

test('HEALTH-driven OE independently blocks an artificially stale HIGH latch', () => {
  const c = healthy();
  armFresh(c);
  c.at(c.now + 1, { stop: false });
  c.q = true; // Fault injection: do not rely solely on latch clearing.
  assert.equal(c.oeN, true);
  assert.equal(c.driver, 'Z');
  assert.deepEqual(c.outputs, [false, false, false, false]);
});

test('MCU reset defaults and logic-power loss are stop conditions', () => {
  const c = healthy();
  armFresh(c);
  c.at(c.now + 1, { ready: false });
  assert.equal(c.permit, false);
  c.at(c.now + 1, { powered: false });
  assert.equal(c.driver, 'Z');
  assert.deepEqual(c.outputs, [false, false, false, false]);
});

test('negative control: gating ARM clock with health would restart on recovery', () => {
  const safe = healthy();
  const unsafe = healthy({ gateClock: true });
  for (const c of [safe, unsafe]) {
    armFresh(c);
    c.at(c.now + 1, { stop: false });
    c.at(c.now + 1, { stop: true });
  }
  assert.equal(safe.permit, false);
  assert.equal(unsafe.permit, true, 'test must expose the unsafe alternative');
});

test('negative control: omitting POR gate exposes LTC startup bypass', () => {
  const safe = new StopChain();
  const unsafe = new StopChain({ porGate: false });
  for (const c of [safe, unsafe]) c.at(3, { ready: true });
  assert.equal(safe.wdq, false);
  assert.equal(unsafe.wdq, true, 'startup HIGH is copied without normal delay');
});

test('timing corners reject retry pulses; the 150 ms total path still needs measurement', () => {
  assert.ok(TIMER.minMs > TIMER.watchdogRetryMaxMs);
  assert.ok(TIMER.watchdogRetryMaxMs < 150);
  assert.ok(TIMER.porMinMs > 10 * TIMER.startupTypicalMs);
  // The 8 ms remainder is for the rest of the real stop path, not a proved margin.
  assert.equal(150 - TIMER.watchdogRetryMaxMs, 8);
});

test('100k/51k DIV remains code 5 at tolerance, temperature and input-leakage corners', () => {
  const ratios = [];
  for (const deltaC of [0, 65]) for (const topTol of [-0.01, 0.01])
    for (const botTol of [-0.01, 0.01]) for (const topTc of [-100e-6, 100e-6])
      for (const botTc of [-100e-6, 100e-6]) for (const leak of [-10e-9, 10e-9]) {
        const top = 100000 * (1 + topTol) * (1 + topTc * deltaC);
        const bot = 51000 * (1 + botTol) * (1 + botTc * deltaC);
        const sourceR = 1 / (1 / top + 1 / bot);
        ratios.push(bot / (top + bot) + leak * sourceR / 2.85);
        assert.ok(sourceR < 500000);
      }
  assert.ok(Math.min(...ratios) > 0.32875);
  assert.ok(Math.max(...ratios) < 0.35875);
});

test('STOP RC and ARM polarity are consistent with the capture instructions', () => {
  const rail = 3.3;
  const stopClosed = rail * 10000 / (1000 + 1000 + 10000);
  assert.equal(stopClosed, 2.75);
  assert.equal(10000 * 100e-9 * 1000, 1); // ms open-loop time constant.
  // Illustrative threshold only: exact HC14 thresholds/bounce require bench evidence.
  const stopAtLowMs = 1 * Math.log(stopClosed / (0.2 * rail));
  assert.ok(stopAtLowMs > 1 && stopAtLowMs < 2);
  const armPressed = rail * 1000 / (10000 + 1000);
  assert.ok(armPressed < 0.2 * rail);
  assert.ok(rail > 0.7 * rail);
  const invertedClock = voltage => voltage < 0.2 * rail;
  assert.equal(invertedClock(rail), false);
  assert.equal(invertedClock(armPressed), true);
  // Capacitor starts discharged, hence ARM may initially read pressed. POR masks it.
  assert.equal(invertedClock(0), true);
  assert.ok(TIMER.porMinMs > 10 * 10000 * 1e-6 * 1000);
});

test('disabled outputs need a pull-down and their capacitive fall is not instantaneous', () => {
  // Example 1 nF total cable/input capacitance; this is not the qualified harness.
  const decayMs = 10000 * 1e-9 * Math.log(3.3 / (0.3 * 3.3)) * 1000;
  assert.ok(decayMs > 0 && decayMs < 0.02);
  const receiverLevel = ({ cableIntact, boardPd, receiverPd, leakA = 10e-6 }) => {
    const pullR = receiverPd || (cableIntact && boardPd);
    return pullR ? leakA * pullR : null;
  };
  assert.ok(receiverLevel({ cableIntact: true, boardPd: 10000 }) < 0.3 * 3.3);
  assert.equal(receiverLevel({ cableIntact: false, boardPd: 10000 }), null);
  assert.ok(receiverLevel({ cableIntact: false, boardPd: 10000, receiverPd: 10000 }) < 0.3 * 3.3);
});

test('all four contract outputs are distinct and the stop chain must keep LV power on', () => {
  const contract = require('./braking-stop-contract.json');
  assert.equal(contract.scope.stopDrivesLvRunEnable, false);
  assert.equal(contract.scope.separateSafetyRegulators, false);
  assert.equal(new Set(contract.healthChain.outputs).size, 4);
  assert.deepEqual(contract.healthChain.outputs, [
    'A50S_FL_ESTOP_N', 'A50S_FR_ESTOP_N', 'A50S_RL_ESTOP_N', 'A50S_RR_ESTOP_N',
  ]);
});

test('published guide assigns every physical IC pin to the independently reviewed net', () => {
  const guide = require('./page-04-exact-connections.json');
  // These package orders were independently checked against primary pin tables.
  const expected = {
    U401: ['STOP_SENSE', 'STOP_PRESSED', 'STOP_PRESSED', 'STOP_LOOP_OK', 'ARM_RAW',
      'ARM_CLOCK', 'GND', 'NC', 'GND', 'BRAKE_DISABLE', 'HEALTH_OK', 'NC', 'GND', 'LOGIC_3V3'],
    U402: ['WD_OK', 'LOGIC_PWR_OK', 'WD_QUAL_IN', 'STOP_LOOP_OK', 'WD_QUAL_OK', 'HW_OK',
      'GND', 'HEALTH_OK', 'HW_OK', 'MCU_RUN_OK', 'RUN_PERMIT', 'ARM_Q', 'HEALTH_OK', 'LOGIC_3V3'],
    U403: ['HEALTH_OK', 'LOGIC_3V3', 'ARM_CLOCK', 'LOGIC_3V3', 'ARM_Q', 'NC', 'GND',
      'NC', 'NC', 'LOGIC_3V3', 'GND', 'GND', 'GND', 'LOGIC_3V3'],
    U404: ['WD_OK', 'GND', 'GND', 'MCU_SAFETY_WDI_SENSE', 'LOGIC_3V3'],
    U405: ['LOGIC_PWR_OK', 'LOGIC_3V3', 'GND'],
    U406: ['WD_QUAL_IN', 'GND', 'WD_SET', 'WD_DIV', 'LOGIC_3V3', 'WD_QUAL_OK'],
    U407: ['BRAKE_DISABLE', 'RUN_PERMIT', 'STOP_FL_DRV', 'BRAKE_DISABLE', 'RUN_PERMIT',
      'STOP_FR_DRV', 'GND', 'STOP_RL_DRV', 'RUN_PERMIT', 'BRAKE_DISABLE', 'STOP_RR_DRV',
      'RUN_PERMIT', 'BRAKE_DISABLE', 'LOGIC_3V3'],
  };
  assert.equal(guide.circuits.length, 7);
  for (const circuit of guide.circuits) {
    assert.ok(expected[circuit.ref], circuit.ref);
    assert.equal(new Set(circuit.pins.map(p => p.pin)).size, circuit.pins.length);
    const ordered = [...circuit.pins].sort((a, b) => a.pin - b.pin);
    assert.deepEqual(ordered.map(p => p.pin), expected[circuit.ref].map((_, i) => i + 1));
    assert.deepEqual(ordered.map(p => p.net), expected[circuit.ref], circuit.ref);
  }
  assert.deepEqual(guide.connectors.map(c => c.pins.map(p => p.net)), [
    ['STOP_SEND', 'STOP_RETURN'], ['GND', 'ARM_RETURN'],
  ]);
  assert.deepEqual(guide.mcu.map(m => [m.net, m.gpio, m.pad]), [
    ['MCU_SAFETY_WDI', 'PG9', 124], ['MCU_RUN_OK_RAW', 'PG14', 129], ['ESTOP_STATUS', 'PF2', 12],
  ]);
});

test('guide passives preserve current limits, startup qualification and output pull-down paths', () => {
  const guide = require('./page-04-exact-connections.json');
  const has = (part, a, b) => guide.passives.some(p => p.part === part &&
    ((p.a === a && p.b === b) || (p.a === b && p.b === a)));
  for (const [part, a, b] of [
    ['C21190', 'LOGIC_3V3', 'STOP_SEND'], ['C21190', 'STOP_RETURN', 'STOP_SENSE'],
    ['C25804', 'STOP_SENSE', 'GND'], ['C14663', 'STOP_SENSE', 'GND'],
    ['C25804', 'LOGIC_3V3', 'ARM_RAW'], ['C21190', 'ARM_RAW', 'ARM_RETURN'],
    ['C15849', 'ARM_RAW', 'GND'], ['C23024', 'WD_SET', 'GND'],
    ['C25803', 'LOGIC_3V3', 'WD_DIV'], ['C23196', 'WD_DIV', 'GND'],
    ['C21190', 'MCU_SAFETY_WDI', 'MCU_SAFETY_WDI_SENSE'],
    ['C25804', 'MCU_SAFETY_WDI_SENSE', 'GND'], ['C25804', 'WD_OK', 'LOGIC_3V3'],
    ['C21190', 'MCU_RUN_OK_RAW', 'MCU_RUN_OK'], ['C25804', 'MCU_RUN_OK', 'GND'],
    ['C21190', 'STOP_LOOP_OK', 'ESTOP_STATUS'], ['C25804', 'BRAKE_DISABLE', 'LOGIC_3V3'],
  ]) assert.ok(has(part, a, b), `${part}: ${a} <-> ${b}`);
  for (const corner of ['FL', 'FR', 'RL', 'RR']) {
    assert.ok(has('C22775', `STOP_${corner}_DRV`, `A50S_${corner}_ESTOP_N`));
    assert.ok(has('C25804', `A50S_${corner}_ESTOP_N`, 'GND'));
  }
  assert.equal(guide.passives.filter(p => p.part === 'C14663' &&
    [p.a, p.b].includes('LOGIC_3V3') && [p.a, p.b].includes('GND')).length, 7);
  assert.equal(guide.timing.watchdogTimeoutMs.max, 142);
  assert.equal(guide.timing.qualifierNominalMs, TIMER.nominalMs);
  assert.ok(Math.abs(guide.timing.qualifierConservativeMinMs - TIMER.minMs) < 0.05);
});

test('published BOM exactly matches seven ICs, 33 passives and two panel headers', () => {
  const guide = require('./page-04-exact-connections.json');
  const bom = require('./page-04-exact-parts.json');
  const placed = [...guide.circuits, ...guide.passives, ...guide.connectors];
  const count = new Map();
  for (const p of placed) count.set(p.part, (count.get(p.part) || 0) + 1);
  assert.equal(guide.passives.length, 33);
  assert.equal(placed.length, 42);
  assert.equal(count.size, 17);
  assert.equal(bom.parts.length, count.size);
  for (const p of bom.parts) {
    assert.equal(p.quantity, count.get(p.code), p.code);
    assert.ok(p.available >= p.quantity, `${p.code}: stock snapshot shortfall`);
    assert.equal(p.libraryFound, true, `${p.code}: missing library evidence`);
  }
});
