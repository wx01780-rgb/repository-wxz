// Node.js / marked / Playwright. No network assets.
const path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
(async()=>{
 const {marked}=await import(pathToFileURL(require.resolve('marked')).href);
 const dir=path.resolve(process.argv[2]);
 const pages=fs.readFileSync(path.join(dir,'E1.1-A专项诊断报告.md'),'utf8').split(/\n(?=## )/);
 const html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>V5.3 E1.1-A 跨任务影响机制专项诊断</title><style>'+fs.readFileSync(path.join(__dirname,'report.css'),'utf8')+'</style><body>'+
 pages.map((t,i)=>'<article><header><span>飞机柔性装配　/　云边端计算调度</span><span>V5.3　/　E1.1-A　·　跨任务影响机制</span></header><section>'+marked.parse(t.trim())+'</section><footer><span>种子 42　·　冻结 V4.1　·　单步配对重放　·　24 个开发窗口</span><span>'+String(i+1).padStart(2,'0')+'　/　'+String(pages.length).padStart(2,'0')+'</span></footer></article>').join('')+'</body></html>';
 const p=path.resolve(process.argv[3]||'e11a-print.html');const embedded=html.replace(/src="(figures\/[a-z]+\.svg)"/g,(_,n)=>'src="data:image/svg+xml;base64,'+fs.readFileSync(path.join(dir,n)).toString('base64')+'"');
 fs.writeFileSync(p,embedded);
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',args:['--disable-background-networking','--no-first-run','--disable-sync']});
 try{
 const pg=await browser.newPage({offline:true});
 await pg.emulateMedia({media:'print'});await pg.goto(pathToFileURL(p).href);
 await pg.evaluate(()=>document.fonts.ready);
 // The PDF references the E1.1-A branch. HTML and Markdown keep relative links.
 await pg.evaluate(()=>{for(const el of document.links){if(el.getAttribute('href').startsWith('https://'))continue;el.href='https://github.com/wx01780-rgb/repository-wxz/blob/v5.3-e11a-mechanism-diagnostic/results/v5.3/e11a/'+el.getAttribute('href')}});
 const geom=await pg.evaluate(()=>Array.from(document.querySelectorAll('article'),a=>{
 const f=a.querySelector('footer').getBoundingClientRect(),s=a.querySelector('section');
 return {gap:Math.round(f.top-s.getBoundingClientRect().bottom),overflow:s.scrollWidth-s.clientWidth,
 missing:[...s.querySelectorAll('img')].filter(x=>!x.naturalWidth).length}}));
 console.log(geom);if(geom.length!==pages.length||geom.some(x=>x.gap<6||x.overflow>1||x.missing))throw Error('layout');
 await pg.pdf({path:path.join(dir,'E1.1-A专项诊断报告.pdf'),preferCSSPageSize:true,printBackground:true,tagged:true,outline:true});
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
