'use strict';
const $=id=>document.getElementById(id);
const token=location.hash.slice(1)||sessionStorage.getItem('local-session')||'';
history.replaceState(null,'','/');
sessionStorage.setItem('local-session',token);
const el=(tag,cls,...children)=>{
  const e=document.createElement(tag);
  if(cls)e.className=cls;
  e.append(...children.filter(x=>x!==null&&x!==undefined));
  return e;
};
const div=(cls,...a)=>el('div',cls,...a), p=s=>el('p','',s);
function btn(name,fn,cls=''){
  const b=el('button',cls,name); b.type='button';b.onclick=fn;return b;
}
function svg(tag,attrs){
  const e=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);
  return e;
}
function symbol(kind){
  const icons={
    Email:'M2 5h20v14H2z M2 6l10 7L22 6',
    'Password manager':'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
    Internet:'M2 9q10-10 20 0M5 12q7-7 14 0M8 15q4-4 8 0M12 19h.1',
    Phone:'M6 2h12v20H6zM11 19h2',
    Photos:'M3 4h18v16H3zM3 17l5-6 4 4 3-3 6 7M15 8h.1',
    'Smart home':'M2 11L12 2l10 9M5 9v12h14V9M10 21v-7h4v7',
    Domain:'M22 12a10 10 0 1 0-20 0a10 10 0 1 0 20 0M2 12h20M12 2q-9 10 0 20q9-10 0-20',
    Subscription:'M2 5h20v14H2zM2 9h20M6 15h4',
    Cloud:'M6 19a5 5 0 0 1 0-10 7 7 0 0 1 13 2 4 4 0 1 1 0 8Z'
  };
  const icon=svg('svg',{viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':1.8,'stroke-linejoin':'round','stroke-linecap':'round','aria-hidden':'true'});
  icon.append(svg('path',{d:icons[kind]||'M4 4h16v16H4zM8 9h8M8 14h4'}));
  return div('symbol',icon);
}
const fmt=s=>s?new Date(s+'T12:00:00').toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'}):'Not recorded';
const fields=['id','label','kind','owner','signin','recovery','checked','expires','depends'];
let state,active=0,saving=false;
const dialog=$('dialog'),box=$('contents'),tone=['good','warn','danger'];
async function call(path,value){
  const opts={headers:{'X-Session':token},credentials:'omit',redirect:'error'};
  if(value){opts.method='POST';opts.body=JSON.stringify(value);opts.headers['Content-Type']='application/json'}
  const r=await fetch('/api/'+path,opts);
  const data=await r.json();
  if(!r.ok)throw Error(data.error||'Could not complete the request. Open the current session link.');
  return data;
}
function open(step,title,...content){
  $('step').textContent=step;$('dialogTitle').textContent=title;box.replaceChildren(...content);$('error').textContent='';
  if(!dialog.open)dialog.showModal();
  dialog.scrollTop=0;
}
$('close').onclick=()=>dialog.close();
async function save(op,value){
  if(saving)return;
  saving=true;
  try{
    state=await call('state',{op,value,revision:state.revision});
    active=0;$('search').value='';dialog.close();draw();
  }catch(e){$('error').textContent=e.message}finally{saving=false}
}
function ring(counts,n){
  let offset=0;
  const canvas=svg('svg',{viewBox:'0 0 132 132','aria-hidden':'true'});
  for(const lv of [2,1,0]){
    const fraction=counts[lv]/n*100;
    if(fraction)canvas.append(svg('circle',{cx:66,cy:66,r:57,pathLength:100,fill:'none',stroke:['#31937a','#e9b44e','#dc7151'][lv],'stroke-width':12,'stroke-dasharray':(fraction===100?100:Math.max(0.1,fraction-.8))+' 100','stroke-dashoffset':-offset}));
    offset+=fraction;
  }
  return div('ring',canvas,div('center',el('b','',n),el('span','',n===1?'service':'services')));
}
function draw(){
  const rows=state.items,n=rows.length;
  $('mode').textContent=state.demo?'Fictional demo':'On this device';
  $('day').textContent='Household access  /  '+fmt(state.today);
  $('notice').textContent=state.demo?'Demo with fictional services. Changes disappear when you stop the demo. Start without --demo to keep your own inventory.':'';
  $('list').hidden=!n;
  if(!n){
    const logo=el('img','art');logo.src='/key.svg';logo.alt='';
    const choices=div('choices');
    for(const name of ['Email','Password manager','Phone','Internet']){
      const b=btn(name,()=>wizard(null,name));b.prepend(symbol(name));choices.append(b);
    }
    $('overview').replaceChildren(div('empty pane',logo,el('h2','','What would you need first?'),
      p('Imagine losing your phone. Start with one service you would need to get back in. A nickname is enough. Keep passwords and recovery codes out of this inventory.'),choices,btn('Restore a local backup',()=>files(),'link')));
    return;
  }
  const counts=[0,1,2].map(l=>rows.filter(r=>r.level===l).length);
  const key=div('metrics',el('h3','','Recovery checks'));
  for(const i of [2,1,0])key.append(div('keyline',el('i','dot '+tone[i]),['In order','Review soon','Needs attention'][i],el('strong','',counts[i])));
  const first=rows[0],next=div('pane next',el('p','kicker',first.level?'First thing to check':'Next step'));
  next.append(el('h2','',first.level?first.label+' · '+first.issues[0].reason.toLowerCase():'All recorded checks are current'),
    p(first.level?first.issues[0].action:'Keep a private copy of the inventory. Check recovery methods again within 90 days.'),
    first.level?btn('Review service →',()=>detail(first),'link'):btn('Manage my data →',files,'link'));
  $('overview').replaceChildren(div('tiles',div('pane summary',ring(counts,n),key),next));
  renderList();
}
const filters=[['All services',()=>true],['Needs attention',r=>r.level===2],['Review soon',r=>r.level===1],['Due in 30 days',r=>r.days!==null&&r.days<=30],['In order',r=>r.level===0]];
function renderList(){
  $('filters').replaceChildren(...filters.map(([name,fn],i)=>{
    const button=btn(name+'  '+state.items.filter(fn).length,()=>{active=i;renderList()},active===i?'active':'');
    button.setAttribute('aria-pressed',String(active===i));return button;
  }));
  const rows=state.items.filter(filters[active][1]).filter(r=>[r.label,r.kind,r.owner,r.signin,r.recovery].some(t=>t.toLowerCase().includes($('search').value.toLowerCase())));
  const list=$('table');list.replaceChildren();
  if(!rows.length)list.append(div('empty','No services match this view.',div('',btn('Show all services',()=>{active=0;$('search').value='';renderList()},'link'))));
  if(active===3)rows.sort((a,b)=>a.days-b.days);
  for(const r of rows){
    const b=btn('',()=>detail(r),'cols item');
    const due=r.days===null?'—':r.days===0?'Today':r.days<0?'Past date':r.days===1?'Tomorrow':fmt(r.expires);
    b.append(div('identity',symbol(r.kind),div('',el('strong','',r.label),el('small','',r.kind+' · '+r.owner))),
      el('span','',r.recovery),el('span','',due),el('span','badge '+tone[r.level],r.issues[0]?.reason||'In order'),el('span','arrow','›'));
    list.append(b);
  }
}
$('search').oninput=renderList;
const field=(text,control)=>el('label','',text,control);
function wizard(record=null,preset='Email'){
  const d=record?Object.fromEntries(fields.map(k=>[k,record[k]])):
    {id:'',kind:preset,owner:'Me',label:'',signin:'Unknown',recovery:'Unknown',depends:'',checked:'',expires:''};
  const select=(text,k,options)=>{
    const s=el('select');s.name=k;
    for(const x of options)s.append(Array.isArray(x)?new Option(x[1],x[0]):new Option(x,x));
    s.value=d[k];s.onchange=()=>{d[k]=s.value};return field(text,s);
  };
  const input=(text,k,type='date')=>{
    const i=el('input');i.type=type;i.name=k;i.autocomplete='off';i.value=d[k];i.oninput=()=>d[k]=i.value;
    if(type==='text'){i.placeholder='e.g. Family inbox';i.maxLength=48}
    if(k==='checked')i.max=state.today;
    return field(text,i);
  };
  function page(n){
    const steps=['Which service?','How would you get back in?','When should you check it?'];
    open((record?'Edit':'New service')+'  /  '+(n+1)+' of 3',steps[n]);
    if(n===0)box.append(p('Use a nickname only. Never enter an email address, password, code, API key or account number.'),
      input('Service nickname','label','text'),select('Type','kind',state.options.kind),select('Who manages it?','owner',state.options.owner));
    if(n===1)box.append(p('Choose a backup you could use if your usual device disappeared. “Unknown” is fine.'),
      select('Usual sign-in method','signin',state.options.signin),select('Backup method','recovery',state.options.recovery),
      select('Which other service do you need first?','depends',[['','None recorded'],...state.items.filter(r=>r.id!==d.id).map(r=>[r.id,r.label])]));
    if(n===2)box.append(p('Both dates are optional. Leave the first blank until you verify the backup. This app never signs you out or changes an account.'),
      input('Last successful recovery check','checked'),input('Next renewal or expiry','expires'),div('notice','Review reminders appear here after 90 days. Renewals appear 30 days ahead.'));
    const back=btn(n?'Back':'Cancel',()=>n?page(n-1):dialog.close());
    const forward=btn(n===2?'Save service':'Continue →',()=>{
      d.label=d.label.trim();
      if(!d.label||!/^[\p{L}\p{N}][\p{L}\p{N} '&()’-]{0,47}$/u.test(d.label)||/\d{5}|[A-Za-z0-9]{24}/.test(d.label)){
        page(0);$('error').textContent='Enter a short nickname without codes or special characters.';return;
      }
      if(state.items.some(r=>r.id!==d.id&&r.label.toLowerCase()===d.label.toLowerCase())){page(0);$('error').textContent='Choose a different nickname.';return}
      if(n===2&&d.checked>state.today){$('error').textContent='The last check must be today or earlier.';return}
      if(n===2)save('save',d);else page(n+1);
    },'primary');
    box.append(div('end',back,forward));box.querySelector('input,select').focus();
  }
  page(0);
}
function detail(r){
  const label=id=>state.items.find(t=>t.id===id)?.label||'None recorded';
  const info=div('detailsGrid');
  for(const [a,b] of [['Sign-in',r.signin],['Backup',r.recovery],['Last check',fmt(r.checked)],['Renewal or expiry',fmt(r.expires)],['Depends on',label(r.depends)],['Also affects',r.impact.map(label).join(', ')||'No linked services']]){
    info.append(div('',el('small','',a),el('span','',b)));
  }
  open(r.kind+'  /  '+r.owner,r.label,info);
  for(const i of r.issues)box.append(div('block',el('h3','',i.reason),p(i.action)));
  if(!r.issues.length)box.append(div('block',p('No gaps in the information recorded here. A live account check is still up to you.')));
  const remove=()=>open('Remove record',r.label,p('Remove only this local record? No provider account will change.'),div('end',btn('Keep it',()=>detail(r)),btn('Remove service',()=>save('remove',r.id),'remove')));
  box.append(div('end',btn('Remove',remove,'remove'),btn('Edit service',()=>wizard(r),'primary')));
}
$('new').onclick=()=>wizard();
function files(){
  open('Local storage','My data',p(state.demo?'The demo runs in memory. Start the app without --demo for your own private inventory.':'This inventory is stored on this device. Its database and exported JSON are not encrypted by the app. Store backups in a private, protected location.'));
  if(state.demo)return;
  if(state.items.length){
    box.append(div('end',btn('Export JSON',async()=>{
      const data=await call('export'),a=el('a');a.download='recovery-inventory-'+state.today+'.json';
      a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
    },'primary')),div('notice','Restore is available in an empty inventory. You can choose another local directory with --data-dir.'));
  }else{
    const input=el('input');input.type='file';input.accept='.json,application/json';
    input.onchange=async()=>{
      try{
        const f=input.files[0];if(!f||f.size>524288)throw Error();
        const d=JSON.parse(await f.text());
        if(d.format!=='dlmo-1'||!Array.isArray(d.items)||d.items.length>250)throw Error();
        open('Restore','Import '+d.items.length+' services?',p('Only restore a file you trust. Every entry will be checked before saving.'),div('end',btn('Cancel',files),btn('Restore inventory',()=>save('restore',d),'primary')));
      }catch{$('error').textContent='Choose a supported inventory JSON file under 512 KiB.'}
    };
    box.append(field('Restore from an export',input));
  }
}
$('file').onclick=files;
$('help').onclick=()=>open('About','How it works',
  div('block',el('h3','','Start with your email'),p('Add the services you would need after losing a device. Link each one to the account you need first.')),
  div('block',el('h3','','Check the backup'),p('A missing backup, a circular dependency, or a date that has passed needs attention. Other checks appear after 90 days and within 30 days of a renewal.')),
  div('block',el('h3','','Keep control'),p('These are self-reported reminders. No account connections, background messages or automatic changes. Keep the private browser link to yourself.')),
  div('end',btn('Got it',()=>dialog.close(),'primary')));
async function start(){
  try{state=await call('state');draw()}catch(e){$('notice').textContent='Session unavailable. Use the private link from the running app.';for(const id of ['new','file'])$(id).disabled=true}
}
start();
