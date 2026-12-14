'use strict';

// Offline benchmark only. See ../../tools/iterate.py and ../../tools/research.py.
// Independent reconstruction of the scheduling fixtures for cross-runtime checks.
// MT19937 with the single-word seeding and rejection sampling needed to replay
// Python's Random(seed). Only these small fixture ranges are supported.
// Integer seeds in [0, 2**32) and small positive ranges only.
function randomIntegers(seed) {
  const mt = new Uint32Array(624);
  mt[0] = 19650218;
  const mix = (x, k) => Math.imul(x ^ (x >>> 30), k);
  for (let i = 1; i < 624; i++) mt[i] = mix(mt[i-1], 1812433253) + i;
  let pos = 1;
  for (const pass of [0, 1]) {
    for (let j = 0; j < 624 - pass; j++) {
      const prev = mt[pos-1];
      mt[pos] = pass ? (mt[pos] ^ mix(prev, 1566083941)) - pos :
        (mt[pos] ^ mix(prev, 1664525)) + seed;
      if (++pos === 624) { mt[0] = mt[623]; pos = 1; }
    }
  }
  mt[0] = 0x80000000;
  pos = 624;
  function word() {
    if (pos === 624) {
      for (let i = 0; i < 624; i++) {
        const next = (mt[i] & 0x80000000) | (mt[(i+1)%624] & 0x7fffffff);
        mt[i] = mt[(i+397)%624] ^ (next >>> 1) ^ (next & 1 ? 0x9908b0df : 0);
      }
      pos = 0;
    }
    let x = mt[pos++];
    x ^= x >>> 11;
    x ^= (x << 7) & 0x9d2c5680;
    x ^= (x << 15) & 0xefc60000;
    return (x ^ (x >>> 18)) >>> 0;
  }
  return (lo, hi) => {
    const span = hi - lo + 1;
    let k;
    do { k = word() >>> Math.clz32(span); } while (k >= span);
    return lo + k;
  };
}

function median(values) {
  const sorted = values.slice().sort((a, b) => a-b);
  return (sorted[(sorted.length-1)>>>1] + sorted[sorted.length>>>1]) / 2;
}
const sum = a => a.reduce((x,y) => x+y,0);
const base = [0, 0, 'refine'];

// Policies encode [per-check startup ms, long-test correction %, scheduling rule].
// Only the forecast enters assignment. The actual times enter scoring later.
function plan(policy, job) {
  const [setup, tail, solver] = policy, {times, mid, workers} = job;
  const costs = times.map(t => t + setup + Math.floor(tail * Math.max(0,t-mid)/100));
  const order = times.map((_,i)=>i).sort((a,b)=>costs[b]-costs[a]);
  const groups = Array(times.length), loads = Array(workers).fill(0);
  for (const i of order) {
    const worker = loads.indexOf(Math.min(...loads));
    groups[i] = worker;
    loads[worker] += costs[i];
  }
  if (solver === 'longest-first') return groups;
  for (let k = 0; k < 4; k++) {
    let best = Math.max(...loads), high = loads.indexOf(best);
    let first = -1, second = -1;
    for (let i=0; i<groups.length; i++) {
      if (groups[i] !== high) continue;
      for (let j=0; j<groups.length; j++) {
        const low = groups[j];
        if (low === high) continue;
        const d = costs[i]-costs[j];
        if (loads[high]-d >= best || loads[low]+d >= best) continue;
        let next = Math.max(loads[high]-d,loads[low]+d);
        for (let w=0; w<workers; w++) {
          if (w!==low && w!==high && loads[w]>next) next = loads[w];
        }
        if (next < best) { first=i; second=j; best=next; }
      }
    }
    if (first === -1) break;
    const low = groups[second], d = costs[first]-costs[second];
    loads[high] -= d;
    loads[low] += d;
    groups[first] = low;
    groups[second] = high;
  }
  if (solver === 'moves') {
    for (let k=0; k<3; k++) {
      const high=loads.indexOf(Math.max(...loads)), low=loads.indexOf(Math.min(...loads));
      const gap=loads[high]-loads[low];
      let move = -1, best = Infinity;
      for (let i=0; i<groups.length; i++) {
        const penalty = Math.abs(gap-2*costs[i]);
        if (groups[i] === high && costs[i]<gap && penalty<best) { best=penalty; move=i; }
      }
      if (move === -1) break;
      groups[move] = low;
      loads[low] += costs[move];
      loads[high] -= costs[move];
    }
  }
  return groups;
}

function elapsed(job, groups) {
  const loads = Array(job.workers).fill(0);
  for (let i=0; i<groups.length; i++) loads[groups[i]] += job.actual[i];
  return Math.max(...loads);
}
function jobOf(times, actual, workers) {
  const job = {times,actual,workers,mid:Math.floor(median(times))};
  job.groups = plan(base,job);
  job.before = elapsed(job,job.groups);
  return job;
}
function synthetic(seed) {
  const rand=randomIntegers(seed);
  return Array.from({length:40},()=>{
    const w=rand(3,6), n=rand(3*w,7*w);
    const times=Array.from({length:n},()=>rand(300,8000));
    const m=rand(1,w), ids=[];
    if (n <= (m>5 ? 85 : 21)) {
      const pool=times.map((_,i)=>i);
      for(let k=0; k<m; k++) {
        const p=rand(0,n-k-1);
        ids.push(pool[p]); pool[p]=pool[n-k-1];
      }
    } else {
      while(ids.length < m) {
        const p = rand(0,n-1);
        if (!ids.includes(p)) ids.push(p);
      }
    }
    for (const p of ids) times[p] += rand(9000,34000);
    const setup=rand(2500,5500);
    return jobOf(times,times.map(t=>Math.floor(t*rand(92,108)/100)+setup),w);
  });
}

