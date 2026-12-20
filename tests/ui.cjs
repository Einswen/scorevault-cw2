// DOM acceptance tests for this project. Offline fixtures are never packaged into the site.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {chromium} = require("playwright");
const live = process.argv.includes("--live");
const origin = "https://stscorevaultb01089110.z55.web.core.windows.net";
const backend = "https://func-scorevault-b01089110.azurewebsites.net/api/";
const token = live ? fs.readFileSync(".local/teacher.key","utf8").trim() : "offline-fixture";
const sample = {id:4,title:"Practice study",composer:"Studio",instrument:"Piano",license_type:"ORIGINAL",
  score_access:"PRIVATE",description:"Read slowly.",status:"READY"};
const errors = [];
async function exercise(browser,width) {
  const page = await browser.newPage({viewport:{width,height:width===390?844:900}});
  const traffic = [];
  let records = [sample];
  page.setDefaultTimeout(live ? 50000 : 6000);
  page.on("pageerror", e => errors.push(e.name));
  const fileNames = ["index.html","app.js","styles.css","config.js"];
  if(!live) {
    await page.route("https://stscorevaultb01089110.blob.core.windows.net/**",r=>r.fulfill({body:"Fixture"}));
    await page.route(origin+"/**",r=>{
      const name=new URL(r.request().url()).pathname.slice(1)||"index.html";
      return fileNames.includes(name) ? r.fulfill({path:"frontend/"+name}) : r.abort();
    });
    await page.route(backend+"**", async r=>{
      const req=r.request(), path=req.url().slice(backend.length), method=req.method();
      const id=Number(path.split("/")[1]);
      const row=records.find(s=>s.id===id);
      const body=req.postDataJSON()||{};
      const teacher=req.headers().authorization==="Bearer "+token;
      const reply=(json,status=200)=>r.fulfill({json,status,headers:{"access-control-allow-origin":origin}});
      if(path==="stats") return reply({total:records.length,with_demo:0,public_scores:0,by_instrument:{Piano:1},by_license:{ORIGINAL:1}});
      if(path==="translate") {
        const item=records.find(s=>s.id===body.id);
        return reply({id:item.id,to:body.to,source:body.to==="fr"?"A different revision":item.description||item.title,translated:"练习"});
      }
      if(path.endsWith("/check")) return reply({id,checked_at:new Date().toISOString(),
        files:["score","video"].map(kind=>({kind,audience:kind==="score"?"PUBLIC":"PRIVATE",
          path:"library/"+id+"/"+kind+"/file",expected_bytes:100,bytes_read:100,
          expected_sha256:"a".repeat(64),actual_sha256:"a".repeat(64),result:"match"}))});
      if(method==="GET" && path.endsWith("/score")) return reply({
        url:"https://stscorevaultb01089110.blob.core.windows.net/library/6/score/study.pdf?sig=offline",
        expires:new Date().toISOString(),bytes:100});
      if(method==="GET" && path==="scores") return reply({teacher,value:records});
      if(method==="GET" && path.endsWith("/video")) return reply({error:"Only the teacher can open this file."},403);
      if(method==="GET") return row ? reply(row) : reply({error:"Score not found."},404);
      if(!teacher) return reply({error:"Denied"},401);
      if(method==="POST" && path==="scores") {
        records.unshift({...body,id:6,status:"READY",score_file_name:body.file_name,score_verified:true});
        return reply({id:6},201);
      }
      if(method==="POST") {Object.assign(row,{video_file_name:body.file_name,video_verified:true}); return reply({id});}
      if(method==="PUT") {Object.assign(row,body);return reply({id});}
      if(method==="DELETE") {records=records.filter(x=>x.id!==id);return r.fulfill({status:204,headers:{"access-control-allow-origin":origin}});}
      return r.abort();
    });
  }
  page.on("response",res=>{
    if(res.url().startsWith(backend)) traffic.push([res.request().method(),res.url().slice(backend.length).split("?")[0],res.status()]);
  });
  async function fits(stage) {
    const violations=await page.evaluate(()=>[...document.querySelectorAll("body, main, #detail, dialog[open], .catalogue, .toolbar")].filter(el=>el.scrollWidth>el.clientWidth+2).map(el=>el.id||el.tagName));
    assert.deepEqual(violations,[],stage);
  }
  try {
    await page.goto(origin+"/",{waitUntil:"domcontentloaded"});
    await page.locator("#detail h2").waitFor();
    await fits("catalogue");
    if(live) {
      for(const file of fileNames) {
        const r=await page.request.get(origin+"/"+file);
        assert.ok(r.ok() && (await r.body()).equals(fs.readFileSync("frontend/"+file)),"Deployment differs: "+file);
      }
    }
    assert.equal(await page.locator("#btn-new").isVisible(),false);
    await page.fill("#search","definitely-no-such-title");
    await page.locator("#empty").waitFor();
    await page.fill("#search","");
    if(live) await page.getByRole("button",{name:/Canon in D/}).click();
    if(live) await page.locator("#detail h2",{hasText:"Canon"}).waitFor();
    await page.click("[data-act=translate]");
    await page.locator("#translation",{hasText:"Azure AI Translator"}).waitFor();
    await page.click("#btn-stats");
    await page.locator(".bar").first().waitFor();
    await fits("stats");
    await page.click("#panel [data-close]");
    await page.click("#btn-role");
    await page.fill("#key",token);
    await page.click("#login .primary");
    await page.locator("[data-act=edit]").waitFor();
    await page.click("#btn-new");
    await page.setInputFiles("#f-file","demo/Window-Light.pdf");
    await page.setInputFiles("#f-video","demo/Window-Light.mp4");
    await fits("create");
    assert.equal(await page.inputValue("[name=title]"),"Window Light");
    if(live) {
      // Live writes are covered separately by live_check.py. Never edit an existing score here.
      await page.click("#form-card [data-close]");
    } else {
      await page.fill("[name=composer]","<b>Studio</b>");
      await page.fill("textarea[name=description]","Practise slowly.");
      await page.selectOption("[name=score_access]","PUBLIC");
      await page.fill("[name=score_evidence]","Fixture");
      await page.fill("[name=video_evidence]","Fixture");
      await page.click("#submit");
      await page.locator("#detail h2",{hasText:"Window Light"}).waitFor();
      assert.equal(await page.locator(".composer b").count(),0);
      await page.click("[data-act=check]");
      await page.locator(".audit").nth(1).waitFor();
      assert.equal(await page.locator(".audit .verified").count(),2);
      await fits("file check");
      await page.click("#panel [data-close]");
      await page.click("#btn-role");
      await page.locator("#detail h2",{hasText:"Window Light"}).waitFor();
      assert.equal(await page.locator("[data-act=check]").count(),0);
      await page.click("[data-file=video]");
      await page.locator("#file-error",{hasText:"403"}).waitFor();
      await page.selectOption("#language","fr");
      await page.click("[data-act=translate]");
      await page.locator("#translation",{hasText:"saved note changed"}).waitFor();
      await page.selectOption("#language","zh-Hans");
      await page.click("[data-act=translate]");
      await page.locator("#translation",{hasText:"练习"}).waitFor();
      await page.click("[data-file=score]");
      await page.locator(".cue",{hasText:"Practise slowly."}).waitFor();
      assert.match(await page.innerText(".cue"),/练习/);
      await fits("bilingual practice");
      await page.click("#panel [data-close]");
      await page.click("#btn-log");
      await page.getByRole("button",{name:"File access"}).click();
      assert.equal(await page.locator(".events li").count(),2);
      assert.match(await page.innerText(".events"),/403/);
      await page.click("#panel [data-close]");
      await page.click("#btn-role");
      await page.fill("#key",token);
      await page.click("#login .primary");
      await page.click("[data-act=edit]");
      assert.ok(!await page.locator("#f-file").isVisible());
      await page.fill("[name=difficulty]","4");
      await page.click("#submit");
      await page.locator(".meta",{hasText:"Level 4"}).waitFor();
      await page.click("[data-act=del]");
      await page.click("#confirm-delete");
      await page.locator("#status",{hasText:"404"}).waitFor();
      assert.deepEqual(traffic.filter(r=>r[0]!=="GET").map(r=>r[0]),["POST","POST","POST","POST","POST","PUT","DELETE"]);
    }
    await page.click("#btn-role");
    await page.locator("#detail h2").waitFor();
    await page.click("#btn-log");
    await fits("trace");
    if (!live) {
      await page.getByRole("button",{name:"Changes"}).click();
      assert.equal(await page.locator(".events li").count(),4);
      assert.match(await page.innerText(".events"),/DELETE/);
    }
    assert.ok(!/(sig=|Bearer |offline-fixture)/.test(await page.innerText("#panel")));
    assert.deepEqual(errors,[]);
    console.log(live?"Azure":"Offline",width,"px PASS",traffic.length,"requests");
  } catch(err) {
    console.error("UI failure",width,err.name,String(err.message).split("\n")[0].slice(0,110),
      (await page.locator("#status").textContent({timeout:1000}).catch(()=>"")).slice(0,130),JSON.stringify(traffic.slice(-6)));
    throw new Error("UI checks failed");
  } finally { await page.close(); }
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined,headless:true});
  try {for(const width of [1366,390]) await exercise(browser,width);}
  finally {await browser.close();}
})().catch(e=>{console.error(e.name);process.exitCode=1;});
