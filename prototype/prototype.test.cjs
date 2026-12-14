const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function source() {
  return fs.readFileSync(path.join(__dirname, 'Veritas.html'), 'utf8');
}

test('local, accessible prototype with fictional evidence', () => {
  const html = source();
  for (const pattern of [/Fictional data/, /aria-live="polite"/, /:focus-visible/, /<table>/, /<dialog/, /prefers-reduced-motion/, /max-width:900px/]) {
    assert.match(html, pattern);
  }
  assert.doesNotMatch(html, /https?:|innerHTML|fetch\(|localStorage/);
  const ids = [...html.matchAll(/ id="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(ids).size, ids.length);
  for (const [, id] of html.matchAll(/(?:byId\('|href="#)([\w-]+)/g)) assert.ok(ids.includes(id), id);
});

test('differentiates missing, conflicting and revised rules from repeatable violations', () => {
  const src = source().split('<script>')[1].split('</script>')[0];
  new vm.Script(src);
  const model = vm.runInNewContext(src.split('// Bind controls')[0] + '\nstateFor');
  const verified = model('approved');
  assert.equal(verified.verdict, 'Verified defect');
  assert.equal(model('missing').verdict, 'Potential defect');
  assert.equal(model('missing').observed, verified.observed);
  assert.equal(model('flaky').verdict, 'Inconclusive');
  assert.equal(model('conflict').verdict, 'Inconclusive');
  assert.equal(model('revised').count, 0);
  assert.equal(model('stale').canReview, false);
  assert.equal(model('approved').canReview, true);
  for (const key of ['unavailable','cancelled','queued','running','failed','revoked','expired','offline','empty','signin']) {
    assert.equal(model(key).canReview, false, key);
    assert.notEqual(model(key).verdict, 'Verified defect', key);
  }
});

test('mobile return link and stale revision identity are explicit', () => {
  const html = source();
  assert.match(html, /href="#rail"/);
  assert.match(html, /id="revisions"/);
  assert.match(html, /id="runNumber"/);
});
