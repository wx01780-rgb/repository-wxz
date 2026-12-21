const {chromium}=require('playwright'), path=require('path'), {pathToFileURL}=require('url');
(async()=>{
 const stem=path.resolve(process.argv[2],'V4.3_资源状态特征与训练充分性验证报告');
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',args:['--disable-background-networking','--no-first-run','--disable-sync']});
 try{
 const pg=await browser.newPage({offline:true});
 await pg.emulateMedia({media:'print'});
 await pg.goto(pathToFileURL(stem+'.html').href);
 await pg.evaluate(()=>document.fonts.ready);
 const data=await pg.evaluate(()=>[...document.querySelectorAll('article')].map(a=>{
 const foot=a.querySelector('footer'),last=foot.previousElementSibling;
 return [Math.round(foot.getBoundingClientRect().top-last.getBoundingClientRect().bottom),Math.max(...[...a.querySelectorAll('table, .chart,svg')].map(b=>Math.round(b.getBoundingClientRect().right-foot.getBoundingClientRect().right)))]
 }));
 console.log('Footer space, right overflow',data);
 if(data.length!==10||data.some(([g,w])=>g<7||w>1))throw new Error('spacing');
 await pg.pdf({path:stem+'.pdf',printBackground:true,preferCSSPageSize:true,tagged:true,outline:true});
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
