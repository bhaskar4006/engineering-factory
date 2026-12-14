'use strict';

// Tune the *search settings*, leaving the scheduler and its quality gates alone.
// The earlier study is development data. Only one frozen choice gets confirmed.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {search, synthetic, assess, base, jobOf, randomIntegers, sum} = require('./model.cjs');

const reference = {budget:40, rule:'record'};
const full = {budget:40, rule:'full'};
const hybrid = {budget:40, rule:'wait8'};
const development = {size:1000, train:91500000, test:92500000};
const confirmation = {size:2000, train:101500000, test:102500000, jitter:103500000};
const limits = {savingPct:20, passPP:-2, benefitPP:-0.2};
const checkpoint = b => Math.ceil(37*b/100);
const name = c => c.budget+'-'+c.rule;
const wait = rule => rule.startsWith('wait') ? Number(rule.slice(4)) : 0;
const mean = xs => sum(xs)/xs.length;
const round = x => Number(x.toFixed(6));
const sha256 = text => createHash('sha256').update(text).digest('hex');
const read = file => readFileSync(join(__dirname,file),'utf8').replace(/\r\n/g,'\n');
const {replay,sweep} = require('./replay.cjs');

// The new budget changes the checkpoint and can change the proposed schedules.
// Reuse prefixes only for identical checkpoints on the same training window.
function stop(rows, {budget,rule}) {
  const floor=checkpoint(budget), k=wait(rule);
  return rows.find(({step,leader})=>step===budget || (step>floor && leader>0 &&
    (rule==='record' ? step===leader : k>0 && step-Math.max(floor,leader)>=k)));
}

function panel({size,train,test,jitter}) {
  const cases=Array.from({length:size},(_,i)=>({
    jobs:synthetic(train+i), paths:new Map(), scores:new Map()
  }));
  return (config,stopTimes)=>cases.map((task,i)=>{
    const floor=checkpoint(config.budget);
    if(!task.paths.has(floor)) {
      // Largest permitted cap with this checkpoint. Later rows are invisible to stop().
      const cap=Math.min(40,Math.floor(100*floor/37));
      const {rows}=search(task.jobs,floor,cap);
      task.paths.set(floor,rows.map(({step,leader,p})=>({step,leader,p})));
    }
    const rows=task.paths.get(floor);
    const {step,leader}=stopTimes ? rows[stopTimes[i]-1] : stop(rows,config);
    const p=leader ? rows[leader-1].p : base;
    if(!task.scores.has(p.join())) {
      const tests=task.tests??=synthetic(test+i);
      const s=assess(p,tests);
      const result={pass:Number(s.passes),benefit:s.passes ? s.gain : 0};
      if(jitter) {
        const rand=randomIntegers(jitter+i);
        const noisy=tests.map(({times,actual,workers})=>
          jobOf(times,actual.map(t=>Math.max(1,Math.floor(t*rand(60,140)/100))),workers));
        const perfect=tests.map(({actual,workers})=>jobOf(actual,actual,workers));
        result.noisy=Number(assess(p,noisy).passes);
        result.perfect=Number(assess(p,perfect).passes);
      }
      task.scores.set(p.join(),result);
    }
    return {trials:step,pick:leader,...task.scores.get(p.join())};
  });
}

function summarize(config, results) {
  const stats={...config, floor:checkpoint(config.budget), trials:mean(results.map(r=>r.trials)),
    passed:sum(results.map(r=>r.pass)), benefit:mean(results.map(r=>r.benefit))};
  if ('noisy' in results[0]) {
    stats.noisyPassed=sum(results.map(r=>r.noisy));
    stats.perfectPassed=sum(results.map(r=>r.perfect));
  }
  return stats;
}

// Start with five caps and three rules, then try the nearest untested setting
// to the cheapest eligible leader. Protect half the quality margins in tuning.
function tune() {
  const run=panel(development), control=summarize(reference,run(reference));
  assert.equal(control.trials,24.321);
  assert.equal(control.passed,976);
  assert.equal(round(control.benefit),6.944947);
  const seen=new Set([reference,full,hybrid].map(name));
  const all=[];
  for(let budget=2;budget<=40;budget++) {
    const remaining=budget-checkpoint(budget);
    for (const rule of ['full','record','wait1','wait2','wait3','wait4','wait6','wait8']) {
      if(rule!=='full' && Math.max(1,wait(rule))>=remaining) continue;
      all.push({budget,rule});
    }
  }
  let leader=control;
  const lines=['trial,budget,rule,floor,mean_trials,passed,benefit_pct,eligible,incumbent'];
  function record(trial,stats) {
    const {budget,rule,floor,trials,passed,benefit}=stats;
    const eligible=100*(passed-control.passed)/development.size>=limits.passPP/2 &&
      benefit-control.benefit>=limits.benefitPP/2;
    if(eligible && (trials<leader.trials || (trials===leader.trials &&
      (benefit>leader.benefit || (benefit===leader.benefit && passed>leader.passed))))) leader=stats;
    lines.push([trial,budget,rule,floor,trials,passed,round(benefit),Number(eligible),name(leader)].join(','));
  }
  record(0,control);
  function attempt(c) {
    assert(!seen.has(name(c)));
    seen.add(name(c));
    record(lines.length-1,summarize(c,run(c)));
  }
  for(const budget of [6,10,16,24,32]) {
    for(const rule of ['full','record','wait2']) attempt({budget,rule});
  }
  function distance(c) {
    const a=wait(c.rule), b=wait(leader.rule);
    const penalty=c.rule===leader.rule ? 0 : a && b ? Math.abs(a-b) : 2;
    return 2*Math.abs(c.budget-leader.budget)+penalty;
  }
  for(let i=checkpoint(40);i<40;i++) {
    const choices=all.filter(c=>!seen.has(name(c)));
    choices.sort((x,y)=>distance(x)-distance(y));
    attempt(choices[0]);
  }
  return lines.join('\n')+'\n';
}

