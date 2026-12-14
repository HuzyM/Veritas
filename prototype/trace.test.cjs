const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const src=require('node:fs').readFileSync(require('node:path').join(__dirname,'trace.js'),'utf8');
const {traceFrame, showTrace}=vm.runInNewContext(src+'\n;({traceFrame, showTrace})');
const item={id:184,title:'Shipping',rule:'Check R7',observed:'Paid',verdict:'Potential defect'};
test('only completed nodes reveal their results and both branches run concurrently',()=>{
  const frame=t=>Array.from(traceFrame(item,t),n=>n.status);
  assert.deepEqual(frame(0),['Running','Waiting','Waiting','Waiting']);
  assert.deepEqual(frame(3),['Done','Running','Running','Waiting']);
  assert.deepEqual(frame(6),['Done','Done','Running','Waiting']);
  assert.deepEqual(frame(10),['Done','Done','Done','Running']);
  assert.deepEqual(frame(12),Array(4).fill('Done'));
  assert.equal(traceFrame(item,11)[3].detail.includes(item.verdict),false);
  assert.equal(traceFrame(item,6)[2].detail.includes(item.observed),false);
});
test('trace uses case-specific observations and verdict, with literal text',()=>{
  const data={...item,observed:'<img>',verdict:'Inconclusive'};
  const end=traceFrame(data,12);
  assert.ok(end[1].detail.includes(item.rule));
  assert.ok(end[2].detail.includes(data.observed));
  assert.ok(end[3].detail.includes(data.verdict));
  assert.doesNotMatch(src,/innerHTML|insertAdjacentHTML|eval\(|fetch\(/);
  assert.equal(typeof showTrace,'function');
});
