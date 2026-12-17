// Optional browser smoke test against a disposable local server.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");

(async () => {
  const browser = await chromium.launch({channel:"msedge",headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:920}});
    page.setDefaultTimeout(15000);
    const errors = [];
    page.on("pageerror", error=>errors.push(String(error)));
    await page.goto("http://127.0.0.1:18126/");
    await page.locator("input").fill("Phí chuyển tiền liên ngân hàng là bao nhiêu?");
    await page.locator("input").press("Enter");
    await page.getByText("Chưa đúng",{exact:true}).click();
    await page.getByText("Đã ghi nhận").waitFor();
    await page.reload();
    await page.locator("#references .src").first().waitFor();
    await page.locator("input").fill("Còn hạn mức thì sao?");
    await page.locator("input").press("Enter");
    await page.getByText("transfer-limit",{exact:true}).waitFor();
    await page.locator("#clear").click();
    await page.reload();
    await page.locator("#welcome").waitFor();
    await page.getByText("Giám sát",{exact:true}).click();
    await page.locator("#rows button").first().waitFor();
    await page.locator("#auto").uncheck();
    await page.locator("#filter").selectOption("review");
    const reviewed = await page.locator("#rows button").first().innerText();
    await page.locator("#rows button").first().click();
    await page.locator("#note").fill("Kiểm tra trên dữ liệu minh họa");
    await page.locator("#verdict").selectOption("pass");
    await page.getByText("Lưu đánh giá").click();
    await page.locator("#rows button").first().waitFor({state:"detached"});
    await page.setViewportSize({width:390,height:844});
    await page.locator("#filter").selectOption("all");
    await page.getByText(reviewed,{exact:true}).click();
    assert.equal(await page.locator("#verdict").inputValue(),"pass");
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.locator("#close").click();
    if(process.env.MONITOR_SHOT) {
      await page.setViewportSize({width:1280,height:920});
      for(const variant of ["old","new"]){
        const wait=page.waitForResponse(r=>r.url().endsWith("source="+variant)&&r.ok());
        await page.locator("#source").selectOption(variant);
        await wait;
        await page.getByText("blind-16",{exact:true}).waitFor();
        await page.locator("#filter").selectOption("slow");
        await page.locator("#rows button").first().click();
        assert.equal(await page.locator("#review").isVisible(),false);
        await page.locator("#close").click();
      }
      await page.screenshot({path:process.env.MONITOR_SHOT,fullPage:true});
    }
    assert.deepEqual(errors,[]);
    console.log("Feedback, dashboard, review persistence and mobile layout OK");
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1});
