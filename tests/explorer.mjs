import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
import {search, passages} from "../demo/search.mjs";

const json = name => JSON.parse(readFileSync(new URL("../demo/" + name, import.meta.url)));
const rows = Object.entries(json("corpus.json")).flatMap(([name, parts]) =>
  parts.map(part => ({name:name+".txt", ...part})));
const sample = q => search(rows,q,true);
assert.match(sample("Where is Beacon hosted?")[0].text,/Sydney/);
assert.match(sample("Who supports Juniper?")[0].text,/Customer Care/);
assert.match(sample("How long does Cedar retain records?")[0].text,/7 years/);
assert.deepEqual(sample("How much does Atlas cost?"),[]);
assert.deepEqual(sample("What are Atlas and Beacon used for?").map(r=>r.name).sort(),["Atlas.txt","Beacon.txt"]);
const lines = passages("policy.txt","Travel rules\n\nReceipts are required within five days.");
assert.equal(search(lines,"receipts")[0].location,"line 3");
const keys = new Set(rows.map(row => row.name+"#"+row.location));
const cases = json("v1-results.json").cases;
assert.equal(new Set(cases.map(item=>item.id)).size,100);
assert.equal(cases.length,300);
for(const c of cases) for(const id of [...c.hits,...c.gold_passages]) assert.ok(keys.has(id),id);
console.log("Sample searches, missing evidence, local line references and all 300 ranking records passed.");
