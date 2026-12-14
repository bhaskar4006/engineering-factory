'use strict';

// Offline experiment. Does not write files or change the Factory's policy.
// Paths are relative to this script so a project checkout is sufficient.
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {search, assess, synthetic, jobOf, base, median, sum, randomIntegers} = require('./model.cjs');
const read = file => readFileSync(join(__dirname, file), 'utf8').replace(/\r\n/g, '\n');

// Paired experiments. One call to train() sees training jobs only.
const TRAIN = 91500000, TEST = 92500000, LIMIT = 40;
function train(index) {
  const jobs=synthetic(TRAIN+index), cache=new Map();
  const paths={};
  for(const name of [15,8,24,'adaptive']) {
    const {broad,rows}=search(jobs,name,LIMIT,cache);
    paths[name]={broad,records:rows.filter(r=>r.kept).map(r=>[r.step,r.p,r.stats.gain])};
  }
  return {index,paths};
}
// Count misses only after the broad phase. If there is no qualifying
// incumbent, the full budget remains available to find one.
function waitForPlateau(path, patience=8, start=path.broad) {
  let latest=0;
  for (let step=1; step<=LIMIT; step++) {
    if(path.records.some(([k])=>k===step)) latest=step;
    if(latest && step-Math.max(start,latest)>=patience) return step;
  }
  return LIMIT;
}
function select(paths, otherLimit) {
  const primary=paths[15], next=primary.records.find(([step])=>step>15);
  const choices={};
  function keep(name,at,path=primary,allow=true) {
    const record=allow && path.records.filter(([s])=>s<=at).at(-1);
    const [step,p,gain]=record||[0,base,0];
    choices[name]={at,step,p,gain};
  }
  keep('full',LIMIT);
  keep('record',next?.[0]??LIMIT);
  keep('noRecall',next?.[0]??LIMIT,primary,!!next);
  // Both cutoffs replay truncated histories with the original 40-trial plan.
  // Starting a new search with a smaller budget would change that plan.
  keep('fixed15',15);
  keep('fixed28',28);
  keep('patience',waitForPlateau(primary,8,0));
  keep('hybrid',waitForPlateau(primary));
  keep('swapped',otherLimit);
  keep('hybrid4',waitForPlateau(primary,4));
  keep('hybrid12',waitForPlateau(primary,12));
  for(const [key,label] of [[8,'early'],[24,'late'],['adaptive','flex']]) {
    const path=paths[key];
    keep(label+'Full',LIMIT,path);
    keep(label+'Stop',waitForPlateau(path),path);
  }
  return choices;
}
function validate(run, choices) {
  const test=synthetic(TEST+run.index);
  const rand=randomIntegers(93500000+run.index);
  const jitter=test.map(({times,actual,workers})=>
    jobOf(times,actual.map(t=>Math.max(1,Math.floor(t*rand(60,140)/100))),workers));
  const perfect=test.map(({actual,workers})=>jobOf(actual,actual,workers));
  const cache=new Map(), res={};
  for (const [name,{at,step,p,gain}] of Object.entries(choices)) {
    const key=p.join();
    if (!cache.has(key)) {
      const results=[test,jitter,perfect].map(jobs=>{
        const s=assess(p,jobs);
        return [s.gain, Number(s.passes)];
      });
      cache.set(key,results.flat());
    }
    res[name]=[at,step,gain,...cache.get(key)];
  }
  const choicesByPath=Object.fromEntries(Object.entries(run.paths).map(([label,path])=>
    [label,path.records.map(r=>r[0])]));
  return {index:run.index,switchAt:run.paths.adaptive.broad,leaders:choicesByPath,results:res};
}
// Both partners finish selecting before either sees validation outcomes.
// Exchanging stop times preserves the exact aggregate trial count.
function block(i) {
  if (i%2) throw Error('Use even block starts');
  const left=train(i),right=train(i+1);
  const c=select(left.paths,waitForPlateau(right.paths[15]));
  const d=select(right.paths,waitForPlateau(left.paths[15]));
  return [validate(left,c),validate(right,d)];
}

