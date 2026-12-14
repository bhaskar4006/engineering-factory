'use strict';

// A retrospective exercise. Read a completed history or supply the trial numbers
// that set a new qualifying record. No code in the input is executed.
const {readFileSync} = require('node:fs');
const {join} = require('node:path');

function check(ok, message) {
  if (!ok) throw Error(message);
}
function positive(value) {
  check(/^[1-9][0-9]*$/.test(String(value)) && Number(value) <= 1000000,
    'Use positive integers up to 1000000.');
  return Number(value);
}

function fromLock(raw) {
  const {rounds, protocol} = JSON.parse(raw);
  check(Array.isArray(rounds) && rounds.length === protocol?.rounds,
    'Replay needs a completed budget. A stopped run cannot tell us what comes next.');
  const records = [];
  let leader = 0;
  for (const [i, row] of rounds.entries()) {
    check(row.round === i + 1 && ['KEEP', 'DISCARD'].includes(row.action), 'Bad trial sequence.');
    if (row.action === 'KEEP') {
      leader = row.round;
      records.push(leader);
    }
    check(row.incumbent === leader, 'Inconsistent leader.');
  }
  return [rounds.length, records];
}

function fromTSV(raw) {
  const [header, ...rows] = raw.replace(/[\r\n]+$/, '').split(/\r?\n/).map(x => x.split('\t'));
  const metric = header.indexOf('val_bpb'), status = header.indexOf('status');
  check(metric >= 0 && status >= 0 && header.length === new Set(header).size,
    'Expected val_bpb and status columns in a tab-separated file.');
  let best = Infinity;
  const records = [];
  for (const [i, fields] of rows.entries()) {
    check(fields.length === header.length, 'Inconsistent column count at row ' + (i + 2));
    const state = fields[status];
    check((i === 0 ? ['baseline', 'keep'] : ['keep', 'discard', 'crash']).includes(state),
      'Use a baseline or keep first, then keep, discard or crash.');
    if (state === 'discard' || state === 'crash') continue;
    const value = Number(fields[metric]);
    check(Number.isFinite(value) && value > 0, 'Expected a positive validation loss.');
    if (value < best) {
      if (i > 0) records.push(i);
      best = value;
    }
  }
  return [rows.length - 1, records];
}

function replay(budget, records, patience = 8) {
  const n = positive(budget), k = positive(patience);
  check(n >= 2, 'Use at least two alternatives after the baseline.');
  const floor = Math.ceil(37 * n / 100);
  let last = 0;
  for (const round of records) {
    check(Number.isInteger(round) && round > last && round <= n, 'Invalid or unordered record.');
    last = round;
  }
  // On the final allowed miss, a new record still resets the clock.
  function plateau(start) {
    if (!records.length) return n;
    let end = Math.max(start, records[0]) + k;
    for (const event of records) {
      if (event > end) break;
      end = Math.max(end, event + k);
    }
    return Math.min(n, end);
  }
  function choice(at) {
    return {stop:at, picked:records.filter(r => r <= at).at(-1) || 0};
  }
  return {
    full: choice(n),
    fixed: choice(floor),
    record: choice(records.find(r => r > floor) ?? n),
    patience: choice(plateau(0)),
    hybrid: choice(plateau(floor)),
  };
}

// Score a small grid against the *same* completed history, including the full
// budget as a control. Later records are shown for diagnosis only.
function sweep(budget, records) {
  const n=positive(budget), remaining=n-Math.ceil(37*n/100);
  const grid=[1,2,3,4,6,8,12,16,24,32].filter(k=>k<remaining);
  return [...grid,remaining].map(k=>{
    const {hybrid}=replay(n,records,k);
    return {patience:k,...hybrid,later:records.find(step=>step>hybrid.stop)??null};
  });
}

function main(args) {
  const compare = args[0] === '--sweep';
  if (compare) args.shift();
  if (compare && args[0] === '--patience') throw Error('Choose --sweep or --patience N.');
  const k = args[0] === '--patience' ? positive(args.splice(0, 2)[1]) : 8;
  let history;
  if (args.length === 0) {
    history = fromLock(readFileSync(join(__dirname, '../../examples/iterations/ci/lock.json'), 'utf8'));
  } else if (args.length === 2 && ['--lock', '--tsv'].includes(args[0])) {
    const raw = readFileSync(args[1], 'utf8');
    history = args[0] === '--lock' ? fromLock(raw) : fromTSV(raw);
  } else if (args.length === 3 && args[0] === '--history') {
    history = [positive(args[1]), args[2] === 'none' ? [] : args[2].split(',').map(positive)];
  } else {
    throw Error('Usage: node replay.cjs [--patience N | --sweep] [--lock FILE | --tsv FILE | --history COUNT ROUNDS]');
  }
  if (compare) {
    const rows=sweep(...history);
    console.log('Same recorded order. Pick 0 keeps the baseline. The last row uses the full budget.');
    console.log('misses\tstop\tpick\tfirst later record');
    for (const row of rows) console.log([row.patience,row.stop,row.picked,row.later??'-'].join('\t'));
    console.log('A later record is visible only in hindsight. Check a frozen rule on fresh searches.');
    return;
  }
  const result = replay(...history, k);
  console.log('Recorded order only. Pick 0 keeps the baseline. Patience = ' + k + '.');
  console.log('rule\tstop\tpick');
  for (const [name, row] of Object.entries(result)) {
    console.log([name, row.stop, row.picked].join('\t'));
  }
  console.log('These are recorded leaders. Validate any proposed change on fresh inputs.');
}

module.exports = {replay, sweep, fromLock, fromTSV};
if (require.main === module) {
  try { main(process.argv.slice(2)); }
  catch (err) { console.error(err.message); process.exitCode = 1; }
}
