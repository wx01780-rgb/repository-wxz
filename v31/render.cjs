// Offline printing. Supply a local Chromium executable through CHROME_PATH if needed.
const {chromium}=require('playwright'), path=require('path'), {pathToFileURL}=require('url');
(async()=>{
 const dir=path.join(__dirname,'报告'), stem=path.join(dir,'HGAT-PPO_V3.1_机理与消融实验报告');
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',args:['--disable-background-networking','--no-first-run','--disable-sync']});
 try{
 const pg=await browser.newPage({offline:true});
 await pg.emulateMedia({media:'print'});
 await pg.goto(pathToFileURL(stem+'.html').href);
 await pg.evaluate(()=>document.fonts.ready);
 const data=await pg.evaluate(()=>[...document.querySelectorAll('article')].map(a=>{
 const foot=a.querySelector('footer'),last=foot.previousElementSibling;
 return [Math.round(foot.getBoundingClientRect().top-last.getBoundingClientRect().bottom),a.scrollWidth-a.clientWidth]
 }));
 console.log('Space before footer, overflow',data);
 if(data.length!==9||data.some(([g,w])=>g<7||w>0))throw new Error('check spacing');
 await pg.pdf({path:stem+'.pdf',printBackground:true,preferCSSPageSize:true,tagged:true,outline:true});
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