// Exact probability for a known, strictly ranked pool in random order.
function hiring(n,r) {
  if(!Number.isInteger(n)||!Number.isInteger(r)||r<1||r>=n) throw Error('Invalid pool or sample');
  let p=0;
  for(let k=r;k<n;k++) p += (r/k)/n;
  return {ordinary:p,recall:p+r/n,expectedTrials:r+n*p};
}
// Check the exact formula by enumerating all possible arrival orders of a small pool.
function enumerate(n,r) {
  let ordinary=0,recall=0,total=0,cost=0;
  const order=Array.from({length:n},(_,i)=>i+1);
  function visit(i) {
    if(i<n) {
      for(let j=i;j<n;j++) {
        [order[i],order[j]]=[order[j],order[i]];
        visit(i+1);
        [order[i],order[j]]=[order[j],order[i]];
      }
      return;
    }
    const best=Math.max(...order.slice(0,r));
    const pick=order.slice(r).findIndex(v=>v>best);
    const stop=pick<0 ? n : r+pick+1;
    if(order[stop-1]===n) ordinary++;
    if(Math.max(...order.slice(0,stop))===n) recall++;
    cost+=stop;
    total++;
  }
  visit(0);
  return {ordinary:ordinary/total,recall:recall/total,expectedTrials:cost/total};
}

// Preserved serial test measurements. Only the prior run forecasts each job.
function historical(text) {
  const input=text.trim().split('\n').map(line=>JSON.parse(line));
  const train=input.filter(v=>v.window==='training');
  const ids=Object.keys(input[0].by_module).sort();
  if(input.length!==54 || train.length!==11 || ids.length!==35) throw Error('Unexpected trace size');
  for(const [k,row] of input.entries()) {
    if (row.index!==k+1 || row.tests!==526 || row.digest!==input[0].digest ||
        Object.keys(row.by_module).sort().join()!==ids.join()) throw Error('Trace inventory changed');
  }
  const jobs=train.slice(1).map((row,i)=>jobOf(
    ids.map(id=>train[i].by_module[id]),ids.map(id=>row.by_module[id]),2));
  const {rows}=search(jobs,4,10);
  const top=rows.slice().sort((a,b)=>b.stats.gain-a.stats.gain)[0];
  return {best:top.step,gain:top.stats.gain,selected:rows.at(-1).leader,passes:rows.filter(r=>r.stats.passes).length};
}

// Each result has a search cost, selection round, training gain, then three
// (raw gain %, pass) pairs for withheld, noisy and perfect-forecast inputs.
const mean = xs => sum(xs)/xs.length;
function realized(result) { return result[4] ? result[3] : 0; }
function counts(data, key) {
  const rows=data.map(d=>d.results[key]);
  const cost=rows.map(r=>r[0]);
  return {
    name:key, meanTrials:mean(cost), medianTrials:median(cost),
    savedPct:100*(LIMIT-mean(cost))/LIMIT,
    passed:sum(rows.map(r=>r[4])), gain:mean(rows.map(realized)),
    raw:mean(rows.map(r=>r[3])), jitterPass:sum(rows.map(r=>r[6])),
    perfectPass:sum(rows.map(r=>r[8])),
    recall:rows.filter(r=>r[1]>0&&r[1]<r[0]).length,
    first15:rows.filter(r=>r[1]>0&&r[1]<=15).length,
    noChoice:rows.filter(r=>!r[1]).length,
  };
}
function compare(data, key, other) {
  const diff=data.map(d=>realized(d.results[key])-realized(d.results[other]));
  const costs=data.map(d=>d.results[key][0]-d.results[other][0]);
  const left=data.filter(d=>d.results[key][4]&&!d.results[other][4]).length;
  const right=data.filter(d=>!d.results[key][4]&&d.results[other][4]).length;
  // Exchange controls couple adjacent tasks. Resample entire two-task
  // blocks, retaining every paired difference from a block together.
  const blocks=[];
  for(let i=0;i<diff.length;i+=2) blocks.push((diff[i]+diff[i+1])/2);
  const rand=randomIntegers(94600000);
  const means=[];
  for(let k=0;k<10000;k++) {
    let total=0;
    for(let j=0;j<blocks.length;j++) total+=blocks[rand(0,blocks.length-1)];
    means.push(total/blocks.length);
  }
  means.sort((a,b)=>a-b);
  return {key,other,delta:mean(diff),lo:means[249],hi:means[9749],
    deltaCost:mean(costs),wins:diff.filter(x=>x>0).length,
    ties:diff.filter(x=>x===0).length,losses:diff.filter(x=>x<0).length,
    onlyFirstPass:left,onlySecondPass:right};
}
function csv(rows) {
  const keys=Object.keys(rows[0]);
  const cell=v=>Number.isInteger(v) ? String(v) : typeof v==='number' ? v.toFixed(6) : String(v);
  return [keys.join(','),...rows.map(r=>keys.map(k=>cell(r[k])).join(','))].join('\n')+'\n';
}
function evidence(data) {
  return csv(data.map(d=>{
    const row={train_seed:TRAIN+d.index,eval_seed:TEST+d.index,
      training_records:d.leaders[15].join('|')||'none'};
    for(const name of ['full','record','hybrid','swapped']) {
      const [steps,chosen,train,gain,pass]=d.results[name];
      row[name+'_trials']=steps;
      row[name+'_round']=chosen;
      row[name+'_train_pct']=train;
      row[name+'_heldout_pct']=gain;
      row[name+'_passed']=pass;
    }
    return row;
  }));
}
function summary(data) {
  return csv(Object.keys(data[0].results).map(k=>counts(data,k)));
}

