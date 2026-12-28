/* Offline cross-check of the independent report tables against the frozen R8 planner. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const A = require("../src/kernel");
const book = require("../rules/follow8.json");
const plans = Object.fromEntries(book.menu.map(q => [q.id, q]));
const route = (key, T, prior) => A.scheduled(plans[key], A.observation(T, prior));
const file = name => fs.readFileSync(path.join(__dirname, "..", "evolution", name), "utf8");
const table = html => JSON.parse(html.match(/^const flights=(.+);$/m)[1]);
const report = file("TowerOrbit_R1-R8.html");
const grid = table(report);
assert.deepEqual(grid, table(file("index.html")));
assert.equal(Object.keys(grid).length, 46);
assert(!report.includes("../"));
assert.equal(JSON.parse(report.match(/^const historyRows=(.+);$/m)[1]).length, 8);
const close = (u, v, d=1e-7) => assert(Math.abs(u - v) < d, u + " != " + v);
let stops = 0, photos = 0;
for (const [mark, [n, frames, length, low, high, turns]] of Object.entries(grid)) {
  const T = Number(mark);
  const r = route("C8U", T);
  const e = A.cost(r);
  assert.equal(r.rings.length, T < 44 ? 4 : 3);
  assert(r.order);
  assert.deepEqual([e.stops,e.photos], T < 44 ? [82,104] : [74,102]);
  assert.deepEqual([e.stops,e.photos], [n,frames]);
  close(e.L, length, 0.050001);
  close(e.min, Number(low), 0.005001);
  close(e.max, Number(high), 0.005001);
  const alt = route(T < 44 ? "F8U" : "TiltU", T);
  assert.deepEqual(A.cost(alt), e);
  assert.deepEqual(alt.rings, r.rings);
  assert.deepEqual(alt.counts, r.counts);
  assert.equal(turns.length, r.rings.length);
  for (const [i,[count,r0,r1,z0,z1,phase,p,q]] of turns.entries()) {
    assert.equal(count,r.counts[i]);
    const first=A.shotPattern(r,i,0), last=A.shotPattern(r,i,count-1);
    close(first.radius,r0); close(last.radius,r1);
    close(first.height,z0); close(last.height,z1);
    close(-360*r.phases[i]/count,phase);
    close(first.pitches[0],p);
    assert.equal(first.pitches.length,q===null?1:2);
    if(q!==null) close(first.pitches[1],q);
  }
  assert.deepEqual(r.rings.at(-1),[15,7.5,-20,null]);
  close(A.cost(route("A",T)).max,100);
  assert.throws(()=>A.scheduled(plans.C8U,{T,site:"unavailable"}));
  assert.throws(()=>A.scheduled(plans.C8U,{T,H:30,h:26}));
  assert.throws(()=>A.scheduled(plans.C8K,{T}));
  const known=route("C8K",T,{H:T-4,h:T-12});
  if(T<44) assert.deepEqual(known.rings,r.rings);
  stops+=n; photos+=frames;
}
const example=route("C8U",44);
assert.equal(route("C8U",43.9).rings.length,4);
assert.equal(example.rings.length,3);
console.log("Verified 46 archived heights,",stops,"stops,",photos,"photos and the 44 m switch.");
