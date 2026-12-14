const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

test('workspace exposes a skip link before navigation and a focusable main target', () => {
  const html = fs.readFileSync(path.join(__dirname, 'Veritas-Workspace.html'), 'utf8');
  const skip = html.match(/<a\b[^>]*\bhref="#main"[^>]*>Skip to main content<\/a>/);
  assert.ok(skip, 'skip link');
  assert.ok(skip.index < html.indexOf('<nav'));
  assert.match(html, /<main id="main" tabindex="-1">/);
});