function check(condition, label) { if(!condition) throw Error(label); }
function verifyRules() {
  for(let n=2;n<=8;n++) for(let r=1;r<n;r++) {
    const expected=hiring(n,r), actual=enumerate(n,r);
    for(const k of Object.keys(expected)) check(Math.abs(actual[k]-expected[k])<1e-12,'Order test '+n+'/'+r);
  }
  const probs=Array.from({length:39},(_,k)=>hiring(40,k+1).ordinary);
  check(probs.indexOf(Math.max(...probs))+1===15,'Classical cutoff');
  const trace=(...steps)=>({broad:15,records:steps.map(t=>[t,[0,0,'moves'],t])});
  check(waitForPlateau(trace())===40,'Keep searching when nothing qualifies');
  check(waitForPlateau(trace(1))===23,'Protect exploration and refinement');
  check(waitForPlateau(trace(1),8,0)===9,'No exploration minimum');
  check(waitForPlateau(trace(4,15,16,18))===26,'Reset after a record');
  check(waitForPlateau(trace(1,23))===31,'Record at the boundary resets patience');
  check(waitForPlateau(trace(1,24))===23,'Future record is invisible');
  check(waitForPlateau(trace(39))===40,'Budget is a hard cap');
}
function verifyArchive() {
  const lock=JSON.parse(read('../../examples/iterations/ci/lock.json'));
  const run=search(synthetic(831101));
  check(lock.rounds.length===40,'Need the original training trajectory');
  for (const [i,b] of lock.rounds.entries()) {
    const a=run.rows[i], s=a.stats, t=b.score, p=b.policy;
    check(a.p.join()===[p.setup_ms,p.tail_pct,p.solver].join() &&
      a.leader===b.incumbent && a.nearest===b.nearest_prior &&
      Math.abs(a.expected-b.predicted_utility)<0.000501 &&
      s.gain===t.median_gain_pct && s.worst===t.worst_gain_pct &&
      s.wins===t.wins && s.total===t.total_ms[1] && s.original===t.total_ms[0] &&
      s.tail===t.p90_ms[1] && s.beforeTail===t.p90_ms[0], 'Archived round '+(i+1));
  }
  const old=read('../exploration.csv').trim().split('\n').slice(1).map(x=>x.split(',').map(Number));
  check(old.length===40,'Missing archived pairs');
  let pilotCost=0;
  for(const [j,expected] of old.entries()) {
    const [seed,ev]=expected;
    check(seed===71480100+j && ev===71490100+j,'Pilot seed mismatch');
    const {rows}=search(synthetic(seed));
    const records=rows.filter(r=>r.kept).map(r=>[r.step,r.p,r.stats.gain]);
    pilotCost+=waitForPlateau({broad:15,records});
    const at=rows.find(r=>r.step>15 && r.kept)?.step??40;
    const early=rows[at-1].leader, late=rows[39].leader;
    const fresh=synthetic(ev);
    const evaluate=i=>assess(i?rows[i-1].p:base,fresh);
    const a=evaluate(early), b=evaluate(late);
    const got=[seed,ev,40-at,early,late,+a.passes,+b.passes,a.gain,b.gain];
    check(got.length===expected.length &&
      got.every((x,i)=>Math.abs(x-expected[i])<0.000000501),'Pilot pair '+seed);
  }
  check(pilotCost/40===27.5,'Reason for 28-trial control');
  const real=historical(read('../verification/exploration-timings.jsonl'));
  check(real.best===8 && Math.abs(real.gain-0.26212682883231364)<1e-10 &&
    !real.selected && !real.passes,'Measured trace');
}

