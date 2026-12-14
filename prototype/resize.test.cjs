const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function setup() {
  const code = fs.readFileSync(path.join(__dirname, 'resize.js'), 'utf8');
  const values = {};
  const nodes = {};
  const element = () => ({
    append(el) { nodes[el.id] = el; },
    setAttribute(k,v) { this[k] = String(v); },
    setPointerCapture(id) { this.capture = id; },
    releasePointerCapture(id) { assert.equal(this.capture,id); this.capture=null; }
  });
  nodes.shell = element();
  nodes.inspector = element();
  const document = {
    body: {style: {setProperty(k,v){ values[k]=v; },getPropertyValue(k){return values[k]||'';}}},
    head:element(), createElement:element, getElementById:id=>nodes[id]
  };
  const mount=vm.runInNewContext(code+'\nsetupResize',{document});
  mount();
  return {nodes,values,mount};
}
const key = (el,key,shiftKey=false) => el.onkeydown({key,shiftKey,preventDefault(){},stopPropagation(){}});
test('keyboard resizing has physical direction, clamps, resets and reflects ARIA',()=>{
  const {nodes,values}=setup();
  const left=nodes['resize-nav'],right=nodes['resize-props'];
  assert.equal(left.role,'separator');
  assert.equal(left['aria-valuenow'],'244');
  key(left,'ArrowRight'); key(right,'ArrowRight');
  assert.equal(values['--nav-width'],'252px');
  assert.equal(values['--props-width'],'292px');
  key(left,'Home'); key(left,'ArrowLeft');
  assert.equal(left['aria-valuenow'],'196');
  key(right,'End'); key(right,'ArrowLeft');
  assert.equal(right['aria-valuenow'],'380');
  key(right,'Enter'); left.ondblclick();
  assert.equal(right['aria-valuenow'],'300');
  assert.equal(left['aria-valuenow'],'244');
});
test('pointer capture bounds drag and retains size after inspector is redrawn',()=>{
  const {nodes,values,mount}=setup();
  const right=nodes['resize-props'];
  const event={button:0,pointerId:7,clientX:960,preventDefault(){}};
  right.onpointerdown(event);
  assert.equal(right.capture,7);
  right.onpointermove({...event,clientX:920,pointerId:9});
  assert.equal(right['aria-valuenow'],'300');
  right.onpointermove({...event,clientX:1200});
  assert.equal(values['--props-width'],'230px');
  right.onpointerup(event);
  assert.equal(right.capture,null);
  delete nodes['resize-props'];
  mount();
  assert.equal(nodes['resize-props']['aria-valuenow'],'230');
});
