const ls = require('@neo4j-cypher/language-support');
const fs = require('fs');
const names = Object.keys(ls).filter(k => /lint|valid|parse/i.test(k));
if (process.argv[2] === '--list') { console.log(names.join('\n')); process.exit(0); }
let bad = 0;
for (const f of process.argv.slice(2)) {
  const q = fs.readFileSync(f, 'utf8');
  const r = ls.lintCypherQuery ? ls.lintCypherQuery(q, {}) : ls.validateSyntax(q, {});
  const diags = (r.diagnostics || r).filter(d => d.severity === 1);
  if (diags.length) { bad++; console.log(f); for (const d of diags) console.log('   ', d.message.split('\n')[0], JSON.stringify(d.range.start)); }
}
console.log(bad ? `${bad} files with errors` : 'all ok');