function score(jobs, plans) {
  const before=jobs.map(j=>j.before), after=jobs.map((j,i)=>elapsed(j,plans[i]));
  const gains = before.map((a,i)=>100*(a-after[i])/a);
  const p90 = a => a.slice().sort((x,y)=>x-y)[Math.ceil(.9*a.length)-1];
  const gain=median(gains), worst=Math.min(...gains);
  const total=sum(after), original=sum(before), tail=p90(after), beforeTail=p90(before);
  const passes=worst>=-10 && tail<=beforeTail && total<original && gain>=3;
  const penalty=Math.max(0,-worst-10)+Math.max(0,100*(tail-beforeTail)/beforeTail);
  const utility=gain+0.2*(100*(original-total)/original)-2*penalty;
  return {gain,worst,passes,total,original,tail,beforeTail,utility,wins:gains.filter(x=>x>0).length};
}
function assess(p, jobs) { return score(jobs,jobs.map(j=>plan(p,j))); }
function anchorFor(jobs) {
  const errors=jobs.flatMap(j=>j.times.map((t,i)=>j.actual[i]-t));
  return Math.max(100,Math.floor(median(errors)));
}

function keyFor(plans) {
  // Normalize worker labels independently inside every build.
  const group=[];
  for (const g of plans) {
    let n=0;
    const labels=[];
    for (const w of g) {
      if (labels[w]===undefined) labels[w]=n++;
      group.push(labels[w]);
    }
  }
  return String.fromCharCode(...group);
}
function distance([a,b,c],[x,y,z],anchor) {
  return Math.abs(a-x)*10/anchor+Math.abs(b-y)/5+5*(c!==z);
}
// Retain the three nearest observed policies, breaking equal distances in
// observation order. New proposals see only their own path's history.
function addNeighbor(row, policy, stats, i, anchor) {
  const d=distance(row.p,policy,anchor), top=row.neighbors;
  let at=0;
  while(at<top.length && top[at].d<=d) at++;
  if(at>=3) return;
  top.splice(at,0,{d, i, u:stats.utility});
  if (top.length>3) top.pop();
  let numerator=0,denom=0;
  for(const item of top) {
    numerator+=item.u/(1+item.d);
    denom+=1/(1+item.d);
  }
  row.expected=numerator/denom;
}

// The shared cache avoids recomputing a schedule for the same training window.
// A cache entry never changes which candidate ranks first or when it qualifies.
function search(jobs, boundary=15, cap=40, cache=new Map()) {
  const anchor=anchorFor(jobs), pool=[];
  for (let x=0; x<=20; x++) {
    for (const y of [-20,-10,0,10,20]) {
      for (const z of ['refine','longest-first','moves']) {
        if(x===0 && y===0 && z==='refine') continue;
        pool.push({p:[Math.floor(anchor*x/10),y,z],neighbors:[]});
      }
    }
  }
  const original=jobs.map(j=>j.groups);
  const seen=new Set([keyFor(original)]);
  const rows=[];
  let leader=0, prev=base, lastScore=score(jobs,original);
  let broad=boundary==='adaptive' ? 24 : boundary;
  for(let step=1; step<=cap; step++) {
    if(boundary==='adaptive' && step<=broad && step>8 && leader && step-1-leader>=5) broad=step-1;
    const weight=step<=broad ? 0.85 : 0.10;
    for(const row of pool) {
      addNeighbor(row,prev,lastScore,step-1,anchor);
      row.value=row.expected+weight*row.neighbors[0].d;
      if(step===1 && row.p[0]===anchor && !row.p[1] && row.p[2]==='refine') row.value=Infinity;
    }
    let candidate;
    while(pool.length) {
      let best=0;
      for(let i=1; i<pool.length; i++) if(pool[i].value>pool[best].value) best=i;
      const [next]=pool.splice(best,1);
      const k=next.p.join();
      if (!cache.has(k)) {
        const plans=jobs.map(j=>plan(next.p,j));
        cache.set(k,{id:keyFor(plans),score:score(jobs,plans)});
      }
      const {id}=cache.get(k);
      if(seen.has(id)) continue;
      seen.add(id); candidate=next; break;
    }
    if(!candidate) throw Error('Not enough distinct schedules at '+step);
    prev=candidate.p;
    lastScore=cache.get(prev.join()).score;
    const incumbent=rows[leader-1]?.stats;
    if (lastScore.passes && (!leader || lastScore.gain>incumbent.gain ||
      (lastScore.gain===incumbent.gain && lastScore.total<incumbent.total))) leader=step;
    rows.push({step,p:prev,stats:lastScore,leader,kept:leader===step,
      nearest:candidate.neighbors[0].i,expected:candidate.expected});
  }
  return {broad,rows};
}

module.exports = {search, assess, synthetic, jobOf, base, median, sum, randomIntegers};