// Resample whole paired searches. Preserve differences within a search and
// compute trial savings as a ratio of totals, not an average of individual ratios.
function compare(a,b,blockSize=1) {
  const rng=randomIntegers(104500000), n=a.length;
  const samples=[[],[],[]];
  for(let k=0;k<10000;k++) {
    let left=0,right=0,pass=0,gain=0;
    for(let j=0;j<n;j+=blockSize) {
      const start=blockSize*rng(0,n/blockSize-1);
      for(let i=start;i<start+blockSize;i++) {
        left+=a[i].trials;
        right+=b[i].trials;
        pass+=a[i].pass-b[i].pass;
        gain+=a[i].benefit-b[i].benefit;
      }
    }
    samples[0].push(100*(1-left/right));
    samples[1].push(100*pass/n);
    samples[2].push(gain/n);
  }
  const av=(rows,key)=>mean(rows.map(row=>row[key]));
  const point=[100*(1-av(a,'trials')/av(b,'trials')),100*(av(a,'pass')-av(b,'pass')),
    av(a,'benefit')-av(b,'benefit')];
  return Object.fromEntries(Object.keys(limits).map((metric,i)=>{
    const sorted=samples[i].sort((x,y)=>x-y);
    return [metric,{estimate:point[i],low:sorted[249],high:sorted[9749]}];
  }));
}

function confirm(ledger) {
  assert.equal(sha256(ledger),frozenHash,'The development record changed');
  const [b,rule]=ledger.trim().split('\n').at(-1).split(',').at(-1).split('-');
  const budget=Number(b);
  const choice={budget,rule};
  const run=panel(confirmation);
  const chosen=run(choice), control=run(reference);
  const comparison=compare(chosen,control);
  const meetsLimits=Object.entries(limits).every(([key,limit])=>comparison[key].low>=limit);
  // Descriptive comparisons to separate changing the cap from changing the rule.
  const results=new Map([[name(choice),summarize(choice,chosen)],[name(reference),summarize(reference,control)]]);
  for(const c of [full,hybrid,{budget,rule:'full'},{budget,rule:'record'},{budget,rule:'wait2'}]) {
    if(!results.has(name(c))) results.set(name(c),summarize(c,run(c)));
  }
  // Exchange adjacent stop times. Use only the training decisions, never validation scores.
  const times=chosen.map((_,i)=>chosen[i^1].trials);
  const exchanged=run(choice,times);
  const swapped=summarize({budget,rule:'swapped'},exchanged);
  assert.equal(swapped.trials,results.get(name(choice)).trials);
  results.set(name(swapped),swapped);
  // Adjacent searches are coupled by the exchange. Resample them as pairs.
  const timingOnly=compare(chosen,exchanged,2);
  const fingerprint=rows=>sha256(JSON.stringify(rows.map(r=>[r.trials,r.pick,r.pass])));
  const data={development,confirmation,frozenHash,choice,reference,limits,comparison,meetsLimits,
    timingOnly,earliestStop:chosen.filter(r=>r.trials===checkpoint(budget)+wait(rule)).length,
    decisions:{choice:fingerprint(chosen),reference:fingerprint(control)},results:Array.from(results.values())};
  return JSON.stringify(data,(_,x)=>typeof x==='number' ? round(x) : x,2)+'\n';
}

const frozenHash='ee88e66cc208c880bf45629cdf9ef187c8a6e3deef8c1b5496cc93c2d6e31405';
function smoke() {
  // Cross-check the live prefix rule and the independent retrospective replay.
  const cases=read('pairs.csv').trim().split('\n').slice(1);
  assert.equal(cases.length,development.size);
  const fixtures=[[],[1],[17],[1,23],[1,24],[4,15,16,18],[40]];
  for(const row of cases) fixtures.push(row.split(',')[2].split('|').map(Number));
  for(const records of fixtures) {
    let leader=0;
    const rows=Array.from({length:40},(_,i)=>{
      if(records.includes(i+1)) leader=i+1;
      return {step:i+1,leader};
    });
    for(const {patience,stop:step,picked:pick,later} of sweep(40,records)) {
      assert.deepEqual(stop(rows,{budget:40,rule:'wait'+patience}),{step,leader:pick});
      assert.equal(later,records.find(r=>r>step)??null);
    }
    const first=replay(40,records).record;
    assert.deepEqual(stop(rows,reference),{step:first.stop,leader:first.picked});
  }
  assert.deepEqual(sweep(10,[4,9])[0],{patience:1,stop:5,picked:4,later:9});
  assert.equal(sha256(read('tuning.csv')),frozenHash);
  console.log('Matched the retrospective rules on 1,000 histories and boundary cases.');
}

function main(argv) {
  if(!argv.length) return smoke();
  if(argv.length!==1) throw Error('Use --tune, --confirm or --check');
  if(argv[0]==='--tune') return process.stdout.write(tune());
  if(argv[0]==='--confirm') return process.stdout.write(confirm(read('tuning.csv')));
  if(argv[0]!=='--check') throw Error('Use --tune, --confirm or --check');
  smoke();
  const ledger=tune();
  assert.equal(ledger,read('tuning.csv'));
  assert.equal(confirm(ledger),read('confirmation.json'));
  console.log('Matched all 40 settings and the independent confirmation.');
}
if(require.main===module) main(process.argv.slice(2));
