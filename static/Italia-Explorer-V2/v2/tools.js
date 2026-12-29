const toolDefs=[
 ['train','Transport','交通'],['bed','Where to stay','住宿区域'],['ticket','Bookings','预订清单'],['euro','Budget','预算'],
 ['book','Illustrated guides','图文手册'],['sun','Essentials','旅行须知']
]
const bookList=[
 ...DATA.stays.map((s,i)=>[PL(s.city).names[0]+' accommodation',PL(s.city).names[1]+'住宿',i]),
 ...[10,17,26,27,22,28,36].map(k=>[...PL(k).names.slice(0,2),PL(k).official]),
 ['Roma Termini ↔ Firenze SMN','罗马 ↔ 佛罗伦萨',DATA.sources[0].url],
 ['Firenze SMN ↔ Pisa Centrale','佛罗伦萨 ↔ 比萨',DATA.sources[0].url]
]
const budgetItems=[['Lodging','住宿'],['Local travel','市内交通'],['Rail','铁路'],['Meals','餐饮'],['Tickets','门票'],['Taxes & other','税费及其他']]
const sum=arr=>Math.round(arr.reduce((tot,x)=>tot+Number(x),0)*100)/100
const note=n=>'<p>'+loc(DATA.notes[n])+'</p>'
const src=k=>ext(DATA.sources[k].url,loc(DATA.sources[k].title),'outline')
function toolContent(){
 switch(tool){
 case 0:return `<h2>${t('Getting around','铁路与市内交通')}</h2>
 <p>${t('Use Florence as a base for Pisa. From Rome, take a high-speed train to Florence, then change to a regional train for Pisa. Allow time between trains and check the return service before setting out.','可以把佛罗伦萨作为游览比萨的落脚点。从罗马坐高铁到佛罗伦萨，再换乘区域列车到比萨。换车时留出余量，出发前先查好返程车次。')}</p>
 <div class="btns">${src(0)}${src(1)}</div>
 <h3>${t('Train journeys','铁路行程')}</h3>
 <p class="sub">${t('Approximate travel times each way, excluding transfers. Confirm your train with the operator.','以下为单程参考时长，不含换乘。请向运营商核实车次。')}</p>
 ${DATA.rail.map(r=>`<div class="railrow"><b>${r.minutes}<small>${t('minutes','分钟')}</small></b><span>${r.from} ↔ ${r.to}<small>${r.service}</small></span></div>`).join('')}
 ${note(1)}<h3>${t('Rome metro','罗马地铁')}</h3>${note(2)}<div class="btns">${src(2)}</div>`
 case 1:return `<h2>${t('Where to stay','住宿区域')}</h2>${note(0)}
 ${DATA.stays.map((s,i)=>`<div class="stay" id="stay${i}"><h3>${loc(PL(s.city).names)} · ${PL(s.city).names[2]}</h3><b>${s.area}</b><p>${loc(s.text)}</p>
 ${ext(mapURL(s.map),icon('pin',17)+t('Map','查看地图'))}</div>`).join('')}`
 case 2:return `<h2>${t('Booking checklist','预订清单')}</h2>${note(5)}
 <h3 id="progress">${prefs.books.length} / ${bookList.length} ${t('done','已完成')}</h3>
 ${bookList.map((b,k)=>`<div class="bookrow"><label><input type="checkbox" data-book="${k}" ${prefs.books.includes(k)?'checked':''}>${loc(b)}</label>${typeof b[2]==='number'?'<button class="textlink" data-stay="'+b[2]+'">'+t('Areas','区域')+'</button>':ext(b[2],t('Check','查询'))}</div>`).join('')}`
 case 3:return `<h2>${t('Trip budget','旅行预算')}</h2><p>${t('Enter totals in euros for the whole trip. Record actual costs as you go.','输入全程欧元费用。旅行中可随时更新各项实际支出。')}</p>
 <div class="budgetrow"><b>${t('Category','类别')}</b><b>${t('Plan (€)','预算 (€)')}</b><b>${t('Spent (€)','已花 (€)')}</b></div>
 ${budgetItems.map((b,i)=>`<div class="budgetrow"><span>${loc(b)}</span>${['plan','spent'].map((k,j)=>`<input type="number" step=".01" inputmode="decimal" min="0" max="999999" aria-label="${loc(b)+' '+(j?t('spent','支出'):t('plan','预算'))}" data-money="${k}" data-idx="${i}" value="${prefs[k][i]}">`).join('')}</div>`).join('')}
 <div id="totals" aria-live="polite">${totals()}</div>
 <p class="sub">${t('Include city taxes. Your entries stay in this browser.','请计入城市税。记录仅保存在当前浏览器。')}</p>`
 case 4:return `<h2>${t('Illustrated guides','图文手册')}</h2><p>${t('46 pages with a route map, six illustrated stops, 40 place guides and nine walks. Save the PDF for offline reading or edit the Word copy.','全书 46 页，含路线图、六处图文看点、40 篇景点介绍和九条参观路线。下载 PDF 离线阅读，或用 Word 编辑行程。')}</p>
 ${['en','zh'].map((l,i)=>`<div class="bookcover"><img src="art/book-${l}.webp" alt=""><div><h3>${i?'中文 · 意大利旅行手册':'English · Italy travel guide'}</h3>
 <div class="btns">${['pdf','docx'].map(ext=>'<a class="outline" aria-label="'+l.toUpperCase()+' '+ext.toUpperCase()+'" download href="'+(ext==='docx'?'https://raw.githubusercontent.com/gezhuang0717/https-gezhuang0717.github.io-Italia-Explorer-V2/ebecc27f69ef79ac47e1f9b6ea6ba1bdd41558db/':'')+'v2/guide-'+l+'.'+ext+'">'+icon('download',17)+ext.toUpperCase()+'</a>').join('')}</div></div></div>`).join('')}
 <div class="btns"><button class="primary" data-print>${icon('print',18)}${t('Print all six days','打印六天行程')}</button></div>
 <p class="sub">${t('Printing uses the pace you selected for each day. External maps and ticket services need an internet connection.','打印采用每天所选节奏。外部地图和票务网站需要联网。')}</p>`
 case 5:return `<h2>${t('Before you go','出发前须知')}</h2>${note(4)}
 <h3>${t('Weather & practical links','天气与实用链接')}</h3>
 <div class="btns">${[1,3,4].map(k=>ext('https://www.google.com/search?q='+encodeURIComponent(PL(k).names[2]+' Italia '+t('weather','天气')),icon('sun',17)+loc(PL(k).names),'outline')).join('')}${src(11)}</div>
 <h3>${t('Food along the way','沿途美食')}</h3>
 ${DAYS.map(d=>'<div class="stage"><strong>'+loc(d.date)+'</strong><div>'+loc(d.food)+'</div></div>').join('')}
 <h3>${t('Rainy days','雨天备选')}</h3>
 ${DAYS.map(d=>'<div class="stage"><strong>'+loc(d.date)+'</strong><div>'+loc(d.rain)+'</div></div>').join('')}
 <h3>${t('On foot','步行提示')}</h3>${note(3)}`
 }
}
function totals(){
 const p=sum(prefs.plan),s=sum(prefs.spent)
 return '<div class="budgetrow"><strong>'+t('Total','合计')+'</strong><strong>'+money(p)+'</strong><strong>'+money(s)+'</strong></div><h3>'+t(p<s?'Over budget':'Remaining',p<s?'超出预算':'剩余预算')+' · '+money(Math.abs(p-s))+'</h3>'
}
function toolsView(){
 return `<div class="wrap inner"><h1>${t('Travel tools','旅行工具')}</h1><div class="tools">
 <div class="toolnav">${toolDefs.map(([ic,en,zh],i)=>'<button data-tool="'+i+'" aria-pressed="'+(tool===i)+'">'+icon(ic,19)+t(en,zh)+'</button>').join('')}</div>
 <section class="pane">${toolContent()}</section></div></div>`
}
function printTrip(){
 const wrap=document.createElement('div')
 wrap.id='paper'
 wrap.innerHTML=DAYS.map((d,i)=>'<section><h2>'+loc(d.date)+' · '+loc(d.title)+'</h2>'+visibleRows(i).map(r=>'<p><b>'+r[0]+'</b> &nbsp; '+rowName(r)+(typeof r[4]==='number'?' &nbsp; / &nbsp; '+PL(r[4]).names[2]:'')+'</p>').join('')+'<hr><p>'+loc(d.tip)+'</p><p>'+loc(d.rain)+'</p></section>').join('')
 document.body.append(wrap)
 window.print()
 setTimeout(()=>wrap.remove(),1000)
}
