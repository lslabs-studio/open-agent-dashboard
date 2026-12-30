// The spreadsheet reader and the comparison of the skill (oadlib/sheets.py, oadlib/figures.py), for the browser.
// WORDS comes from sheets.py at build time. tests/test_try.py checks that both give the same answers.
const rx=p=>new RegExp(p.replaceAll('\\w','[\\p{L}\\p{N}_]'),'iu'); // Python's \w knows every alphabet.
const iso=d=>d.toISOString().slice(0,10);
const at=(y,m,d)=>{const t=new Date(Date.UTC(y,m-1,d));return t.getUTCFullYear()===y&&t.getUTCMonth()===m-1&&t.getUTCDate()===d?iso(t):null};
const shift=(day,n)=>iso(new Date(Date.parse(day+'T00:00:00Z')+n*864e5));

function table(text){
  text=text.replace(/^\ufeff/,'');
  const head=text.split(/\r?\n/).slice(0,5).join('\n'),count=c=>head.split(c).length;
  const lines=head.split('\n').filter(Boolean).slice(-3),mark=lines.every(l=>l.includes('\t'))?'\t':['\t',',',';'].reduce((a,b)=>count(b)>count(a)?b:a);
  const rows=[];let row=[],cell='',quoted=false;
  for(let i=0;i<text.length;i++){
    const c=text[i];
    if(quoted){if(c==='"'){if(text[i+1]==='"'){cell+='"';i++}else quoted=false}else cell+=c}
    else if(c==='"'&&!cell)quoted=true;
    else if(c===mark){row.push(cell);cell=''}
    else if(c==='\n'||c==='\r'){if(c==='\r'&&text[i+1]==='\n')i++;row.push(cell);rows.push(row);row=[];cell=''}
    else cell+=c;
  }
  if(cell||row.length){row.push(cell);rows.push(row)}
  return rows
}

