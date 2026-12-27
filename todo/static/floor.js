/* Hi 自习室 · Interactive architectural plan. All coordinates are in viewBox units. */
(() => {
  'use strict';
  const W = 920, H = 696;
  const swatches = {
    available: ['可用', '#6b9872', '#badabc', '#8bbb93', '#789f7d'],
    occupied: ['使用中', '#8a6dc0', '#d9c6fe', '#b69aeb', '#9476cf'],
    reserved: ['已预约', '#ba8d44', '#ffdfa0', '#f1c46c', '#d7a753'],
    cleaning: ['清洁中', '#688fc3', '#d2e5ff', '#91b4ee', '#799de1'],
    disabled: ['不可用', '#8d8d87', '#d7d8d2', '#b6b7b0', '#979890']
  };
  const repeat = (n, fn) => Array.from({length:n}, (_,i) => fn(i)).join('');
  const ref = id => `url(#hf-${id})`;
  const rect = (x,y,w,h,fill,r=0,attr='') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" ${attr}/>`;
  const path = (d,fill,attr='') => `<path d="${d}" fill="${fill}" ${attr}/>`;
  const stroke = (d,color,width=1,opacity=1) => path(d,'none',`stroke="${color}" stroke-width="${width}" opacity="${opacity}"`);
  const circ = (x,y,r,color,attr='') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${color}" ${attr}/>`;
  const place = (id,x,y,scale=1,roll=0) => `<use href="#hf-${id}" transform="translate(${x} ${y}) rotate(${roll}) scale(${scale})"/>`;
  const gradient = (id,stops,opts='') => `<linearGradient id="hf-${id}" ${opts}>${stops.map((s,i)=>`<stop offset="${i/(stops.length-1)}" stop-color="${s}"/>`).join('')}</linearGradient>`;
  const down='x2="0" y2="1"';
  const label = (x,y,value) => `<text class="hf-label" x="${x}" y="${y}">${value}</text>`;
  const wideShade='filter="url(#hf-shadow)"';
  const nearShade='filter="url(#hf-shadow2)"';
  let serial = 0;
  // Stable grain makes the wooden floor stationary as the booking status changes.
  function wood() {
    let seed = 74;
    const rand = n => (seed = seed*16807 % 2147483647) % n;
    const tones=['#e0d2c0','#e3d4c3','#e6dacb','#e9ddce','#e6d8c9','#e9decd'];
    const planks=repeat(10, i=>{
      const x=-rand(139);
      return repeat(4,j=>{
        const px=x+152*j, py=i*19;
        return rect(px,py,152,19,tones[rand(tones.length)],0,'stroke="#ab8969" stroke-width=".68" stroke-opacity=".36"')+
          stroke(`M${px} ${py+1}h150`,'#fff',1,.38)+
          repeat(7,()=>stroke(`M${px+rand(41)} ${py+2+rand(15)} q 35 ${rand(4)-2} 65 0 t 45 0`,rand(3)?'#a27547':'#fff',.43+rand(7)/12,.09));
      });
    });
    return `<pattern id="hf-wood" width="456" height="190" patternUnits="userSpaceOnUse">${planks}</pattern>
      <pattern id="hf-veneer" width="180" height="57" patternUnits="userSpaceOnUse">
       ${repeat(30,i=>stroke(`M-2 ${i*2} q 45 ${rand(8)-4} 90 0 t 94 0`,i%3?'#e2ae75':'#fff',.55+(i%3)*.23,.21))}
      </pattern>`;
  }
  function foliage(){
    return `<g id="hf-plant">
      ${circ(2,7,24,'#52381d','opacity=".43" '+wideShade)}
      ${circ(0,0,22,'#a08666')+circ(0,0,20,'#e2ceb0')+circ(0,0,17,'#4e5133')}
      ${repeat(20,i=>{
        const u=i%3, outer=i<12, s=(outer ? .88 : .53)+(i%4)*.058;
        const a=['#476a42','#5c7438','#758542'][u], b=['#8eab74','#9bbc75','#c1c77e'][u];
        return `<g transform="rotate(${(outer ? 30*i : 45*i+11)+(i%4)*3-7}) scale(${s})">
          <path d="M0 3 Q -17 -17 -1 -35 Q 12 -26 7 -13 Q 5 -4 0 3" fill="#3f4124" transform="translate(2 2)" opacity=".37"/>
          <path d="M0 3 Q -17 -17 -1 -35 Q 12 -26 7 -13 Q 5 -4 0 3" fill="${a}" stroke="#3f5034" stroke-width=".85"/>
          <path d="M0 3 Q-4 -14 -1 -35 Q11 -26 7 -13 Q5 -4 0 3" fill="${b}" opacity="${outer ? .82 : 1}"/>
          <path d="M 0 3 Q-4 -15 -1 -34 M-2 -15L4 -23 M-2 -20L-7 -25 M-2 -10L4 -17" fill="none" stroke="#d7dfa6" stroke-width=".85" opacity=".65"/>
        </g>`;
      })}
      ${circ(0,0,3,'#b7ce84')}
    </g>`;
  }
  function symbols(){
    return `<defs>
      <filter id="hf-shadow" x="-100%" y="-100%" width="300%" height="300%">
        <feGaussianBlur stdDeviation="7"/>
      </filter>
      <filter id="hf-shadow2" x="-60%" y="-60%" width="220%" height="220%">
        <feGaussianBlur stdDeviation="2.1"/>
      </filter>
      <radialGradient id="hf-shading"><stop offset=".62" stop-color="#7f6138" stop-opacity="0"/><stop offset="1" stop-color="#655039" stop-opacity=".18"/></radialGradient>
      <linearGradient id="hf-light" x2=".18" y2="1"><stop stop-color="#fffcdf" stop-opacity=".52"/><stop offset="1" stop-color="#fffce6" stop-opacity="0"/></linearGradient>
      <radialGradient id="hf-leather" cx=".52" cy=".5" r=".65">
        <stop offset="0" stop-color="#fff" stop-opacity=".06"/>
        <stop offset=".55" stop-color="#fff" stop-opacity=".12"/>
        <stop offset="1" stop-color="#222" stop-opacity=".14"/>
      </radialGradient>
      ${wood()}
      ${gradient('wall',['#8b8882','#c9c8be','#e3e2d8','#cac8bb','#a3a19d'],down)}
      ${gradient('glass',['#58676c','#d1eeff','#b4ceda','#899b9c','#e5f3f9','#8a959e'],down)}
      ${gradient('desk',['#f2ddbe','#f8e8d1','#f5e2c4','#ebd0a6'],down)}
      ${gradient('edge',['#b69878','#d2b994','#a58460'],down)}
      ${gradient('cabinet',['#cfb89e','#baa185','#cfbba3'],down)}
      ${gradient('glow',['#fff','#e2e4eb','#d7d2c3'],down)}
      ${Object.keys(swatches).map(key=>{
        const [,a,b,c,d]=swatches[key];
        return gradient(key,[b,c,c,c,d],down)+gradient(key+'back',[c,b,c,a],down);
      }).join('')}
      ${foliage()}
      <g id="hf-book">
        ${rect(-17,-11,34,24,'#6e6046',2,'opacity=".28" '+nearShade)}
        ${rect(-16,-12,32,23,'#a88b68',1)}
        ${path('M0 -10Q-9 -14 -16 -10V11Q-9 8 0 11 Q9 8 16 11 V-10Q9 -14 0 -10','#fffcf2')}
        ${stroke('M0 -10V11','#cbbda6',1.1)}
        ${repeat(6,i=>stroke(`M-14 ${-7+2.5*i}q6 -2 12 0 M2 ${-7+2.5*i}q6 -2 12 0`,'#9f9c89',.7,.6))}
        ${stroke('M3 5v9','#b35441',1.8)}
      </g>
      <g id="hf-coffee">
        ${circ(2,3,8,'#755b36','opacity=".3" '+nearShade)}
        ${rect(4,-2,6,4,'#f4f3e7',2)}
        ${circ(0,0,7,'#fffdf1')+circ(0,0,5.2,'#72492c')+circ(-1,-1,3.5,'#966f53')}
      </g>
      <g id="hf-lamp">
        ${circ(1,2,9,'#7b6145','opacity=".26" '+nearShade)}
        ${circ(0,0,7,'#b6a689')+circ(0,-1,6.2,'#fffce9')}
        ${stroke('M0 0L12 6','#977f6e',3)}
        ${rect(9,2,18,7,'#907e66',3)+rect(9,1,18,6,'#fff9df',3)}
      </g>
    </defs>`;
  }
  function windowPanel(x,y,w,count,angle=0) {
    const step=w/count;
    return `<g transform="translate(${x} ${y}) rotate(${angle})">
      ${rect(0,-8,w,17,ref('glass'),0,'stroke="#465962" stroke-width="2"')}
      ${repeat(count,i=>path(`M${i*step+9} 7l12 -14h${step*.47}l-12 14Z`,'#fff','opacity=".47"'))}
      ${stroke(`M0 -4H${w}M0 6H${w}`,'#62747a',1,.9)}
      ${repeat(count+1,i=>rect(i*step-3,-9,6,19,'#778084',.7,'stroke="#566166"')+rect(i*step-2,-8,3,16,'#c9cec5',.5))}
      ${rect(-4,8,w+8,4,'#e2dfcf',.5,'stroke="#5d6567" stroke-width="1.3"')}
    </g>`;
  }
  function wall(x,y,length,vertical=false){
    return `<g transform="translate(${x} ${y}) rotate(${vertical?90:0})">
      ${rect(0,4,length,19,'#504c43',1)}
      ${rect(0,3,length,16,'#918979')}
      ${rect(0,-7,length,17,ref('wall'),.5,'stroke="#626765" stroke-width="2"')}
      ${stroke(`M1 -5h${length-2}`,'#f8f5e6',1,.9)}
    </g>`;
  }
  function cabinet(x,y,w,rows,angle=0,books=false){
    return `<g transform="translate(${x} ${y}) rotate(${angle})">
      ${rect(-3,4,w+7,30,'#826547',2,'opacity=".45" '+wideShade)}
      ${rect(0,0,w,27,ref('cabinet'),1,'stroke="#886e53" stroke-width="1.8"')}
      ${repeat(rows,i=>rect(i*w/rows+1,2,w/rows-2,20,ref('veneer'),0,'stroke="#90775c" stroke-width="1.2"')+rect(i*w/rows+w/rows*.5-6,23,12,1.5,'#745e4c'))}
      ${books ? repeat(Math.floor((w-9)/6),i=>rect(5+i*6,4+i%4,5,16-(i%4),['#689087','#9f7460','#e1cab6','#ebdfb9','#b99d73','#848989'][i%6],.4,'stroke="#755e48" stroke-width=".6"')) : ''}
    </g>`;
  }
  function table(x,y,w,h,n){
    return `<g transform="translate(${x} ${y})">
      ${rect(-1,9,w+5,h+3,'#66492d',4,'opacity=".35" '+wideShade)}
      ${rect(0,5,w,h,ref('edge'),3,'stroke="#957956" stroke-width="1"')}
      ${rect(0,0,w,h,ref('desk'),3,'stroke="#b69970" stroke-width="1.1"')}
      ${rect(1,1,w-2,h-2,ref('veneer'),3)}
      ${stroke(`M2 2H${w-2}M1 3V${h-2}`,'#fff9e9',2)}
      ${repeat(n-1,i=>stroke(`M${w*(i+1)/n} 1V${h}`,'#9d7a53',1.2,.6)+stroke(`M${w*(i+1)/n+1} 2V${h}`,'#fff7e2',1))}
    </g>`;
  }


  function room(){
    // Light through the north-facing windows falls across the desks and main aisle.
    const beams=repeat(9,i=>path(`M${94+i*81} 28h76l-95 222h-76Z`,ref('light')));
    return `<svg class="hf-plan" viewBox="0 0 920 696" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      ${symbols()}
      <clipPath id="hf-room">${rect(18,18,884,658,'#fff')}</clipPath>
      ${rect(9,12,902,675,'#584930',8,'opacity=".27" '+wideShade)}
      <g clip-path="url(#hf-room)">
        ${rect(12,12,900,665,ref('wood'))}
        ${rect(12,12,900,665,ref('shading'))}
        ${beams}
        <g transform="translate(27 290) rotate(-90) scale(-1 1)" opacity=".58">
          ${repeat(3,i=>path(`M${14+i*79} 0h75l73 232h-75Z`,ref('light')))}
        </g>
        ${path('M896 244v185L675 365V180Z',ref('light'),'opacity=".8"')}
        ${path('M896 481v180L692 598V418Z',ref('light'),'opacity=".75"')}
        <g opacity=".31" ${wideShade}>
          ${stroke('M18 674V23H906V674Z M26 225H431M565 225H903M573 220V279 M573 350V510M573 580V681 M576 451H906','#574328',24)}
        </g>
      </g>
      <!-- Perimeter, glazing and the entrance -->
      ${wall(10,13,900)+wall(24,11,666,true)+wall(911,11,669,true)}
      ${wall(10,669,379)+wall(527,669,383)}
      ${windowPanel(95,14,729,9)+windowPanel(17,544,237,3,-90)}
      ${windowPanel(903,247,158,2,90)+windowPanel(903,484,159,2,90)}
      ${rect(388,657,140,30,'#a8a59a',1)}
      ${rect(390,665,136,13,'#d1cbbd',1)}
      ${stroke('M390 668h135 M390 674h135','#827c72',1.5)}
      ${stroke('M389 603A64 64 0 0 1 453 667M526 603A64 64 0 0 0 462 667','#756a5c',1.4,.74)}
      ${windowPanel(387,667,65,1,-90)+windowPanel(525,667,65,1,-90)}
      ${rect(413,624,89,29,'#b9a78f',3,'stroke="#95846c" stroke-width="1.2"')}
      ${stroke('M424 638l5 -5l5 5 M481 638l5 -5l5 5','#fff7e7',1.8)}
      <text x="458" y="644" text-anchor="middle" font-size="16" fill="#fffcef" font-weight="bold">入口</text>
      <!-- Room dividers and glazed doors -->
      ${wall(23,207,405)+windowPanel(69,207,317,4)}
      ${wall(561,207,336)+windowPanel(632,207,220,3)}
      ${wall(579,207,71,true)+wall(579,355,148,true)+wall(579,580,94,true)}
      ${wall(566,438,331)}
      ${[278,503].map(y=>stroke(`M569 ${y}a76 76 0 0 1 76 76`,'#857567',1.5,.75)+windowPanel(570,y+75,76,1)).join('')}
      <!-- Window bar -->
      ${table(86,62,748,52,8)}
      ${repeat(8,i=>place('lamp',103+93.5*i,73,.8))}
      ${place('book',228,85,.87,-14)+place('coffee',259,85,.85)+place('book',601,87,.9,8)}
      ${place('plant',60,86,.96,-7)+place('plant',858,87,1,8)}
      ${cabinet(26,191,60,2,-90)+cabinet(894,131,60,2,90)}
      ${label(460,53,'临窗区')}
      <!-- Shared double-sided table -->
      ${place('plant',65,266,1.04,-33)}
      ${place('plant',518,266,.92,17)}
      ${table(91,356,402,112,4)}
      ${stroke('M92 414H492','#af9270',2)+rect(92,406,400,6,'#fbf0d9',1,'stroke="#bb9e75" stroke-width="1"')}
      ${place('book',133,387,.86,10)+place('coffee',264,386,.85)+place('book',346,433,.9,-8)}
      ${place('plant',190,409,.44)+place('plant',393,409,.42,10)}
      ${place('lamp',102,428,.83)+place('lamp',483,394,.83,180)}
      ${cabinet(25,524,200,5,-90,true)}
      ${cabinet(338,659,224,5,180)}
      ${place('plant',62,617,1.1,28)+place('plant',131,643,.47,25)+place('book',274,643,.88,8)}
      ${label(292,259,'开放区')}
      <!-- Quiet desks and individual study booths -->
      ${table(659,303,214,56,2)+table(659,532,214,54,2)}
      ${[332,556].map(y=>rect(661,y-1,210,6,'#b59b79',1)+rect(661,y-4,210,5,'#fff1da',1)).join('')}
      ${place('book',854,320,.61,7)+place('coffee',673,344,.83)}
      ${place('lamp',673,543,.6)+place('lamp',781,569,.7)+place('book',746,570,.66,8)}
      ${[658,766,874].map(x=>rect(x-1,499,10,127,'#997858',1,'opacity=".48" '+nearShade)+rect(x-4,494,9,128,'#d8bb92',2,'stroke="#977e63"')+rect(x-3,494,5,126,'#fff1dc',1)).join('')}
      ${place('plant',618,396,.83,-24)+place('plant',619,626,.85,17)}
      ${label(629,256,'静音区')+label(629,484,'专注区')}
    </svg>`;
  }

  function chair(status,number,reverse){
    const [,edge,light,mid,dark]=swatches[status];
    const fill=ref(status), back=ref(status+'back');
    const y=reverse?-45:45;
    return `<svg aria-hidden="true" viewBox="-40 ${reverse?-62:-38} 80 100" xmlns="http://www.w3.org/2000/svg">
      ${rect(-28,-21,58,57,'#5a4733',13,'opacity=".37" '+nearShade)}
      <g transform="rotate(${reverse?180:0})">
        <g class="hf-ring">
          ${rect(-33,-33,66,66,'none',16,'stroke="#8961ed" stroke-width="5"')}
          ${rect(-31,-31,62,62,'none',14,'stroke="white" stroke-width="3"')}
        </g>
        ${rect(-26,-25,52,54,dark,11,`stroke="${edge}" stroke-width="1.5"`)}
        ${rect(-26,-28,52,52,fill,11,`stroke="${edge}" stroke-width="1"`)}
        ${rect(-21,-25,42,42,mid,8,`stroke="${light}" stroke-width="1.3"`)}
        ${rect(-20,-23,40,39,fill,8,`stroke="${edge}" stroke-width=".9" stroke-opacity=".72"`)}
        ${rect(-20,-23,40,39,ref('leather'),8)}
        ${path('M-27 -6Q-27 -13 -22 -11Q-20 -11 -20 -5L-19 13Q0 20 19 13L20 -5Q20 -13 24 -11Q27 -11 27 -6V15Q27 26 17 27Q0 30 -17 27Q-27 26 -27 15Z',back,`stroke="${edge}" stroke-width="1"`)}
        ${stroke('M-24 2V13Q-23 22 -14 22Q0 25 14 22Q23 22 24 13V2','#fff',1.4,.48)}
        ${stroke('M-17 -22 Q0 -25 17 -22','#fff',1.5,.53)}
      </g>
      ${status==='cleaning'?`<g transform="translate(0 -1) rotate(34)" stroke="#385dc0" stroke-width="2.2" stroke-linejoin="round" fill="#f9fbff">
        <path d="M-3 0v-13a3 3 0 0 1 6 0V0l7 3 2 9h-24l2 -9Z"/><path d="M-10 4h20M-6 8v4M0 8v4M6 8v4"/></g>`:''}
      ${status==='disabled'?stroke('M-9 -2h18','#676866',3):''}
      ${rect(-21,y-11,42,25,'#967d5c',6,'opacity=".22"')}
      ${rect(-21,y-13,42,25,'#fff',6,'class="hf-tag"')}
      <text class="hf-number" x="0" y="${y+7}">${number}</text>
    </svg>`;
  }

  // Seat number order with top/bottom rows at each desk. Last flag flips the chair.
  const coordinates = [
    ...Array.from({length:8},(_,i)=>[133+93.5*i,126,false]),
    ...Array.from({length:8},(_,i)=>[141+(i%4)*100.5,i<4?331:491,i<4]),
    ...Array.from({length:8},(_,i)=>[712+(i%2)*107,[288,372,517,603][Math.floor(i/2)],i%4<2])
  ];

  function keyNav(event){
    const vector={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];
    if(!vector)return;
    const current=event.target.closest('button[data-seat]');
    if(!current)return;
    const [x,y]=coordinates[current.dataset.point];
    const [dx,dy]=vector;
    let best,score=Infinity;
    for(const btn of event.currentTarget.querySelectorAll('button[data-seat]')){
      const [bx,by]=coordinates[btn.dataset.point];
      const dir=dx*(bx-x)+dy*(by-y);
      const cross=Math.abs(dy*(bx-x)-dx*(by-y));
      if(dir>0&&dir+cross*2<score){score=dir+cross*2;best=btn;}
    }
    event.preventDefault();
    best?.focus();
  }

  // Reuse buttons across refreshes so keyboard focus survives live updates.
  window.renderFloor = (container,seats,selectedCode,onPick)=>{
    let host=container.firstElementChild;
    if(!host?.classList.contains('hi-floor')){
      host=document.createElement('div');
      host.className='hi-floor';
      host.dataset.planId=`hif${++serial}-`;
      host.innerHTML=room().replaceAll('id="hf-', 'id="'+host.dataset.planId).replaceAll('#hf-','#'+host.dataset.planId);
      host.setAttribute('role','group');
      host.setAttribute('aria-label','自习室座位平面图，使用方向键移动，回车选择');
      host.addEventListener('keydown',keyNav);
      container.replaceChildren(host);
    }
    const active=new Set();
    for(const seat of seats){
      const number=Number(String(seat.code).split('-').pop());
      if(!Number.isInteger(number) || number<1 || number>24 || active.has(number))continue;
      active.add(number);
      const [x,y,reverse]=coordinates[number-1];
      const status=Object.prototype.hasOwnProperty.call(swatches,seat.status)?seat.status:'disabled';
      let btn=host.querySelector(`[data-point="${number-1}"]`);
      if(!btn){
        btn=document.createElement('button');
        btn.type='button';
        btn.dataset.point=String(number-1);
        btn.style.left=`${(x-40)*100/W}%`;
        btn.style.top=`${(y-(reverse?62:38))*100/H}%`;
        host.append(btn);
      }
      btn.className='hf-chair'+(reverse?' hf-inverted':'')+(seat.dim?' hf-dim':'');
      btn.dataset.seat=seat.code;
      if(btn.dataset.status!==status){
        btn.dataset.status=status;
        btn.innerHTML=chair(status,String(number).padStart(2,'0'),reverse).replaceAll('#hf-','#'+host.dataset.planId);
      }
      btn.title=`${seat.code} · ${seat.zone} · ${swatches[status][0]}`;
      btn.setAttribute('aria-label',btn.title);
      btn.setAttribute('aria-pressed',String(seat.code===selectedCode));
      btn.onclick=()=>onPick(seat.code);
    }
    for(const btn of host.querySelectorAll('button[data-point]')){
      if(!active.has(Number(btn.dataset.point)+1))btn.remove();
    }
  };
})();
