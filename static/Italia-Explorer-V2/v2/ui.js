const strokes={
 globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2c-6 5-6 15 0 20 6-5 6-15 0-20Z',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM3 10h18M8 3v4m8-4v4',
 map:'M2 5l6-3 8 3 6-3v17l-6 3-8-3-6 3V5Zm6-3v17m8-14v17',
 bookmark:'M6 3h12q1 0 1 1v18l-7-5-7 5V4q0-1 1-1Z',
 train:'M6 3h12q2 0 2 3v10q0 2-3 2H7q-3 0-3-2V6q0-3 2-3ZM4 11h16M8 14.5h.3m7.4 0h.3M8 18l-3 4m11-4 3 4M7 21h10',
 bag:'M4 7h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V9q0-2 2-2ZM9 7V4q0-1 1-1h4q1 0 1 1v3M6 7v14M18 7v14',
 food:'M4 2v6a3 3 0 0 0 6 0V2M7 2v20M19 22V2q-5 3-4 12h4',
 landmark:'M2 9l10-6 10 6H2Zm2 11h16m-18 2h20M5 12v5m5-5v5m4-5v5m5-5v5',
 walk:'M16 4a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM6 13l1-4 5-1 4 5h4M12 8l-2 7 5 2 1 5m-6-7-1 3-5 3',
 star:'m12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1Z',
 bed:'M3 4v17m0-4h18m0 4v-9q0-3-3-3h-6v8M9 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
 pin:'M12 22S4 15 4 9a8 8 0 0 1 16 0c0 6-8 13-8 13ZM15 9a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
 close:'M5 5l14 14M19 5 5 19',check:'M4 12l5 5L20 6',
 search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0ZM16 16l5 5',
 ticket:'M3 5h18v5a2 2 0 0 0 0 4v5H3v-5a2 2 0 0 0 0-4ZM14 6v2m0 3v2m0 3v2',
 book:'M12 6q-4-3-10-2v15q5-1 10 2 5-3 10-2V4q-6-1-10 2v15',
 euro:'M19 5a8 9 0 1 0 0 14M3 10h12M3 14h10',
 rain:'M6 14a4 4 0 1 1 0-8 6 6 0 0 1 11 2 3 3 0 1 1 1 6M8 12l-2 6m7-6-3 9m7-8-2 6',
 print:'M6 9V3h12v6M6 18H2V9h20v9h-4M6 15h12v7H6Zm11-3h1',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
 download:'M4 16v5h16v-5M12 2v14M7 11l5 5 5-5',
}
function icon(name,size=22){return '<svg class="icon" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+strokes[name]+'"/></svg>'}
const $=s=>document.querySelector(s)
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const ext=(url,title,klass='textlink')=>'<a referrerpolicy="no-referrer" rel="noopener noreferrer" target="_blank" class="'+klass+'" href="'+esc(url)+'">'+title+'</a>'
const PL=id=>PLACES[id-1], t=(a,b)=>L?b:a, loc=a=>a[L], money=n=>'€'+Number(n).toLocaleString('en-IE',{minimumFractionDigits:Number(n)%1?2:0,maximumFractionDigits:2})
const hold=$('#detail')
let toastTimer
function notify(msg){$('#toast').textContent=msg;$('#toast').classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').classList.remove('show'),2100)}
function modal(html){
 hold.innerHTML='<button data-close class="round close" aria-label="'+t('Close','关闭')+'">'+icon('close')+'</button>'+html
 if(!hold.open)hold.showModal()
 document.body.classList.add('locked')
 hold.scrollTop=0
}
hold.addEventListener('close',()=>document.body.classList.remove('locked'))
hold.onclick=e=>{if(e.target===hold && (e.clientX<hold.getBoundingClientRect().left||e.clientX>hold.getBoundingClientRect().right||e.clientY<hold.getBoundingClientRect().top||e.clientY>hold.getBoundingClientRect().bottom))hold.close()}
const mapURL=s=>'https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(s)
const address=id=>typeof id==='string'?id:PL(id).names[2]+(id<=4?'':', '+PL(PL(id).city).names[2])
const rowName=r=>r[2]===null?loc(PL(r[4]).names):r[L+2]
const visibleRows=i=>DAYS[i].rows.filter(r=>!r[5]||r[5].includes('rcp'[prefs.paces[i]]))
function waypoints(i){
 let points=visibleRows(i).map(r=>r[4]).filter(k=>typeof k==='number'&&k!==18&&k!==21||typeof k==='string'&&/Ponte|Pincio/.test(k))
 if(i===3)points=['Pisa Centrale',22,24,'Ponte di Mezzo Pisa','Santa Maria della Spina Pisa','Tuttomondo Pisa','Pisa Centrale']
 if(i===2)points.unshift('Ottaviano metro Roma')
 if(i===5)points=points.slice(1)
 return points
}
function walkLinks(i){
 const p=waypoints(i), links=[]
 const label=k=>typeof k==='number'?loc(PL(k).names):k.replace(' Roma','').replace(' Pisa','')
 for(let j=0;j<p.length-1;j+=4){
 const section=p.slice(j,j+5)
 const q=new URLSearchParams({api:'1',origin:address(section[0]),destination:address(section.at(-1)),travelmode:'walking'})
 if(section.length>2)q.set('waypoints',section.slice(1,-1).map(address).join('|'))
 links.push(ext('https://www.google.com/maps/dir/?'+q,icon('walk',18)+(p.length>5?t('Walk ','步行 ')+(links.length+1)+' · ':'')+esc(label(section[0]))+t(' to ',' 至 ')+esc(label(section.at(-1))),'walklink'))
 }
 return links.join('')
}
const artwork=id=>({1:2,2:3,3:5,4:4,6:1,7:7,10:2,11:2,12:8,13:8,16:12,17:9,18:9,19:3,22:4,23:4,27:10,29:5,31:11,32:5,35:6})[id]||[0,6,3,5,4][PL(id).city]
function bookmark(id){
 let yes=prefs.saved.includes(id)
 return '<button class="round bookmark" data-save="'+id+'" aria-pressed="'+yes+'" aria-label="'+(yes?t('Unsave ','取消收藏 '):t('Save ','收藏 '))+esc(loc(PL(id).names))+'">'+icon('bookmark',23)+'</button>'
}
function placeDetail(id){
 const p=PL(id),v=prefs.visited.includes(id),stage=ROUTES[id]
 modal(`<div class="detail-body">
 <div class="detailtop"><span class="over">${loc(PL(p.city).names)}${p.minutes?' · '+p.minutes+t(' min',' 分钟'):''}</span>${bookmark(id)}</div>
 <h2 id="modal-title">${loc(p.names)}</h2><p class="latin">${p.names[1-L]} &nbsp; / &nbsp; ${p.names[2]}</p>
 <div class="btns">${ext(mapURL(address(id)),icon('pin',18)+t('Map','地图'),'primary')}${p.official?ext(p.official,icon('ticket',18)+t('Official site','官方网站'),'outline'):''}
 <button class="outline" aria-pressed="${v}" data-visit="${id}">${icon('check',18)}${v?t('Visited','已参观'):t('Mark visited','标记已参观')}</button></div>
 <h3>${t('Look for','必看亮点')}</h3>
 <ul>${p.highlights.map(a=>'<li>'+loc(a)+'</li>').join('')}</ul>
 <p>${loc(p.guide)}</p>
 ${stage?`<h3>${t('Inside, step by step','馆内参观路线')}</h3><p class="sub">${t('Suggested timings. Follow the open route on the day.','以下为建议时长，以现场开放路线为准。')}</p>${stage.map(a=>'<div class="stage"><strong>'+a[0]+t(' min',' 分钟')+'</strong><div>'+a[1+L]+'</div></div>').join('')}`:''}
 </div>`)
}
function dayChoices(i){
 return DAYS.map((d,k)=>'<button data-mapday="'+k+'" aria-pressed="'+(k===i)+'">'+loc(d.date)+'</button>').join('')
}
function tripMap(i){
 const d=DAYS[i],sel=[1,1,2,4,3,1][i]
 const nodes=[[4,17,30,3],[3,62,26,4],[2,27,76,2],[1,76,76,0]]
 modal(`<div class="detail-body"><h2 id="modal-title">${t('Trip map','行程地图')}</h2>
 <div class="route-diagram">
 <svg viewBox="0 0 500 240" preserveAspectRatio="none" aria-hidden="true">
 <path fill="#d2e8eb" d="M0 0Q17 35 14 79T26 155Q29 209 149 224T307 240H0Z"/>
 <path fill="none" d="M85 72Q204 85 310 62Q280 127 380 182" stroke="#132c46" stroke-width="3" stroke-dasharray="6 4"/>
 <path fill="none" d="M135 182Q255 205 380 182" stroke="#d43a24" stroke-width="3"/>
 </svg>
 ${nodes.map(([id,x,y,k])=>`<button data-mapday="${k}" style="left:${x}%;top:${y}%" aria-pressed="${sel===id}"><img src="art/day${artwork(id)}.webp" alt="">${loc(PL(id).names)}<small>${PL(id).names[2]}</small></button>`).join('')}
 </div>
 <p class="sub">${t('Pick a city or day for walking directions. Distances are schematic.','路线示意图，非等比例。点击城市或日期查看步行导航。')}</p>
 <div class="choices">${dayChoices(i)}</div><h3>${loc(d.title)}</h3>
 <div class="maplist">${(i===5&&waypoints(i)[0]===34?[33,...waypoints(i)]:waypoints(i)).map(k=>ext(mapURL(address(k)),icon('pin',17)+(typeof k==='number'?loc(PL(k).names):k),'')).join('')}</div>
 <p class="sub">${t('Open walking routes in Google Maps. Indoor visits follow venue signs.','在谷歌地图打开步行路线。馆内请按现场指示参观。')}</p>${i===5&&waypoints(i)[0]===34?ext('https://www.google.com/maps/dir/?api=1&origin=Basilica+di+Santa+Maria+Maggiore+Roma&destination=Piazza+del+Popolo+Roma&travelmode=transit',icon('train',18)+t('Transit to Piazza del Popolo','前往人民广场的公共交通'),'walklink'):''}${walkLinks(i)}
 <div class="btns"><button class="primary" data-goday="${i}">${icon('calendar',19)}${t('View this day','查看当天行程')}</button></div></div>`)
}
