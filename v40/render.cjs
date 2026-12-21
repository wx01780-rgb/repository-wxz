// Offline printing. Supply a local Chromium executable through CHROME_PATH if needed.
const {chromium}=require('playwright'), path=require('path'), {pathToFileURL}=require('url');
(async()=>{
 const dir=path.join(__dirname,'报告'), stem=path.join(dir,'HGAT-PPO_V4.0_飞机装配计算调度');
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',args:['--disable-background-networking','--no-first-run','--disable-sync']});
 try{
 const pg=await browser.newPage({offline:true});
 const errors=[];
 pg.on('pageerror',err=>errors.push(err.message));
 await pg.goto(pathToFileURL(stem+'.html').href);
 for(let j=0;j<7;j++){
   await pg.selectOption('#case','S'+j);
   await pg.selectOption('#arm',{index:j});
   if(await pg.locator('#comparison tbody tr').count()!==7)throw new Error('scenario');
   for(let k=1;k<=5;k++){
     await pg.selectOption('#kind','T'+k);
     if(!await pg.locator('#grid tbody tr').count())throw new Error('missing task')
   }
 }
 if(errors.length)throw new Error(errors.join(' '));
 console.log('Verified 7 scenarios and 35 trace filters');
 await pg.emulateMedia({media:'print'});
 await pg.goto(pathToFileURL(stem+'.html').href);
 await pg.evaluate(()=>document.fonts.ready);
 const data=await pg.evaluate(()=>[...document.querySelectorAll('article')].map(a=>{
 const foot=a.querySelector('footer'),last=foot.previousElementSibling;
 return [Math.round(foot.getBoundingClientRect().top-last.getBoundingClientRect().bottom),a.scrollWidth-a.clientWidth]
 }));
 console.log('Space before footer, overflow',data);
 if(data.length!==7||data.some(([g,w])=>g<7||w>0))throw new Error('check spacing');
 await pg.pdf({path:stem+'.pdf',printBackground:true,preferCSSPageSize:true,tagged:true,outline:true});
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

