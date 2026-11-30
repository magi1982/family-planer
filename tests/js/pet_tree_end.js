// No evolution tree goes deeper than the server's last step (LAST_STEP in pets.py), and every way ends in a final form.
// Run: node tests/js/pet_tree_end.js 5  (used by tests/test_pets_end.py)
const path = require('path');
global.window = {};
require(path.join(__dirname, '../../frontend_src/pets/pets4.js'));
require(path.join(__dirname, '../../frontend_src/pets/tree.js'));
const TR = window.FPTREE; const last = Number(process.argv[2] || 5); const errors = []; let ends = 0;
for (const [k] of window.P4.LIST) {
  if (!window.P4.BY[k]) continue;
  const walk = (nd, depth) => {
    if (depth > last) errors.push(`${k}: ${nd.name} is at step ${depth}, the server stops at ${last}`);
    if (!nd.kids.length) { ends += 1; if (depth < 3) errors.push(`${k}: ${nd.name} ends at step ${depth}`); }
    nd.kids.forEach((c) => walk(c, depth + 1));
  };
  walk(TR.tree(k), 0);
}
if (errors.length) { console.error(errors.slice(0, 20).join('\n')); process.exit(1); }
console.log(`ok: ${ends} final forms`);
