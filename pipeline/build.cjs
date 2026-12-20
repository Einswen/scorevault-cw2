const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const crypto = require("node:crypto");
const root = process.argv[2] || ".local/site";
const files = ["index.html","app.js","styles.css","config.js","api.json"];
fs.mkdirSync(root,{recursive:true});
const source = name => fs.readFileSync("frontend/" + name,"utf8");
const ids = [...source("index.html").matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
assert.equal(ids.length, new Set(ids).size, "Duplicate element ID");
for (const id of ["app","toasts","modal","tools"]) assert(ids.includes(id));
for (const key of ["raa","ria","cia","uia","dia","vup"]) {
  const definition = JSON.parse(fs.readFileSync("infra/workflows/"+key+".json"));
  const {method,relativePath} = definition.triggers.library.inputs;
  const contract = JSON.parse(source("api.json")).scores[key.toUpperCase()];
  assert.equal(contract,method+" /api/"+relativePath);
  assert(!JSON.stringify(definition).includes("sig="));
}
for (const name of files) {
  const content = source(name);
  if(name.endsWith(".js")) execFileSync(process.execPath,["--check","frontend/"+name]);
  assert(!/(?:[?&]sig=|[?&]code=|AccountKey=|SharedAccessSignature=|BEGIN PRIVATE KEY|SQL_PASSWORD|TEACHER_HASH)/i.test(content), "Credential in "+name);
  fs.writeFileSync(path.join(root,name),content);
  console.log(name,crypto.createHash("sha256").update(content).digest("hex").slice(0,16));
}
assert.deepEqual(fs.readdirSync(root).sort(),files.sort(),"Unapproved files in published artifact");
for (const key of ["classroom_raa","classroom_cia","classroom_ria","classroom_uia","classroom_dia","classroom_upload"]) {
  assert(fs.existsSync("infra/workflows/"+key+".json"), "Missing classroom definition");
}
console.log("Validated six score contracts, six classroom definitions and five static files.");
