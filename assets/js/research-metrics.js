(()=>{
 const reduce=window.matchMedia('(prefers-reduced-motion: reduce)');
 function paint(el,n,index){
   const str=n.toLocaleString('en-US');
   if(el.dataset.amount===str)return;
   el.dataset.amount=str;
   if(reduce.matches||!Element.prototype.animate){el.textContent=str;return}
   let i=0;
   const animations=[];
   const parts=Array.from(str,ch=>{
     if(!/\d/.test(ch))return document.createTextNode(ch);
     const col=document.createElement('span');col.className='reel';
     const last=Number(ch)||10;
     for(let j=0;j<=last;j++){
        let digit=document.createElement('span');digit.textContent=j%10;col.append(digit)
     }
     const anim=col.animate([{transform:'translateY(0)'},{transform:'translateY(-'+(last*100/(last+1))+'%)'}],{duration:680+70*i,delay:index*80+35*i++,fill:'both',easing:'cubic-bezier(.22,.62,.25,1)'});
     animations.push(anim.finished);
     return col
   });
   el.replaceChildren(...parts);
   Promise.all(animations).then(()=>{if(el.dataset.amount===str)el.textContent=str});
 }
 const row=document.querySelector('.research-stats');
 const values=[...row.querySelectorAll('.value')];
 const labels=values.map(v=>v.closest('a').title);
 const cacheKey='research-v1:'+row.dataset.feed;
 const snapshot={
   scholar:{publications:+values[0].textContent,citations:+values[1].textContent,h_index:+values[2].textContent,checked:row.dataset.scholar},
   github:{stars:+values[3].textContent,checked:row.dataset.github}
 };
 function merge(data) {
   for(const [key,fields] of [['scholar',['publications','citations','h_index']],['github',['stars']]]){
     const part=data?.[key];
     if(!part || !fields.every(f=>Number.isSafeInteger(part[f])&&part[f]>0))continue;
     if(key==='scholar'&&(part.h_index>part.publications||part.h_index**2>part.citations))continue;
     const ts=Date.parse(part.checked);
     if(!Number.isFinite(ts)||ts<Date.parse(snapshot[key].checked)||ts>Date.now()+300000)continue;
     snapshot[key]=part;
   }
 }
 function display(){
   const {scholar:s,github:g}=snapshot;
   [s.publications,s.citations,s.h_index,g.stars].forEach((n,i)=>{
     const el=values[i],a=el.closest('a');
     const date=new Date((i===3?g:s).checked).toLocaleDateString('en-GB',{dateStyle:'medium'});
     a.title=labels[i]+' · Data from '+date;
     a.setAttribute('aria-label',n.toLocaleString('en-US')+' '+a.querySelector('.caption').textContent+'. '+a.title);
     el.setAttribute('aria-hidden','true');
     paint(el,n,i);
   });
 }
 try {merge(JSON.parse(localStorage.getItem(cacheKey)))}catch{}
 display();
 let running=false,last=0;
 async function refresh(){
   if(running||document.hidden||Date.now()-last<60000)return;
   running=true;
   last=Date.now();
   try{
     const response=await fetch(row.dataset.feed,{cache:'no-cache',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(15000)});
     if(!response.ok)throw Error('No feed');
     merge(await response.json());
     display();
     try{localStorage.setItem(cacheKey,JSON.stringify(snapshot))}catch{}
     row.dataset.status='loaded';
   }catch{
     row.dataset.status='snapshot';
   }finally{running=false}
 }
 refresh();
 setInterval(refresh,15*60*1000);
 document.addEventListener('visibilitychange',refresh);
})();
