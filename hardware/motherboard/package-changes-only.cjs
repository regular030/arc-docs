const fs=require('node:fs'),path=require('node:path');
const root=__dirname,site=path.resolve(process.argv[2]||'');
const expected=path.resolve('C:/Users/kunsh/.codex/visualizations/2026/10/25/01a17522-84d5-7452-a7a9-fe5c7f8ead34/arc-motherboard-reference');
if(site.toLowerCase()!==expected.toLowerCase())throw Error('Unexpected Site checkout');
const manifestPath=path.join(site,'.openai/hosting.json'),manifest=JSON.parse(fs.readFileSync(manifestPath,'utf8'));
if(manifest.project_id!=='appgprj_6b106baf78f88191886400d825f3348b')throw Error('Unexpected Site identity');
const out=path.join(site,'out'),folder=path.join(out,'hardware/motherboard');fs.mkdirSync(folder,{recursive:true});
const html=fs.readFileSync(path.join(root,'changes-only.html'),'utf8');fs.writeFileSync(path.join(out,'index.html'),html);fs.writeFileSync(path.join(folder,'finish-wiring.html'),html);fs.writeFileSync(path.join(folder,'changes-only.html'),html);
// Existing bookmarks open the same current checklist; old reference content is not deployed.
const report={htmlPages:3,aliases:[]};
for(const file of fs.readdirSync(root).filter(x=>x.endsWith('.html')&&!['changes-only.html','finish-wiring.html'].includes(x))){
const sheet=/04/.test(file)?'04':/05|monitor/.test(file)?'05':/replacement-02/.test(file)?'02':/replacement-01/.test(file)?'01':'';
const target='/hardware/motherboard/finish-wiring'+(sheet?'#sheet'+sheet:'');
const doc='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ARC · Changes to make</title><meta http-equiv="refresh" content="0;url='+target+'"></head><body><p><a href="'+target+'">Open the current changes checklist</a></p><script>location.replace('+JSON.stringify(target)+')</script></body></html>';
fs.writeFileSync(path.join(folder,file),doc);report.aliases.push({file,target});
}
manifest.static={...manifest.static,directory:'out'};fs.writeFileSync(manifestPath,JSON.stringify(manifest,null,2)+'\n');
fs.writeFileSync(path.join(out,'.nojekyll'),'');console.log(JSON.stringify({output:out,htmlPages:report.htmlPages,redirects:report.aliases.length,legacyContentPublished:false}));