function verifyBlock(tasks) {
  for(const [i,d] of tasks.entries()) {
    const other=tasks[1-i], r=d.results;
    check(Math.abs(other.index-d.index)===1 && d.index!==other.index,'Bad pairing');
    check(r.swapped[0]===other.results.hybrid[0] && r.full[0]===40,'Budget mismatch');
    check(r.hybrid[0]>=23 && r.fixed28[0]===28 && r.fixed15[0]===15,'Fixed limit');
    check(r.patience[0]<=r.hybrid[0] && r.hybrid4[0]<=r.hybrid[0] &&
      r.hybrid[0]<=r.hybrid12[0],'Patience order');
    check(d.switchAt>=8 && d.switchAt<=24,'Switch outside limits');
    const same=new Map();
    for(const [key,values] of Object.entries(r)) {
      const [at,step,trainPct]=values;
      const label=key.startsWith('early')?8:key.startsWith('late')?24:
        key.startsWith('flex')?'adaptive':15;
      const events=d.leaders[label];
      const best=events.filter(s=>s<=at).at(-1)||0;
      const kept=key==='noRecall' && best<=15 ? 0 : best;
      check(step===kept && at<=40 && at>=1 && step<=at,'Invalid prefix '+key);
      check(!step || trainPct>=3,'Training gate');
      check(values.length===9 && values.every(Number.isFinite),'Missing score');
      for(const k of [4,6,8]) check(values[k]===0 || (values[k]===1 && values[k-1]>=3),'Evaluation gate');
      const id=label+'/'+step, evidence=values.slice(2).join();
      check(!same.has(id)||same.get(id)===evidence,'Inconsistent score for the same choice');
      same.set(id,evidence);
    }
  }
}

function contrasts(data) {
  return csv([
    compare(data,'hybrid','full'),
    compare(data,'hybrid','swapped'),
    compare(data,'hybrid','fixed28'),
    compare(data,'hybrid','fixed15'),
    compare(data,'hybrid','record'),
    compare(data,'fixed15','full'),
    compare(data,'record','full'),
    compare(data,'patience','full'),
    compare(data,'earlyFull','full'),
    compare(data,'lateFull','full'),
    compare(data,'flexFull','full'),
  ]);
}

function run(args) {
  check(args.length===0 || (args.length===1 && args[0]==='--full'),
    'Usage: node benchmarks/recall/study.cjs [--full]');
  verifyRules();
  verifyArchive();
  const full=args.length===1;
  const count=full ? 1000 : 2;
  const rows=[];
  for (let i=0;i<count;i+=2) {
    const two=block(i);
    verifyBlock(two);
    rows.push(...two);
  }
  const saved=read('pairs.csv');
  const ledger=evidence(rows);
  check(full ? saved===ledger : saved.startsWith(ledger), 'Unexpected pair results');
  if (full) {
    const estimates=summary(rows), differences=contrasts(rows);
    check(estimates===read('summary.csv'), 'Summary changed');
    check(differences===read('contrasts.csv'), 'Contrasts changed');
    console.log(estimates);
    console.log(differences);
  }
  console.log('Verified order formulas, stop rules, 40 archived rounds, 40 pilot pairs, measured trace and '+count+' fresh pairs.');
}
run(process.argv.slice(2));
