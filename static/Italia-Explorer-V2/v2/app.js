const KEY='italia-public-v2'
const base={saved:[],visited:[],books:[],paces:[1,1,1,1,1,1],lang:0,plan:Array(6).fill(0),spent:Array(6).fill(0)}
let prefs=base,canStore=true
try{prefs={...base,...JSON.parse(localStorage.getItem(KEY)||'{}')};localStorage.setItem(KEY,JSON.stringify(prefs))}catch{canStore=false}
function save(){try{localStorage.setItem(KEY,JSON.stringify(prefs))}catch{canStore=false;notify(t('Storage unavailable. Changes last only in this tab.','无法保存，变更只在当前标签页有效。'))}}
function toggle(key,n){
 const a=prefs[key],i=a.indexOf(n);if(i<0)a.push(n);else a.splice(i,1)
 save();return i<0
}
let L=prefs.lang,view=0,day=0,tool=0,query='',city=0,filter=0,savedTab=0
const navLabels=[['Itinerary','行程'],['Places','景点'],['Travel tools','旅行工具'],['Saved','收藏']]
const paces=[['Relaxed','轻松'],['Classic','经典'],['Packed','紧凑']]
const daynum=i=>String(i+1).padStart(2,'0')
function header(){
 return `<div class="wrap bar">
 <button class="brand" data-nav="0"><img width="54" height="38" src="art/mark.svg" alt="">Italia Explorer</button>
 <nav aria-label="${t('Main navigation','主导航')}">${navLabels.slice(0,3).map((text,i)=>`<button data-nav="${i}" ${view===i?'aria-current="page"':''}>${loc(text)}</button>`).join('')}</nav>
 <div class="controls"><div class="language">${icon('globe',21)}<button data-language="0" aria-pressed="${!L}">EN</button><i></i><button data-language="1" aria-pressed="${!!L}">中文</button></div><b></b>
 <button class="saved-nav" data-nav="3" aria-label="${t('Saved places','收藏夹')}" ${view===3?'aria-current="page"':''}>${icon('bookmark',21)}<span>${loc(navLabels[3])}</span>${prefs.saved.length?'<em>'+prefs.saved.length+'</em>':''}</button></div>
 </div>`
}
function home(){
 return `<section class="hero"><div class="scene"></div><div class="wrap trip">
 <h1>${t('Winter in <em>Italy</em>','冬日<em>意大利</em>')}</h1>
 <div class="dates">${icon('calendar',22)}<span>${t('Six days in Italy','意大利六日游')}</span><i></i><span>${t('40 places','40 个地点')}</span></div>
 <div class="pubactions"><button class="primary mapbtn" data-mapday="${day}">${icon('map',24)}${t('Trip map','行程地图')}</button><button class="outline mapbtn" data-tool="4">${icon('book',22)}${t('Guidebooks','图文手册')}</button></div>
 </div></section>
 <div class="wrap plan">
 <div class="dayhead"><h2>${t('Day by day','每日行程')}</h2>
 <div class="pace" aria-label="${t('Travel pace','旅行节奏')}">${paces.map((v,i)=>`<button aria-pressed="${prefs.paces[day]===i}" data-pace="${i}">${loc(v)}</button>`).join('')}</div></div>
 <div class="days">${DAYS.map((d,i)=>`<button class="day day${i+1}" data-day="${i}" aria-pressed="${i===day}" style="--art:url('art/${i===5?'day6':'stamp'+(i+1)}.webp')">
 <span>${loc(d.date)}</span><strong>${loc(d.city)}</strong></button>`).join('')}</div>
 ${schedule()}</div>`
}
function schedule(){
 const d=DAYS[day],id=d.spot
 const featured=PL(id)
 const meal=t('Food stop','美食推荐'),rain=t('If it rains','雨天备选')
 return `<section class="daily" id="dayplan">
 <article class="schedule">
 <div class="over">${t('DAY '+daynum(day),'第 '+daynum(day)+' 天')}</div>
 <h2>${loc(d.title)}</h2>
 <div class="timeline">${visibleRows(day).map(r=>{
 let k=r[4],att=typeof k==='number'?'data-place="'+k+'"':k==='food'?'data-food':k==='rail'?'data-tool="0"':''
 const inside=icon(r[1],22)+'<time>'+r[0]+'</time><span>'+rowName(r)+'</span>'
 return att?'<button class="entry" '+att+'>'+inside+'</button>':ext(mapURL(k),inside,'entry')
 }).join('')}</div>
 <p class="sub">${t('These are sample start times. Check opening hours before each visit.','所列时间仅供参考。参观前请核对开放时间。')}</p>
 <div class="btns">
 <button class="primary" data-mapday="${day}">${icon('map',19)}${t('Walking route','步行路线')}</button>
 <button class="outline" data-tool="0">${icon('train',18)}${t('Getting around','交通指南')}</button></div>
 </article>
 <aside>
 <div class="postcard"><button class="imagebutton" data-place="${id}" aria-label="${loc(featured.names)}"><img src="art/day${day+1}.webp" width="619" height="408" ${day===5?'class="pincio"':''} alt="${t('Illustration of ','旅行插画 · ')+loc(d.city)}"></button>${bookmark(id)}</div>
 <div class="caption"><button data-place="${id}">${loc(featured.names)} <small>${featured.names[2]}</small></button>
 <button class="textlink" data-place="${id}">${t('Read guide','查看导览')}</button></div>
 <div class="tip"><h3>${t('Timing notes','时间提醒')}</h3><p>${loc(d.tip)}</p>
 
 <div class="btns">${[d.source,d.source2].filter(Boolean).map(s=>ext(s[1],loc(s[0]))).join('')}</div></div></aside>
 </section>
 <section class="extras"><div id="meal"><h3>${icon('food')}${meal}</h3><p>${loc(d.food)}</p></div><div><h3>${icon('rain')}${rain}</h3><p>${loc(d.rain)}</p>${d.rain[2]?'<button class="textlink" data-place="'+d.rain[2]+'">'+loc(PL(d.rain[2]).names)+'</button>':''}</div></section>
 <div class="pager">${day?'<button class="outline" data-goday="'+(day-1)+'">'+t('Previous day','上一天')+'</button>':''}
 <button class="primary" ${day===5?'data-tool="4"':'data-goday="'+(day+1)+'"'}>${day===5?t('Pocket guides','随身指南'):t('Next day · ','下一天 · ')+loc(DAYS[day+1].city)}</button></div>`
}
function placeGrid(saved){
 const normalize=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[’']/g,'')
 let a=saved?prefs[savedTab?'visited':'saved'].map(PL):PLACES.filter(p=>
 (!city||p.city===city) && (!filter||(filter===1&&ROUTES[p.id])||(filter===2&&p.id>=36)||(filter===3&&[7,10,22,23,25,27,28,29].includes(p.id)))&&normalize([...p.names,...p.guide,...p.highlights.flat()].join(' ')).includes(normalize(query.trim())))
 if(!a.length)return '<div class="empty">'+icon(saved?'bookmark':'search',34)+'<h3>'+(saved?(savedTab?t('No visits recorded yet','暂无参观记录'):t('Your saved places will appear here','收藏的景点会显示在这里')):t('No matching places','没有符合条件的景点'))+'</h3><p>'+(saved?t('Open a guide to bookmark a place or record your visit.','打开景点导览即可收藏或标记已参观。'):t('Try a different city or keyword.','请更换城市或关键词。'))+'</p><button class="primary" data-clear>'+t('Browse all places','浏览全部景点')+'</button></div>'
 const featured=[6,10,19,22,29,27,17,7,12,16,31,35]
 if(!saved)a.sort((p,q)=>(featured.includes(p.id)?featured.indexOf(p.id):p.id+20)-(featured.includes(q.id)?featured.indexOf(q.id):q.id+20))
 return '<div class="resultnum">'+a.length+t(a.length===1?' place':' places',' 个地点')+'</div><div class="grid">'+a.map((p,i)=>`
 <article class="placecard ${!featured.includes(p.id)?'compact':''}">
 <button data-place="${p.id}">${featured.includes(p.id)?'<img loading="lazy" src="art/day'+artwork(p.id)+'.webp" alt="">':''}
 <div class="cardbody"><span class="over">${loc(PL(p.city).names)}${p.minutes?' · '+p.minutes+t(' min',' 分钟'):''}</span>
 <h3>${loc(p.names)}</h3><p class="sub">${p.names[2]} · ${p.names[1-L]}</p>
 ${prefs.visited.includes(p.id)?'<span class="visited">'+icon('check',16)+t('Visited','已参观')+'</span>':''}
 </div></button>${bookmark(p.id)}</article>`).join('')+'</div>'
}
function placesView(saved){
 const options=[['All guides','全部导览'],['Inside routes','馆内路线'],['More options','备选景点'],['Science & engineering','科学与工程']]
 return `<section class="wrap inner"><h1>${saved?t('Your places','我的地点'):t('Explore places','探索景点')}</h1>
 ${saved?`<div class="choices">${[['Saved','已收藏'],['Visited','已参观']].map((x,i)=>'<button data-saved="'+i+'" aria-pressed="'+(savedTab===i)+'">'+loc(x)+' · '+prefs[i?'visited':'saved'].length+'</button>').join('')}</div>`:
 `<div class="filters"><label class="search">${icon('search')}<input type="search" aria-label="${t('Search guides','搜索导览')}" id="search" placeholder="${t('Search names, artworks or stories','搜索中、英、意地名，艺术品或故事')}" value="${esc(query)}"></label>
 <select id="type" aria-label="${t('Guide type','导览类型')}">${options.map((x,i)=>'<option value="'+i+'" '+(i===filter?'selected':'')+'>'+loc(x)+'</option>').join('')}</select></div>
 <div class="choices">${[0,1,2,3,4].map(i=>'<button data-city="'+i+'" aria-pressed="'+(city===i)+'">'+(i?loc(PL(i).names):t('All cities','全部城市'))+'</button>').join('')}</div>`}
 <div id="results">${placeGrid(saved)}</div></section>`
}
function render(){
 document.documentElement.lang=L?'zh-CN':'en'
 document.title='Italia Explorer · '+(view?loc(navLabels[view]):t('Winter in Italy','冬日意大利'))+' · V2'
 $('#header').innerHTML=header()
 $('#main').innerHTML=view===0?home():view===2?toolsView():placesView(view===3)
 $('#footer').innerHTML='<div class="wrap foot"><button class="textlink" data-tool="4">'+icon('book',19)+t('Pocket guides','随身指南')+'</button><span>'+(!canStore?t('Local storage unavailable','本地存储不可用'):t('Saved on this browser only','个人记录仅保存在当前浏览器'))+'</span><span>'+t('V2 · Emergency 112','V2 · 紧急电话 112')+'</span></div>'
}
function navigate(n){if(hold.open)hold.close();view=n;render();window.scrollTo(0,0)}
function dayChange(i,move=false){day=i;if(hold.open)hold.close();view=0;render();if(move)document.querySelector('.dayhead').scrollIntoView({block:'start'})}
function updateButtons(k,yes){
 document.querySelectorAll('[data-save="'+k+'"]').forEach(b=>{b.setAttribute('aria-pressed',String(yes));b.setAttribute('aria-label',(yes?t('Unsave ','取消收藏 '):t('Save ','收藏 '))+loc(PL(k).names))})
 $('#header').innerHTML=header()
 if(view===3)$('#main').innerHTML=placesView(true)
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button')
 if(!b)return
 const d=b.dataset
 if('close'in d)hold.close()
 else if('language'in d){prefs.lang=L=Number(d.language);save();render()}
 else if('nav'in d)navigate(+d.nav)
 else if('day'in d)dayChange(+d.day)
 else if('goday'in d)dayChange(+d.goday,true)
 else if('pace'in d){prefs.paces[day]=+d.pace;save();render()}
 else if('mapday'in d)tripMap(+d.mapday)
 else if('place'in d)placeDetail(+d.place)
 else if('save'in d){
 let yes=toggle('saved',+d.save);updateButtons(+d.save,yes)
 notify(yes?t('Saved to your places','已收藏'):t('Removed from saved places','已取消收藏'))
 }
 else if('visit'in d){
 let yes=toggle('visited',+d.visit);b.setAttribute('aria-pressed',String(yes));b.innerHTML=icon('check',18)+(yes?t('Visited','已参观'):t('Mark visited','标记已参观'))
 if(view===3||view===1)$('#main').innerHTML=placesView(view===3)
 }
 else if('clear'in d){city=0;query='';filter=0;navigate(1)}
 else if('city'in d){city=+d.city;render()}
 else if('saved'in d){savedTab=+d.saved;render()}
 else if('tool'in d){tool=+d.tool;navigate(2)}
 else if('stay'in d){tool=1;navigate(2);$('#stay'+d.stay).scrollIntoView({block:'center'})}
 else if('print'in d)printTrip()
 else if('food'in d){
 const meal=loc(DAYS[day].food)
 modal('<div class="detail-body"><h2 id="modal-title">'+t('Food for the day','今日美食')+'</h2><p>'+meal+'</p><button class="outline" data-tool="5">'+t('Food & essentials','美食与须知')+'</button></div>')
 }
})
document.addEventListener('input',e=>{
 const el=e.target,d=el.dataset
 if(el.id==='search'){query=el.value;$('#results').innerHTML=placeGrid(false)}
 if('money'in d){let n=Math.round(Math.max(0,Math.min(999999,+el.value||0))*100)/100
 prefs[d.money][+d.idx]=n;save();$('#totals').innerHTML=totals()}
})
document.addEventListener('change',e=>{
 const el=e.target,d=el.dataset
 if('book'in d){toggle('books',+d.book);$('#progress').textContent=prefs.books.length+' / '+bookList.length+t(' done',' 已完成')}
 if('money'in d)el.value=prefs[d.money][+d.idx]
 if(el.id==='type'){filter=+el.value;$('#results').innerHTML=placeGrid(false)}
})
render()

