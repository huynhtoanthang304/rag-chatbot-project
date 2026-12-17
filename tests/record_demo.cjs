// Record real browser views of the local demo. Requires Playwright and Edge.
const {chromium}=require("playwright");
const fs=require("node:fs");
const path=require("node:path");
const dir=path.resolve(__dirname,"..","docs");
fs.mkdirSync(dir,{recursive:true});
(async()=>{
  const browser=await chromium.launch({channel:"msedge",headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1366,height:880}});
    const recorder=await browser.newPage();
    await recorder.evaluate(()=>{
      const canvas=document.createElement('canvas');
      canvas.width=1366;canvas.height=880;
      window.ctx=canvas.getContext("2d");
      window.buffers=[];
      const stream=canvas.captureStream(10);
      window.rec=new MediaRecorder(stream,{mimeType:"video/webm;codecs=vp8",videoBitsPerSecond:3500000});
      rec.ondataavailable=e=>buffers.push(e.data);
    });
    let recording=false;
    async function frame(ms,file){
      const shot=await page.screenshot({path:file?path.join(dir,file):undefined});
      await recorder.evaluate(async ({data,ms,start})=>{
        const img=new Image();
        img.src='data:image/png;base64,'+data;
        await img.decode();
        if(start)rec.start();
        await new Promise(resolve=>{
          const draw=()=>ctx.drawImage(img,0,0);
          draw();
          const timer=setInterval(draw,100);
          setTimeout(()=>{clearInterval(timer);resolve()},ms)
        });
      },{data:shot.toString("base64"),ms,start:!recording});
      recording=true;
    }
    page.setDefaultTimeout(10000);
    await page.goto("http://127.0.0.1:8018/");
    await page.getByText(/79 đoạn tài liệu/).waitFor();
    await frame(2100,"home.png");
    await page.locator('[data-q*="liên ngân hàng"]').click();
    await page.locator("#references .src").first().waitFor();
    await frame(2900,"chat.png");
    await page.locator("#references .src").first().click();
    await frame(2600);
    await page.locator("summary").first().click();
    await page.locator("input").fill("Còn hạn mức thì sao?");
    await frame(1200);
    await page.locator("input").press("Enter");
    await page.getByText("transfer-limit",{exact:true}).waitFor();
    await frame(3000);
    await page.locator("input").fill("Dự báo giá vàng tuần sau được không?");
    await frame(1000);
    await page.locator("input").press("Enter");
    await page.getByText("Từ chối",{exact:true}).waitFor();
    await frame(2200);
    await page.getByText("Giám sát",{exact:true}).click();
    await page.locator("#source").selectOption("new");
    await page.getByText("blind-16",{exact:true}).waitFor();
    await page.locator("#filter").selectOption("slow");
    await page.evaluate(()=>window.scrollTo(0,0));
    await frame(3000);
    await page.getByText("blind-7",{exact:true}).click();
    await frame(3600,"trace.png");
    const data=await recorder.evaluate(async()=>{
      await new Promise(resolve=>{rec.onstop=resolve;rec.stop()});
      return await new Promise(resolve=>{
        const reader=new FileReader();
        reader.onload=()=>resolve(reader.result.split(",")[1]);
        reader.readAsDataURL(new Blob(buffers,{type:"video/webm"}))
      })
    });
    const info=await recorder.evaluate(async b64=>{
      const v=document.createElement("video");
      v.src="data:video/webm;base64,"+b64;
      await new Promise((resolve,reject)=>{v.onloadeddata=resolve;v.onerror=reject});
      return [v.videoWidth,v.videoHeight]
    },data);
    fs.writeFileSync(path.join(dir,"demo.webm"),Buffer.from(data,"base64"));
    console.log(info,"saved",data.length);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
