// Live smoke test for the ScoreVault studio UI. No writes: it only signs in with the demo teacher.
const assert = require("node:assert/strict");
const {chromium} = require("playwright");
const origin = "https://stscorevaultb01089110.z55.web.core.windows.net/";
const errors = [];
const demoEmail = process.env.SV_DEMO_EMAIL || "";
const demoPassword = process.env.SV_DEMO_PASSWORD || "";

async function exercise(browser, width) {
  const page = await browser.newPage({viewport: {width, height: width === 390 ? 844 : 1000}});
  page.setDefaultTimeout(60000);
  page.on("pageerror", e => errors.push(e.message));
  try {
    await page.goto(origin, {waitUntil: "domcontentloaded"});
    await page.locator(".score-card").first().waitFor();
    assert.ok(await page.locator(".score-card").count() >= 1, "library has scores");
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2), false,
      "no horizontal overflow at " + width);
    await page.locator(".score-card").first().click();
    await page.locator(".detail-head h1").waitFor();
    assert.ok(await page.locator(".viewer iframe, .viewer img").count() > 0, "staff score viewer renders");
    await page.locator('[data-action="activity"]').first().dispatchEvent("click");
    await page.locator("#modal").getByText("API activity", {exact:true}).waitFor();
    assert(!(await page.locator('#modal').innerText()).includes("sig="));
    await page.locator('#modal [data-action="close-modal"]').first().click();
    await page.goto(origin + "#/library", {waitUntil: "domcontentloaded"});
    if (demoEmail && demoPassword) {
      await page.locator('[data-action="open-auth"]').first().click();
      await page.fill('#login-form input[name="email"]', demoEmail);
      await page.fill('#login-form input[name="password"]', demoPassword);
      await page.locator('#login-form button[type="submit"]').click();
      await page.waitForFunction(() => !document.getElementById("modal").open, {timeout: 60000});
      await page.goto(origin + "#/studio", {waitUntil: "domcontentloaded"});
      await page.getByText("Homework you set").waitFor();
      await page.locator('[data-action="signout"]').click();
      await page.locator('[data-action="open-auth"]').first().waitFor();
    } else {
      console.log("Sign-in check skipped: set SV_DEMO_EMAIL / SV_DEMO_PASSWORD from the local accounts file");
    }
    assert.deepEqual(errors, [], "no page errors");
    console.log("Studio UI", width, "px PASS");
  } finally {
    await page.close();
  }
}

(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined, headless: true});
  try {
    for (const width of [1366, 390]) await exercise(browser, width);
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e.name, String(e.message).split("\n")[0]); process.exitCode = 1; });