const SIGN=WORDS.sign,TAIL=WORDS.tail,LARGE={K:1e3,M:1e6,萬:1e4,万:1e4};
// Arabic, Persian, Hindi, Thai and full-width digits.
const western=text=>text.replace(/\p{Nd}/gu,c=>{const n=c.codePointAt(0),zero=WORDS.zeros.find(z=>n>=z&&n<z+10);return zero?String(n-zero):c}).replaceAll('\u066b','.').replaceAll('\u066c',',').replace(/[\u200e\u200f\u061c]/g,'');
// The number in a cell without its currency or unit, and whether brackets made it negative.
function digits(text){
  let bare=western(text).replaceAll('\u2212','-').replace(/[\s\u00a0]|(?<=\d)['\u2019](?=\d{3})/g,'');
  const negative=/^\(.+\)$/.test(bare);
  bare=bare.replace(/^[()]+|[()]+$/g,'').replace(new RegExp(`^([-+]?)(?:${SIGN})\\.?(?=[-\\d])`,'iu'),'$1');
  return[bare.replace(new RegExp(`(?<=\\d)(?:${SIGN}|${TAIL}|[A-Z]{3}|[元%])\\.?$`,'iu'),'').replace(/^\++/,''),negative]
}
// Whether 1.150 in this column is one thousand one hundred and fifty. And whether that is certain.
function dots(cells,title){
  const bare=cells.map(c=>digits(c)[0]).filter(b=>b.includes('.')),grouped=bare.filter(b=>/^-?[1-9]\d{0,2}(?:\.\d{3})+$/.test(b));
  if(bare.some(b=>/^(?:-?\d{1,3}(?:\.\d{3})+,\d+|-?\d{1,3}(?:\.\d{3}){2,})$/.test(b))&&bare.every(b=>grouped.includes(b)||b.includes(',')))return'certain';
  return grouped.length>=3&&grouped.length===bare.length&&!rx(WORDS.not_added).test(title)?'likely':''
}
function amount(text){
  let[bare,negative]=digits(text);
  const times=LARGE[bare.slice(-1)]||1;if(times>1)bare=bare.slice(0,-1);
  if(/^(?:-?\d{1,3}(?:\.\d{3})+,\d+|-?\d+,\d{1,2}|-?0,\d+)$/.test(bare))bare=bare.replaceAll('.','').replace(',','.');
  else if(/^-?\d{1,3}(?:,\d{2,3})*,\d{3}(?:\.\d+)?$/.test(bare))bare=bare.replaceAll(',','');
  return/^-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(bare)?+(Number(bare)*times*(negative?-1:1)).toFixed(times>1?6:12):null
}

function cellUnit(cells,head=''){
  const count={};
  for(const cell of cells){
    const bare=cell.replace(/[\s\u00a0()+\u2212-]/g,'').toUpperCase(),sign=(bare.match(new RegExp(`^(?:${SIGN})`,'iu'))||bare.match(new RegExp(`(?<=[\\d.,])(?:${SIGN}|%|${TAIL})$`,'iu'))||[''])[0];
    count[sign]=(count[sign]||0)+1
  }
  const best=Object.keys(count).sort((a,b)=>count[b]-count[a])[0];
  if(!best||count[best]<=.6*cells.length)return'';
  if('¥￥'.includes(best)&&(rx(WORDS.mainland).test(head)||cells.some(c=>/\.\d/.test(c))))return'currency:CNY';
  return WORDS.signs[best]?'currency:'+WORDS.signs[best]:best.toLowerCase()
}

const plainer=text=>text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,''); // 'Déc' -> 'dec'
const MONTHS=WORDS.months.map(n=>plainer(n).split(' '));
const monthOf=word=>{word=plainer(word.replace(/\.+$/,''));const found=word.length<3?[]:MONTHS.flatMap((names,i)=>names.some(n=>n.startsWith(word))?[i+1]:[]);return found.length===1?found[0]:0};
const LETTERS='\\p{L}[^\\d\\s,/()-]{1,14}';
// [year, a, b, sure]. The year is null when it is not written. Not sure: only the whole column can tell day from month.
function parts(text){
  text=western(text).trim().replace(/(?:T|\s*(?:上午|下午|午前|午後|오전|오후)\s*|[\s,]+(?:à |a las |um |в )?)\d{1,2}[:時时시]\d{0,2}.*$/,'').replace(/[, ]+$/,'').replace(/\s*[(（]?(?:(?:週|周|星期|禮拜)[一二三四五六日天]|[日月火水木金土월화수목금토일]曜日|[월화수목금토일]요일)[)）]?$|\s*[(（][日月火水木金土一二三四五六天월화수목금토일][)）]$/,'')
    .replace(/^(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?,?\s+|\s*[(（]?(?<![a-z])(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?[)）]?$/i,'').replace(/(\d)(?:st|nd|rd|th)(?![a-z])/gi,'$1');
  let m=text.match(/^(\d{4})-?\s?W(\d{1,2})$/i);
  if(m){const first=at(+m[1],1,4),monday=shift(first,-(new Date(first).getUTCDay()+6)%7+7*(m[2]-1));return[...monday.split('-').map(Number),true]}
  for(const shape of[/^(\d{1,2}\/\d{1,2})-\d{1,2}\/\d{1,2}$/,/^([A-Za-z]{3,9}\.? \d{1,2})\s?[-–]\s?\d{1,2}$/,/^(.+?)\s*(?:[–—~〜～至]|\s-\s|\sto\s)\s*.+$/]){const range=text.match(shape),start=range&&plain(range[1]);if(start)return start}
  return plain(text)||plain(text.replace(new RegExp(`^(?:${WORDS.weekdays})\\p{L}*\\.?,?\\s+|\\s*[(（](?:${WORDS.weekdays})\\p{L}*\\.?[)）]$`,'iu'),''))
}

function plain(text){
  let m;
  const year=y=>y==null?null:+y<100?+y+2000:+y>2443&&+y<2700?+y-543:+y; // Thailand writes 2569 for 2026.
  if(m=text.match(/^(民國|民国|令和|R)?\s*(\d{1,4}|元)\s*[-/.年년]\s*(\d{1,2})\s*[-/.月월]\s*(\d{1,2})\s*[日일.]?$/)){
    const y=m[2]==='元'?1:+m[2]; // Taiwan counts from 1912, Japan's Reiwa from 2019.
    if(m[1]||y>100&&y<200||y>999)return[year(y+(m[1]==='令和'||m[1]==='R'?2018:m[1]||y<200?1911:0)),+m[3],+m[4],true]
  }
  if(m=text.match(/^(\d{4})(\d{2})(\d{2})$/))return[+m[1],+m[2],+m[3],true];
  if(m=text.match(/^(\d{1,2})([-/.]\s?)(\d{1,2})[-/.]\s?(\d{4}|\d{2})\.?$/))return m[2][0]==='.'&&+m[3]<=12?[year(m[4]),+m[3],+m[1],true]:[year(m[4]),+m[1],+m[3],false]; // 03.04.2026 is only ever written day first.
  if(m=text.match(/^(\d{1,2})\s+(?:thg|tháng)\s+(\d{1,2})(?:,?\s+(?:năm\s+)?(\d{4}))?$/i))return[year(m[3]),+m[2],+m[1],true];
  if(m=text.match(new RegExp(`^(?:${LETTERS},?\\s+)?(\\d{1,2})(?:er|[.ºª°])?[-\\s]*(?:de\\s+)?(${LETTERS})(?:[-,\\s]+(?:del?\\s+)?(\\d{4}|\\d{2}))?(?:\\s*[гр]\\.?)?$`,'u')))return monthOf(m[2])?[year(m[3]),monthOf(m[2]),+m[1],true]:null;
  if(m=text.match(new RegExp(`^(?:${LETTERS},?\\s+)?(${LETTERS})\\s+(\\d{1,2})(?:,?\\s+(\\d{4}))?$`,'u')))return monthOf(m[1])?[year(m[3]),monthOf(m[1]),+m[2],true]:null;
  if(m=text.match(/^(\d{1,2})\/(\d{1,2})$/))return[null,+m[1],+m[2],false];
  if(m=text.match(/^(\d{1,2})\s*[月월]\s*(\d{1,2})\s*[日일]?$/))return[null,+m[1],+m[2],true];
  return null
}

function kindOf(title,series){
  const values=Object.keys(series).sort().map(d=>series[d]),steps=values.slice(1).map((v,i)=>v-values[i]);
  const middle=v=>[...v].sort((a,b)=>a-b)[Math.floor(v.length/2)],small=part=>steps.length>0&&middle(steps.map(Math.abs))<=part*Math.abs(middle(values));
  if(rx(WORDS.level).test(title))return'level';
  if(rx(WORDS.not_added).test(title))return'avg';
  if(rx(WORDS.crowd).test(title)&&!rx(WORDS.fresh).test(title))return small(.01)||small(.1)&&Math.max(steps.filter(s=>s>=0).length,steps.filter(s=>s<=0).length)>=.75*steps.length?'level':'sum';
  return!rx(WORDS.fresh).test(title)&&values.length>=8&&Math.min(...steps)>=0&&steps.filter(s=>s>0).length>=.5*steps.length&&small(.05)?'level':'sum'
}

const findHeader=rows=>rows.slice(0,15).findIndex((r,i)=>r.filter(Boolean).length>=2&&rows.slice(i+1,i+6).some(x=>x.some(parts))&&!r.some(parts));
// Which rows count: merged date cells, a second table underneath, failed payments, total rows.
function usable(rows,head,when,wanted,days,notes){
  days=[...days];const same=r=>r[when]!==''&&r[when].toLowerCase()===head[when].toLowerCase(),total=rx(WORDS.total);
  const counted=rows.map(r=>wanted.some(i=>amount(r[i])!==null)),blank=rows.map((_,n)=>n).filter(n=>counted[n]&&!rows[n][when]&&!rows[n].some(c=>total.test(c)));
  const status=head.findIndex(t=>rx(WORDS.status).test(t));
  if(blank.length>=.2*counted.filter(Boolean).length)for(const n of blank)days[n]=n?days[n-1]:null;
  else if(blank.length)notes.push(['undated',blank.length]);
  const kept=new Set(),nothing=new Set();let block=new Set(),skipping=false,again=0,failed=0;
  rows.forEach((r,n)=>{
    if(same(r)){
      let end=rows.findIndex((x,m)=>m>n&&same(x));if(end<0)end=rows.length;
      for(const d of block)kept.add(d);
      block=new Set();skipping=days.slice(n+1,end).some(d=>d&&kept.has(d));again+=skipping;
    }
    if(skipping)days[n]=null;
    else if(status>=0&&days[n]&&rx(WORDS.failed).test(r[status])){nothing.add(days[n]);days[n]=null;failed++}
    else if(days[n])block.add(days[n]);
  });
  if(again)notes.push(['tables']);
  if(failed)notes.push(['failed',failed]);
  return{days,nothing}
}

// Throws {code} so that the page can explain it in the reader's language.
function read(rows,today,order){
  const stop=(code,detail)=>{throw Object.assign(new Error(code),{code,detail})};
  rows=rows.map(r=>r.map(c=>c.trim())).filter(r=>r.some(Boolean));
  let top=findHeader(rows);
  if(top<0&&rows.slice(0,15).some(r=>r.filter(parts).length>=3)){ // Dates across the top.
    rows=Array.from({length:Math.max(...rows.map(r=>r.length))},(_,i)=>rows.map(r=>r[i]||''));rows[0][0]=rows[0][0]||'Date';top=findHeader(rows);
  }
  if(top<0)stop(rows.some(r=>r.some(parts))?'header':'date');
  let head=rows[top].map((c,i)=>c||`column ${i+1}`);const above=top?rows[top-1].filter(Boolean):[],notes=[];
  if(above.length===1&&rows[top].filter(Boolean).length===2)head=head.map(c=>['primary','value','數值','数值'].includes(c.toLowerCase())?above[0]:c);
  const body=rows.slice(top+1).map(r=>head.map((_,i)=>r[i]||''));
  head.forEach((t,i)=>{
    const how=dots(body.map(r=>r[i]).filter(c=>c&&!parts(c)),t);
    if(how)for(const r of body)r[i]=r[i].replace(/(?<=\d)\.(?=\d{3}(?!\d))/g,'');
    if(how==='likely')notes.push(['dots',t])
  });
  const share=(i,test)=>{const full=body.map(r=>r[i]).filter(Boolean);return full.length?full.filter(test).length/full.length:0};
  const dated=head.map((_,i)=>i).filter(i=>share(i,c=>parts(c)!==null)>.6);
  if(!dated.length)stop('date');
  const when=dated.find(i=>rx(WORDS.date).test(head[i]))??dated[0];
  if(rx(WORDS.items).test(head[when]))stop('items');
  const wanted=head.map((_,i)=>i).filter(i=>!dated.includes(i)&&!rx(WORDS.names).test(head[i])&&share(i,c=>amount(c)!==null)>.6).slice(0,12);
  if(!wanted.length)stop('number');
  const all=body.map(r=>parts(r[when])),unsure=all.filter(p=>p&&!p[3]);
  if(unsure.length&&!order){
    const day=unsure.some(p=>p[1]>12),month=unsure.some(p=>p[2]>12);
    if(day===month)stop('order',body[all.findIndex(p=>p&&!p[3])][when]);
    order=day?'dmy':'mdy';
  }
  const guessed=[];
  let days=all.map(p=>{
    if(!p)return null;
    const[m,d]=p[3]||order!=='dmy'?[p[1],p[2]]:[p[2],p[1]];
    if(p[0]!=null)return at(p[0],m,d);
    const year=+today.slice(0,4);let day=at(year,m,d);if(day&&day>today)day=at(year-1,m,d); // "12/28" is the most recent 28 December.
    if(day&&guessed.at(-1)!==day)guessed.push(day);
    return day
  });
  if(new Set(guessed).size>300&&guessed.length>new Set(guessed).size)stop('year');
  head.forEach((t,i)=>{if(i!==when&&!dated.includes(i)&&!wanted.includes(i)&&!rx(WORDS.names).test(t)&&share(i,c=>/^[^\p{L}\p{N}_\s#]{0,4}\d[\d.,\s]*[^\d]{0,8}$/u.test(c))>.6)notes.push(['column',t])});
  const total=rx(WORDS.total),skipped=body.filter((r,n)=>!days[n]&&r[when]&&r[when].toLowerCase()!==head[when].toLowerCase()&&wanted.some(i=>amount(r[i])!==null)&&!r.some(c=>total.test(c))).length;
  if(skipped)notes.push(['undated',skipped]);
  let nothing;({days,nothing}=usable(body,head,when,wanted,days,notes));
  const used=days.filter(Boolean),items=used.length>=1.3*new Set(used).size&&head.some(t=>rx(WORDS.item).test(t));
  const fields=wanted.map(i=>{
    const title=head[i];
    const buckets=new Map();
    body.forEach((r,n)=>{const v=r[i]?amount(r[i]):null;if(days[n]&&v!==null&&days[n]<=today)buckets.set(days[n],[...(buckets.get(days[n])||[]),v])});
    const cells=body.map(r=>r[i]).filter(Boolean),unit=cellUnit(cells.filter(c=>amount(c)!==null),head.join(' '));
    let kind=unit==='%'?'avg':kindOf(title,Object.fromEntries([...buckets].map(([d,v])=>[d,v.at(-1)])));
    if(kind==='avg'&&items&&rx(WORDS.price).test(title)&&!/unit|each/i.test(title))kind='sum';
    const field={sparse:kind==='sum'&&(items||rx(WORDS.less).test(title)),label:title,kind,unit,good:rx(WORDS.less).test(title)?'down':rx(WORDS.more).test(title)?'up':'none',lost:cells.filter(c=>amount(c)===null&&/\d/.test(c)).length};
    const inside=title.match(/^(.+?)\s*[(（\[]\s*([^()（）[\]]{1,8})\s*[)）\]]$/);
    if(inside){const code=WORDS.codes[inside[2].toLowerCase()];field.label=inside[1];field.unit=code?'currency:'+code:inside[2]}
    if(field.good==='down'&&[...buckets.values()].flat().every(v=>v<=0))for(const[d,v]of buckets)buckets.set(d,v.map(x=>x?-x:0)); // Refunds written as -12.50.
    const sum=v=>v.reduce((a,b)=>a+b,0);
    field.series=Object.fromEntries([...buckets].map(([d,v])=>[d,+(kind==='sum'?sum(v):kind==='level'?v.at(-1):sum(v)/v.length).toFixed(6)]));
    if(kind==='sum')for(const d of nothing)if(d<=today)field.series[d]??=0; // Only failed payments: earned nothing, not missing.
    return field
  }).filter(f=>Object.keys(f.series).length);
  return Object.assign(fields,{notes})
}

function rhythm(days){
  const dates=days.slice(-13).map(d=>Date.parse(d)/864e5),gaps=dates.slice(1).map((d,i)=>d-dates[i]).sort((a,b)=>a-b);
  if(gaps.length<2)return 1;
  const middle=gaps[Math.floor(gaps.length/2)];
  return middle>=5&&gaps.filter(g=>g>=.6*middle&&g<=1.5*middle).length>=.7*gaps.length?middle:1
}

function changed(out){
  if(out.previous===0){out.why=out.value?'zero':null;out.change=out.value?null:0}
  else out.change=Math.round(1000*(out.value-out.previous)/Math.abs(out.previous))/10;
  out.value=+out.value.toFixed(4);out.previous=+out.previous.toFixed(4);
  return out
}

function compare(series,kind,today,size=7,sparse=false){
  const out={value:null,previous:null,change:null,basis:kind,why:null,end:null,days:0,before:null,gap:1,today:kind==='sum'?series[today]??null:null,stale:false};
  const known=Object.keys(series).filter(d=>d<=today).sort(),gap=out.gap=rhythm(known),age=d=>(Date.parse(today)-Date.parse(d))/864e5;
  if(gap>1&&size<1.5*gap){
    const[before,end]=known.slice(-2);
    return changed(Object.assign(out,{value:series[end],previous:series[before],end,before,days:1,basis:'entry',today:null,stale:age(end)>1.5*gap+4}))
  }
  const done=Object.fromEntries(Object.entries(series).filter(([d])=>kind==='level'||d<today)),days=Object.keys(done).sort();
  if(!days.length){
    const last=Object.keys(series).sort().at(-1);
    return Object.assign(out,last?{value:series[last],end:last,days:1,why:'new',today:null,basis:kind==='sum'?'today':kind}:{why:'empty'})
  }
  const end=out.end=days.at(-1);out.stale=age(end)>4+(gap>1?1.5*gap:0);
  if(kind==='level'){
    out.value=done[end];out.days=1;
    const before=[0,1,2,3].map(i=>shift(end,-size-i)).find(d=>d in done);
    if(!before){out.why='new';return out}
    out.before=before;
    out.previous=done[before];
  }else{
    const window=from=>Array.from({length:size},(_,i)=>shift(from,-i)).filter(d=>d in done).map(d=>done[d]);
    const now=window(end),then=window(shift(end,-size)),sum=v=>v.reduce((a,b)=>a+b,0),mean=v=>sum(v)/v.length;
    const enough=Math.min(now.length,then.length)*2*gap>=size;out.days=now.length;
    if(sparse&&kind==='sum'&&then.length&&days[0]<=shift(end,1-2*size))return changed(Object.assign(out,{value:sum(now),previous:sum(then),days:size}));
    if(kind==='sum'){
      out.value=sum(now);
      if(enough&&now.length===then.length)out.previous=sum(then);
      else if(enough)Object.assign(out,{basis:'perday',before:then.length,value:mean(now),previous:mean(then)});
    }else{out.value=mean(now);out.previous=enough?mean(then):null}
    if(!enough){out.why=days[0]>shift(end,1-2*size)?'new':'gap';return out}
  }
  return changed(out)
}

// The first sheet of an .xlsx, which is a zip of XML.
async function excel(buffer){
  const view=new DataView(buffer),bytes=new Uint8Array(buffer),files={};
  let tail=bytes.length-22;while(tail>=0&&view.getUint32(tail,true)!==0x06054b50)tail--;
  if(tail<0)throw Error('zip');
  let p=view.getUint32(tail+16,true);
  for(let i=0;i<view.getUint16(tail+10,true);i++){
    const name=new TextDecoder().decode(bytes.subarray(p+46,p+46+view.getUint16(p+28,true)));
    files[name]={how:view.getUint16(p+10,true),size:view.getUint32(p+20,true),at:view.getUint32(p+42,true)};
    p+=46+view.getUint16(p+28,true)+view.getUint16(p+30,true)+view.getUint16(p+32,true);
  }
  const open=async name=>{
    const f=files[name];if(!f)return null;
    const from=f.at+30+view.getUint16(f.at+26,true)+view.getUint16(f.at+28,true),raw=bytes.subarray(from,from+f.size);
    const text=f.how?await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text():new TextDecoder().decode(raw);
    return new DOMParser().parseFromString(text,'application/xml')
  };
  const tags=(node,name)=>node?[...node.getElementsByTagNameNS('*',name)]:[],inner=node=>tags(node,'t').map(t=>t.textContent).join('');
  const shared=tags(await open('xl/sharedStrings.xml'),'si').map(inner),styles=await open('xl/styles.xml');
  const custom=Object.fromEntries(tags(styles,'numFmt').map(f=>[f.getAttribute('numFmtId'),f.getAttribute('formatCode')]));
  const dated=tags(tags(styles,'cellXfs')[0],'xf').map(x=>{const id=x.getAttribute('numFmtId')||'0';return+id>=14&&+id<=22||/[ymd]/i.test((custom[id]||'').replace(/"[^"]*"|\[[^\]]*\]|\\./g,''))});
  const first=Object.keys(files).filter(n=>/^xl\/worksheets\/sheet\d+\.xml$/.test(n)).sort((a,b)=>a.match(/\d+/)[0]-b.match(/\d+/)[0])[0];
  return tags(await open(first),'row').map(row=>{
    const line=[];
    for(const c of tags(row,'c')){
      let column=0;for(const l of(c.getAttribute('r')||'A').match(/^[A-Z]+/)[0])column=column*26+l.charCodeAt(0)-64;
      const v=tags(c,'v')[0]?.textContent,kind=c.getAttribute('t');
      line[column-1]=kind==='inlineStr'?inner(c):v==null||kind==='e'?'':kind==='s'?shared[+v]:dated[+c.getAttribute('s')]&&c.hasAttribute('s')&&(!kind||kind==='n')?iso(new Date(Date.UTC(1899,11,30)+Math.floor(+v)*864e5)):v;
    }
    return Array.from(line,x=>x||'')
  })
}

const FIRST=/^(?:grand total|total$|total (?:sales|price|revenue)|net|revenue|sales|營業額|营业额|營收|营收|業績|业绩|總計|总计|合計|合计|売上)/i,LAST=/shipping|tax|discount|subtotal|fee|運費|运费|稅|税|折扣|送料/i;
const rank=f=>LAST.test(f.label)?2:FIRST.test(f.label)?0:1;
function cards(fields,today,name){ // What matters most first. A column of zeros says nothing.
  const some=fields.filter(f=>Object.values(f.series).some(Boolean));
  if(some.length>6)fields.notes?.push(['more',some.length-6]);
  return(some.length?some:fields).sort((a,b)=>rank(a)-rank(b)).slice(0,6).map((f,i)=>({...compare(f.series,f.kind,today,7,f.sparse),name:f.label,source:name,about:'',kind:f.kind,good:f.good,unit:f.unit,
    points:Object.entries(f.series).sort().slice(-90),id:'sheet.c'+(i+1),at:null,error:null,provider:'csv',shared_name:false,limit:null,alert:false}))
}
