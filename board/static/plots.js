/* All geometry is computed from observed dates. A missing day ends a path. */
(() => {
  'use strict';
  const {tx}=window.BoardLocale;
  const finite=Number.isFinite;
  const dayMs=86400000;
  const compact=new Intl.NumberFormat('en-US',{notation:'compact',maximumFractionDigits:2});
  const short=d=>d.slice(5).replace('-','/');
  const svg=(tag,attrs={},text)=>{
    const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [key,value] of Object.entries(attrs))node.setAttribute(key,value);
    if(text!=null)node.textContent=text;
    return node;
  };
  function segments(points,x,y) {
    const parts=[];
    let current=[];
    points.forEach((p,i)=>{
      if(!finite(p.value)){current=[];return}
      if(!current.length)parts.push(current);
      current.push([x(i),y(p.value)]);
    });
    return parts;
  }
  // Shape-preserving Hermite tangents. Never create new peaks between observations.
  function curve(pts,straight=false){
    if(straight||pts.length<3)return 'M'+pts.join('L');
    const dy=pts.slice(1).map((p,i)=>p[1]-pts[i][1]);
    const slopes=pts.map((_,i)=>{
      const a=dy[i-1]??dy[i],b=dy[i]??a;
      return a*b>0?2*a*b/(a+b):0;
    });
    let d='M'+pts[0];
    for(let i=1;i<pts.length;i++){
      const [a,b]=pts[i-1],[x,y]=pts[i],step=(x-a)/3;
      d+=' C'+[a+step,b+slopes[i-1]/3,x-step,y-slopes[i]/3,x,y];
    }
    return d;
  }
  const maxVal=points=>Math.max(...points.map(p=>p.value).filter(finite));
  function spark(points,color,width=122,height=40,straight=false){
    const node=svg('svg',{class:'spark',viewBox:[0,0,width,height].join(' '),preserveAspectRatio:'none','aria-hidden':'true'});
    const vals=points.map(p=>p.value).filter(finite);
    if(!vals.length)return node;
    const low=Math.min(...vals),high=Math.max(...vals);
    const x=i=>points.length===1?width/2:4+(width-8)*i/(points.length-1);
    const y=v=>high===low?height/2:height-5-(height-10)*(v-low)/(high-low);
    const paths=segments(points,x,y);
    for(const pts of paths){
      const d=curve(pts,straight),[cx,cy]=pts.at(-1);
      if(!straight)node.append(svg('path',{d:d+'V'+height+'H'+pts[0][0]+'Z',fill:color,opacity:.1}));
      node.append(svg('path',{d,stroke:color,'stroke-width':straight?1.6:1.9,'stroke-linejoin':'round',fill:'none'}));
      if(pts.length===1||pts===paths.at(-1))node.append(svg('circle',{cx,cy,r:2.5,fill:color}));
    }
    return node;
  }
  function dateRange(points,start,end){
    const a=Date.parse(start),b=Date.parse(end);
    if(!finite(a)||!finite(b)||a>b||b-a>90*dayMs)return [];
    const byDay=new Map(points.map(p=>[p.day,p.value]));
    const result=[];
    for(let t=a;t<=b;t+=dayMs){
      const day=new Date(t).toISOString().slice(0,10);
      result.push({day,value:byDay.get(day)??null});
    }
    return result;
  }
  function comparison(metric,c){
    if(!metric||!c?.previous_start||!c?.start)return null;
    const now=dateRange(metric.points||[],c.start,c.end);
    const before=dateRange(metric.points||[],c.previous_start,c.previous_end);
    if(!now.length||now.length!==before.length||!finite(maxVal(now))||!finite(maxVal(before)))return null;
    return {now,before};
  }
  function scale(W,H,values,m,bars){
    let max=Math.max(...values),min=Math.min(...values);
    if(bars){min=Math.min(min,0);max=Math.max(max,0)}
    const pad=(max-min||Math.abs(max)||1)*.12;
    const bottom=min>=0?Math.max(0,min-pad):min-pad;
    const raw=(max+pad-bottom)/4;
    const magnitude=Math.pow(10,Math.floor(Math.log10(raw)));
    const step=Math.max(m.format==='number'?1:.01,Math.ceil(raw/magnitude*2)/2*magnitude);
    const low=Math.floor(bottom/step)*step;
    const count=Math.ceil((max+pad-low)/step);
    if(!finite(count)||count<1||count>10)return null;
    const axis=v=>(Math.abs(v)>1e12?v.toExponential(2):compact.format(v))+(m.format==='percent'?'%':'');
    const labels=Array.from({length:count+1},(_,j)=>axis(low+j*step));
    const L=Math.max(30,...labels.map(t=>t.length*7))+8,R=W-20,T=15,B=H-29;
    if(R<=L)return null;
    const y=v=>B-(v-low)/(count*step)*(B-T);
    return {L,R,T,B,y,labels,step,low};
  }
  function paint(plot){
    const defs=svg('defs');
    const shade=svg('linearGradient',{id:'shade',x1:'0%',y1:'0%',x2:'0%',y2:'100%'});
    shade.append(svg('stop',{offset:0,'stop-color':'var(--fill)','stop-opacity':'var(--opacity)'}),
      svg('stop',{offset:1,'stop-color':'var(--fill)','stop-opacity':.01}));
    const mesh=svg('pattern',{id:'mesh',patternUnits:'userSpaceOnUse',width:6,height:6,patternTransform:'rotate(27)'});
    mesh.append(svg('path',{d:'M1 0V6',stroke:'var(--trace)','stroke-width':1,opacity:.21}));
    defs.append(shade,mesh);
    plot.append(defs);
  }
  function axisLabels(plot,frame){
    const {L,R,y,labels,step,low,x,points,H}=frame;
    labels.forEach((label,i)=>{
      const yy=y(low+i*step);
      plot.append(svg('line',{x1:L-1,y1:yy,x2:R,y2:yy,class:'gridline'}),
        svg('text',{x:L-10,y:yy+4,'text-anchor':'end'},label));
    });
    const total=Math.min(points.length,Math.max(2,Math.floor((R-L)/68)+1));
    const stride=Math.ceil((points.length-1)/Math.max(total-1,1))||1;
    for(let i=0;i<points.length;i++){
      if(i!==points.length-1&&(i%stride||x(points.length-1)-x(i)<48))continue;
      plot.append(svg('text',{x:x(i),y:H-5,'text-anchor':'middle'},short(points[i].day)));
    }
  }
  function drawSeries(node,frame,points,old=false){
    const {x,y,B,view}=frame;
    const paths=segments(points,x,y);
    const straight=view==='signal';
    const color=old?'var(--reference)':'var(--trace)';
    for(const pts of paths){
      const d=curve(pts,straight);
      if(!old&&pts.length>1){
        const area=d+'V'+B+'H'+pts[0][0]+'Z';
        if(view!=='journal')node.append(svg('path',{d:area,fill:'url(#shade)'}));
        else node.append(svg('path',{d:area,fill:'url(#mesh)'}));
      }
      node.append(svg('path',{d,stroke:color,class:old?'previous-line':'series-now',fill:'none'}));
      const [cx,cy]=pts.at(-1);
      if(pts===paths.at(-1)||pts.length===1){
        if(pts===paths.at(-1)&&!old)node.append(svg('circle',{cx,cy,r:8,fill:color,opacity:.18}));
        node.append(svg('circle',{cx,cy,r:old?2.6:4.2,fill:color,stroke:'var(--chart-base)','stroke-width':1.5}));
      }
    }
  }
  function columns(plot,frame){
    const {y,x,points,L,R}=frame;
    const width=Math.min(47,(R-L)/points.length*.64);
    const peak=maxVal(points);
    for(const [i,p] of points.entries()){
      if(!finite(p.value))continue;
      const baseline=y(0),top=y(p.value);
      const h=Math.max(1,Math.abs(top-baseline));
      const bar=svg('rect',{class:'daily-bar',x:x(i)-width/2,y:Math.min(top,baseline),width,height:h,rx:Math.min(width/3,5,h/2),fill:'var(--trace)',opacity:p.value===peak?1:.6});
      plot.append(bar);
    }
  }
  function interactions(plot,frame,format){
    const {T,B,W,points,x,y,previous}=frame;
    const group=svg('g',{'pointer-events':'none'});
    plot.append(group);
    let index=points.length-1;
    function point(next){
      index=Math.max(0,Math.min(points.length-1,next));
      const p=points[index],cx=x(index),cy=finite(p.value)?y(p.value):T;
      group.replaceChildren(svg('line',{x1:cx,y1:T,x2:cx,y2:B,class:'guide'}));
      for(const item of [p,previous?.[index]]){
        if(finite(item?.value))group.append(svg('circle',{cx,cy:y(item.value),r:5,fill:item===p?'var(--trace)':'var(--reference)',stroke:'var(--chart-base)','stroke-width':2}));
      }
      const lines=previous?[p,previous[index]].map((r,i)=>(i?tx('前期 '):tx('本期 '))+short(r.day)+'   '+format(r.value)):[p.day,format(p.value)];
      const width=Math.min(W,Math.max(130,...lines.map(l=>l.length*8+42)));
      const left=Math.max(0,Math.min(W-width,cx-width/2));
      const top=cy>T+68?cy-65:cy+14;
      const tip=svg('text',{x:left+13,y:top+21,class:'tip-text'});
      lines.forEach((line,i)=>tip.append(svg('tspan',{x:left+13,dy:i?21:0,'font-weight':i?600:450},line)));
      group.append(svg('rect',{x:left,y:top,width,height:54,rx:9,class:'tip'}),tip);
      plot.setAttribute('aria-valuetext',lines.join('，'));
      plot.setAttribute('aria-valuenow',index+1);
    }
    const first=x(0),span=x(points.length-1)-first;
    plot.onpointermove=plot.onpointerdown=e=>point(span?Math.round((e.clientX-plot.getBoundingClientRect().left-first)/span*(points.length-1)):0);
    plot.onfocus=()=>point(index);
    plot.addEventListener('inspectday',e=>point(e.detail));
    plot.onpointerleave=plot.onpointercancel=plot.onblur=()=>group.replaceChildren();
    plot.onkeydown=e=>{
      if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();point(index+(e.key==='ArrowRight'?1:-1))}
    };
  }
  function draw(panel,options){
    const {points,previous,metric,mode,format}=options;
    // A4 uses a consistent chart area even when printing from a narrow screen.
    const W=options.printing?418:panel.clientWidth,H=options.printing?216:panel.clientHeight;
    const values=points.concat(previous||[]).map(p=>p.value).filter(finite);
    if(!values.length||W<120||H<85)return false;
    const bars=mode==='bar';
    const basis=scale(W,H,values,metric,bars);
    if(!basis)return false;
    const {L,R}=basis;
    const n=points.length;
    const x=i=>n===1?(L+R)/2:L+(i+(bars ? .5 : 0))*(R-L)/(bars?n:n-1);
    const frame={...basis,x,points,previous,W,H,view:document.body.dataset.view};
    const plot=svg('svg',{viewBox:[0,0,W,H].join(' '),class:'plot',tabindex:0,role:'slider',
      'aria-valuemin':1,'aria-valuemax':n,'aria-valuenow':n,'aria-valuetext':format(points.at(-1).value),
      'aria-label':metric.label+tx('，使用左右方向鍵檢視每日數值。')});
    paint(plot);
    axisLabels(plot,frame);
    if(previous)drawSeries(plot,frame,previous,true);
    if(bars)columns(plot,frame);
    else drawSeries(plot,frame,points);
    interactions(plot,frame,format);
    panel.append(plot);
    return true;
  }
  window.DashboardPlots={svg,short,spark,comparison,draw,curve,segments};
})();
