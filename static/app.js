const $=s=>document.querySelector(s)
let ar=localStorage.lang!=='en',now=null,all=[],active=null,file=null,busy=false,ready=false,timer
const t=(a,b)=>ar?a:b
const labels={
 block:['جزء','Block'],changed:['المقتطف غير مطابق للنص المحفوظ','Excerpt does not match the saved source'],
 guide:['الفلاتر','Filters'],choose:['حدّد التحليل والفلاتر','Choose analysis & filters'],run:['احسب النتيجة','Calculate'],range:['راجع بداية الفترة ونهايتها.','Check start and end dates.'],ambiguous:['فيه أسماء متشابهة في الملف. راجعها الأول.','Ambiguous labels. Review the source names.'],
 editTitle:['تسمية وتثبيت المحادثة','Rename and pin'],pin:['تثبيت في الأعلى','Pin to top'],save:['حفظ','Save'],
 new:['＋  تحليل جديد','＋  New analysis'], free:['✦  مساعد التسويق','✦  Marketing chat'],history:['المحادثات','Conversations'],local:['تشغيل محلي','Running locally'],print:['تقرير','Report'],source:['المصادر','Sources'],preview:['مراجعة الملف','Review file'],confirm:['اعتماد وبدء التحليل','Confirm and start'],
 sales:['المبيعات','Sales'],cost:['تكلفة البضاعة','Cost of goods'],product:['المنتج','Product'],channel:['القناة','Channel'],date:['التاريخ','Date'],row:['الصف','Row'],
 computed:['محسوب من الملف','Computed from file'],draft:['مسودة من النموذج • راجعها','AI draft • review'],clarify:['يحتاج توضيح','Clarification'],unknown:['غير محدد','Unknown'],excerpt:['نص مسترجع','Extracted text'],
 page:['صفحة','Page'],paragraph:['فقرة','Paragraph'],line:['سطر','Line'],
 size:['الحد ٥ ميجابايت و١٠ آلاف سجل و٦٤ عمودًا.','Limit 5 MB, 10,000 rows and 64 columns.'],mapping:['اختر عمود المبيعات ولا تكرر الأعمدة.','Select sales and use unique columns.'],
 header:['راجع الأسماء الفارغة أو المكررة في أول صف.','Check for empty or repeated headings.'],width:['عدد الأعمدة مختلف بين الصفوف.','Uneven row lengths.'],empty:['لا توجد بيانات.','No data.'],ocr:['تعذرت قراءة النص. جرّب نسخة نصية أصغر.','No readable text. Try a smaller text version.'],pdf:['PDF محمي أو يتجاوز ١٠٠ صفحة.','Protected PDF or over 100 pages.'],
 model:['النموذج المحلي غير متاح حاليًا. تحليل الجداول متاح.','Local model unavailable. Table analysis is still available.'],invalid:['تعذرت القراءة. راجع نوع الملف وترميز UTF-8.','Cannot read file. Check format and UTF-8 encoding.'],type:['صيغة غير مدعومة','Unsupported type']}
const tr=k=>labels[k]?.[ar?0:1]||k
function add(p,tag,s='',cl=''){const e=document.createElement(tag);if(cl)e.className=cl;e.textContent=s;p.append(e);return e}
function btn(p,s,action,cl=''){const b=add(p,'button',s,cl);b.type='button';b.onclick=action;return b}
function reset(s){const p=$(s);p.replaceChildren();return p}
function alertUser(s){$('#toast').hidden=false;$('#toast').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('#toast').hidden=true,4600)}
async function api(path,method='GET',body){
 const res=await fetch(path,{method,body,headers:{'x-nexa':'1',...(typeof body==='string'?{'Content-Type':'application/json'}:{})}})
 let data=await res.json()
 if(!res.ok){let code=String(data.detail);throw Error(code.startsWith('cells ')?t('راجع القيم عند الصفوف ','Check fields at rows ')+code.slice(6):tr(code))}
 return data
}
window.addEventListener('unhandledrejection',e=>alertUser(e.reason.message))
async function health(){
 try{const r=await api('/status');ready=r.ready;$('#model').textContent=ready?(r.model||'Qwen3')+' · '+r.state:r.state==='loading'?t('تحميل النموذج…','Model loading…'):t('النموذج متوقف • القوالب والحسابات متاحة','Model offline · plans and analysis available')}
 catch{$('#model').textContent=t('الاتصال بالخادم مقطوع','Server disconnected')}
}
function theme(){document.body.classList.toggle('dark',localStorage.theme==='dark');$('#theme').textContent=localStorage.theme==='dark'?'☀':'☾';$('#theme').title=t('المظهر','Theme')}
function translate(){
 document.documentElement.dir=ar?'rtl':'ltr';document.documentElement.lang=ar?'ar':'en'
 document.querySelectorAll('[data-t]').forEach(x=>x.textContent=tr(x.dataset.t))
 $('#language').textContent=ar?'EN':'عربي';$('#search').placeholder=t('بحث بالاسم…','Search by title…')
 theme();historyList();render();health()
}
function historyList(){
 const nav=reset('nav')
 for(const x of all.filter(x=>x.title.toLowerCase().includes($('#search').value.toLowerCase()))){
  const row=add(nav,'div','','row'+(now?.id===x.id?' active':''))
  row.dataset.chatId=x.id
  btn(row,(x.pinned?'★ ':'')+x.title,()=>openChat(x.id)).title=x.title
  btn(row,'⋯',()=>{
   if(busy)return
   $('#rename').value=x.title;$('#pin').checked=!!x.pinned;$('#edit').showModal()
   $('#cancelEdit').onclick=()=>$('#edit').close()
   $('#saveTitle').onclick=async()=>{
    const title=$('#rename').value.trim();if(!title)return
    await api('/edit/'+x.id,'POST',JSON.stringify({title,pinned:$('#pin').checked}))
    $('#edit').close();if(now?.id===x.id){now.title=title;render()}await refresh()
   }
  }).title=tr('editTitle')
  btn(row,'×',async()=>{if(busy||!confirm(t('حذف المحادثة وبياناتها المحلية؟','Delete this chat and its local data?')))return
   await api('/chats/'+x.id,'DELETE');if(now?.id===x.id)home();await refresh()
  }).title=t('حذف','Delete')
 }
}
async function refresh(){all=await api('/chats');historyList()}
function home(){if(busy)return;now=active=null;$('#q').value='';$('#panel').classList.remove('open');$('#rail').classList.remove('open');historyList();render()}
async function openChat(id){
 if(busy)return
 const r=await api('/chats/'+id)
 if(busy)return
 now=r;active=now.messages.at(-1);$('#q').value='';$('#rail').classList.remove('open');$('#panel').classList.remove('open');render();await refresh()
}
async function free(){if(busy)return;const r=await api('/new','POST');await openChat(r.id)}
function table(p,cols,rows){
 const box=add(p,'div','','table'),tab=add(box,'table'),h=add(add(tab,'thead'),'tr')
 cols.forEach(c=>add(h,'th',c));const body=add(tab,'tbody')
 rows.forEach(r=>{const row=add(body,'tr');r.forEach(v=>add(row,'td',v).dir='auto')})
}
async function review(f,sheet=''){
 file=f;let box=reset('#review');reset('#error');$('#confirm').disabled=true
 if(!$('#dialog').open)$('#dialog').showModal()
 add(box,'h3',f.name)
 const a=new FormData();a.append('file',f);a.append('sheet',sheet)
 try{
 if(f.size>5000000)throw Error(tr('size'))
 const d=await api('/preview','POST',a)
 if(d.sheets?.length){
  const line=add(box,'label','','spread');add(line,'b',t('ورقة العمل','Worksheet'))
  const s=add(line,'select');for(const name of d.sheets)s.add(new Option(name,name));s.value=d.sheet;s.onchange=()=>review(f,s.value)
 }
 if(d.kind==='table'){
  add(box,'p',d.count+t(' سجل • نموذج أول ٣ صفوف',' records • First 3 rows'));table(box,d.header,d.rows.map(x=>x[1]))
  for(const k in d.mapping){
   const l=add(box,'label','','spread');add(l,'span',tr(k)+(k==='sales'?' *':''));const s=add(l,'select');s.dataset.col=k;s.add(new Option(t('تجاهل','Skip'),'-1'))
   d.header.forEach((v,i)=>s.add(new Option(v,i)));s.value=d.mapping[k]
  }
  add(box,'small',t('كل القيم بالجنيه المصري، موجبة أو صفر، لحد منزلتين عشريتين. التكلفة تخص البضاعة المباعة. استخدم تاريخ YYYY-MM-DD. المعادلات تحتاج تحويل لقيم.','EGP only, non-negative, up to two decimals. Map cost of goods sold. Use YYYY-MM-DD and convert formulas to values.'))
 }else{add(box,'blockquote',d.preview);add(box,'small',t('هنفهرس النص محليًا للبحث. الصور والصفحات الممسوحة ضوئيًا محتاجة نسخة نصية.','Text is indexed locally. Scans and images need a text version.'))}
 $('#confirm').disabled=false
 $('#confirm').onclick=async()=>{
  const m={};box.querySelectorAll('[data-col]').forEach(s=>m[s.dataset.col]=Number(s.value));a.set('mapping',JSON.stringify(m))
  $('#confirm').disabled=true
  if(d.kind==='text')$('#confirm').textContent=t('جارٍ تجهيز الفهرس المحلي…','Indexing locally…')
  try{const r=await api('/import','POST',a);$('#dialog').close();await openChat(r.id)}catch(e){$('#error').textContent=e.message}
  finally{$('#confirm').disabled=false;$('#confirm').textContent=tr('confirm')}
 }
 }catch(e){$('#error').textContent=e.message}
}
async function sample(){const r=await fetch('/static/sample.csv');await review(new File([await r.blob()],t('متجر القهوة.csv','Coffee Shop.csv')))}
function welcome(feed){
 const w=add(feed,'div','','welcome');add(w,'div','✦','hero')
 add(w,'h1',t('تحب تعرف إيه عن مبيعاتك؟','What would you like to explore?'))
 add(w,'p',t('ارفع ملفك واسأل بالعربي أو الإنجليزي. راجع كل نتيجة من مصدرها.','Ask in Arabic or English and inspect the rows behind each result.'))
 const drop=add(w,'div','','drop');drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');if(e.dataTransfer.files.length)review(e.dataTransfer.files[0])}
 drop.onclick=()=>$('#file').click()
 btn(drop,t('↑  اختر ملف من جهازك','↑  Choose a local file'),null,'primary')
 add(drop,'small','CSV · XLSX · PDF · DOCX · TXT   /   5 MB').dir='ltr'
 add(drop,'p',t('أو اسحب الملف هنا • بيتحفظ على جهازك','Or drop a file here • Saved on your device'))
 const tiles=add(feed,'div','','tiles')
 for(const [icon,title,desc,fn] of [['↗',t('جرّب مثال المبيعات','Try sample sales'),t('٦ سجلات من متجر قهوة','6 coffee shop records'),sample],['✦',t('خطط لحملة','Plan a campaign'),t('مسودة بمساعدة النموذج المحلي','Draft with the local AI'),free],['↓',t('نزّل نموذج البيانات','Get CSV template'),t('ابدأ بنفس ترتيب الأعمدة','Start with these columns'),()=>{const a=document.createElement('a');a.href='/static/sample.csv';a.download='NEXA.csv';a.click()}]]){
 const tile=btn(tiles,'',fn,'tile');add(tile,'b',icon);add(tile,'span',title);add(tile,'small',desc)}
}

const fmt=n=>(n/100).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})
function filters(x){
 const parts=Object.entries(x.plan?.filters||{}).map(([k,v])=>tr(k)+' = '+v)
 const w=x.plan?.window
 if(w)parts.push('\u2066'+w.names.join(w.mode==='pair'?' vs ':' → ')+'\u2069')
 return parts.join(' · ')||t('كل الصفوف','All rows')
}
const measures={sales:['إجمالي المبيعات','Total sales'],cost:['إجمالي التكلفة','Total cost'],profit:['مجمل الربح','Gross profit'],product:['ترتيب المنتجات بالمبيعات','Products by sales'],channel:['ترتيب القنوات بالمبيعات','Channels by sales'],month:['المبيعات الشهرية','Monthly sales'],compare:['قارن آخر شهرين متاحين','Compare latest two months'],summary:['ملخص الملف','File overview']}
async function guide(previous={}){
 if(busy||now?.kind!=='table')return
 const cid=now.id, options=await api('/options/'+cid)
 if(now?.id!==cid||busy)return
 const area=reset('#choices'),box=$('#builder'),cols=now.columns
 function field(title,id,kind){
  const l=add(area,'label');add(l,'span',title);const c=add(l,kind);c.id='filter-'+id;c.name=id;return c
 }
 const metric=field(t('المقياس','Measure'),'metric','select')
 for(const [k,pair] of Object.entries(measures)){
  if(['profit','cost'].includes(k)&&!cols.cost||['product','channel'].includes(k)&&!cols[k]||['month','compare'].includes(k)&&!cols.date)continue
  metric.add(new Option(t(...pair),k))
 }
 metric.value=previous.metric||'sales'
 for(const k of ['channel','product'])if(options[k]){
  const c=field(tr(k),k,'select');c.add(new Option(t('الكل','All'),''))
  for(const name of options[k])c.add(new Option(name,name))
  c.value=previous[k]||''
 }
 if(options.date){
  for(const k of ['start','end']){
   const input=field(k==='start'?t('من تاريخ','Start date'):t('حتى تاريخ','End date'),k,'input')
   input.type='date';input.required=true;input.min=options.date[0];input.max=options.date.at(-1);input.value=previous[k]||(k==='start'?input.min:input.max)
  }
 }
 $('#filterNote').textContent=options.date?t('تشمل الفترة يوم البداية ويوم النهاية.','Both dates are included.'):t('الملف بدون عمود تاريخ. الحساب هيشمل الفترة كلها.','No date column. All dates are included.')
 $('#guided').onsubmit=e=>{
  e.preventDefault()
  const s=Object.fromEntries(new FormData(e.target))
  if(s.start>s.end){$('#filterNote').textContent=tr('range');return}
  box.close();send(t(...measures[s.metric]),s)
 }
 box.showModal()
}
$('#guide').onclick=()=>guide()
$('#endGuide').onclick=()=>$('#builder').close()
function campaign(previous={}){
 if(busy||now?.kind!=='chat')return
 const form=reset('#campaignForm'),box=$('#campaignBox')
 $('#briefTitle').textContent=t('خطة تجربة تسويقية','Campaign experiment')
 add(form,'p',t('هنجهّز نسختين للإعلان وطريقة لقياس النتيجة. مفيش نشر تلقائي.','Prepare two variants and a measurement plan. Nothing is published.'))
 for(const [key,label,items] of [
  ['product',t('المنتج أو الخدمة','Product or service')],
  ['audience',t('الجمهور المستهدف','Target audience')],
  ['brand',t('اسم البراند كما سيظهر · اختياري','Brand as displayed · optional')],
  ['detail',t('تفصيلة مؤكدة عن المنتج · اختياري','Verified product detail · optional')],
  ['goal',t('هدف الحملة','Campaign goal'),[['orders',t('طلبات مؤكدة','Confirmed orders')],['messages',t('محادثات جادة','Qualified chats')],['awareness',t('زيادة الوعي','Awareness')]]],
  ['channel',t('القناة','Channel'),['Instagram','Facebook','TikTok','WhatsApp'].map(v=>[v,v])]
 ]){
  const l=add(form,'label',label),el=add(l,items?'select':'input')
  el.name=key;el.required=true;el.dir='auto'
  if(items)for(const [id,title] of items)el.add(new Option(title,id))
  else{
   el.maxLength={product:80,audience:120,brand:50,detail:100}[key]
   el.required=['product','audience'].includes(key);el.pattern='.*\\S.*'
   el.placeholder={product:t('مثلاً قهوة مختصة','e.g. specialty coffee'),audience:t('مثلاً طلبة الجامعة','e.g. university students'),brand:'Noura',detail:t('مثلاً متاح تحميص فاتح وغامق','e.g. Light and dark roasts available')}[key]
  }
  if(previous[key])el.value=previous[key]
 }
 add(form,'button',t('جهّز الخطة','Build plan'),'primary').type='submit'
 form.onsubmit=e=>{
  e.preventDefault()
  const brief=Object.fromEntries(new FormData(form))
  box.close()
  send(t('خطة حملة','Campaign plan')+' · '+brief.product+' · '+form.elements.goal.selectedOptions[0].text,null,brief)
 }
 box.showModal()
}
$('#closeBrief').onclick=()=>$('#campaignBox').close()
function compareAds(old={}){
 if(busy||now?.kind!=='chat')return
 const form=reset('#campaignForm'),box=$('#campaignBox')
 const title=t('قارن حملتين','Compare campaigns')
 $('#briefTitle').textContent=title
 add(form,'p',t('أدخل بيانات كل حملة بالجنيه لنفس الفترة.','Enter each campaign’s figures in EGP for the same period.'))
 const goal=add(form,'label',t('المقياس الأساسي','Primary metric'))
 const metric=add(goal,'select');metric.name='metric'
 metric.add(new Option(t('عائد الإنفاق الإعلاني','Return on ad spend'),'roas'))
 metric.add(new Option(t('تكلفة الطلب','Cost per order'),'cpo'))
 metric.value=old.metric||'roas'
 const fields=add(form,'div','','ad-fields')
 add(fields,'span')
 for(const id of ['A','B'])add(fields,'b',id)
 for(const [key,label] of [['spend',t('الإنفاق','Spend')],['revenue',t('الإيراد المنسوب','Attributed revenue')],['orders',t('الطلبات','Orders')]]){
  add(fields,'span',label)
  for(const id of ['a','b']){
   const el=add(fields,'input')
   el.type='number';el.name=id+key;el.min=key==='spend'?0.01:0;el.required=true
   el.max=key==='orders'?10000000:9999999999.99
   el.step=key==='orders'?1:0.01;el.dir='ltr';el.setAttribute('aria-label',id.toUpperCase()+' '+label)
   el.value=old[id]?.[key]??''
  }
 }
 const line=add(form,'label','','confirm-pair')
 const check=add(line,'input');check.type='checkbox';check.checked=!!old.comparable
 add(line,'span',t('نفس الفترة وطريقة إسناد الطلبات والإيراد','Same period and attribution method'))
 add(form,'button',t('احسب النتائج','Calculate'),'primary').type='submit'
 form.onsubmit=e=>{
  e.preventDefault()
  const arm=id=>({orders:Number(form.elements[id+'orders'].value),revenue:form.elements[id+'revenue'].value,spend:form.elements[id+'spend'].value})
  box.close()
  send(title+' · '+metric.selectedOptions[0].text,null,null,{a:arm('a'),b:arm('b'),metric:metric.value,comparable:check.checked})
 }
 box.showModal()
}
function strategy(card,x){
 const section=add(card,'div','','strategy')
 if(x.ranking){
  const gross=x.ranking[0][2]!==null
  const grid=add(section,'div','','scoregrid')
  const header=add(grid,'div','','scoreline headings')
  for(const title of [tr(x.dimension),t('سجلات','Rows'),t('مبيعات','Sales'),t('مجمل الربح','Gross profit')])add(header,'small',title)
  x.ranking.forEach(([name,sales,profit,n],i)=>{
   const row=add(grid,'div','','scoreline'+(!i&&x.decision==='test'?' best':''))
   add(row,'bdi',name);add(row,'span',n);add(row,'span',fmt(sales)).dir='ltr';add(row,'span',gross?fmt(profit):'—').dir='ltr'
  })
  add(section,'small',t('بالجنيه المصري','EGP')+' · '+x.ranking.length+' / '+x.groups)
 }
 for(const [key,body] of x.cards){
  const part=add(section,'section','','step'+(['A','B'].includes(key)?' variant':''))
  add(part,'b',key);add(part,'div',body).dir='auto'
  if(x.brief&&['A','B'].includes(key))btn(part,t('نسخ','Copy'),async e=>{await navigator.clipboard.writeText(body);e.target.textContent='✓'},'copy-variant')
 }
 if(x.brief)btn(section,t('تعديل الخطة','Edit plan'),()=>campaign(x.brief),'primary')
 if(x.comparison)btn(section,t('تعديل المقارنة','Edit comparison'),()=>compareAds(x.comparison),'primary')
}
function response(feed,x){
 add(feed,'div',x.q,'bubble').dir='auto'
 const card=add(feed,'article','','response'),top=add(card,'div','','spread')
 add(top,'span',x.comparison?t('محسوب من مدخلاتك','From your inputs'):x.brief?t('مسودة خطة','Plan draft'):x.copy_source?t('صياغة محلية • راجعها','Local copy • review'):tr(x.status),x.status==='computed'?'pill':'pill alt')
 add(top,'small',x.elapsed>0?x.elapsed+' s':'< 0.01 s').dir='ltr'
 if(x.context&&!x.copy_memory){
  const prev=now.messages.find(m=>m.id===x.context)
  if(prev){
   const note=add(card,'small',t('متابعة لسؤال «','Following “'),'mode')
   add(note,'bdi',prev.q.slice(0,100)).dir='auto'
   note.append(t('»','”'))
  }
 }
 const direct=x.selected&&x.method
 if(x.copy_source==='edited')add(card,'small',t('مسودة من النموذج مع تحرير آلي. راجع الصياغة والتفاصيل.','AI draft with automated edits. Review the wording and details.'),'mode')
 if(x.copy_source==='editorial')add(card,'small',t('استخدمنا صياغة بديلة من تفاصيل طلبك بعد مراجعة مسودتين.','Two drafts failed review. This alternative uses details from your request.'),'mode')
 if(x.aliases)add(card,'small',t('تطابق الاسم','Matched name')+' · '+x.aliases.map(([a,b])=>a+' ↔ '+b).join(' · '),'mode')
 add(card,x.status==='draft'?'div':'h2',direct?t('إجابة مباشرة من المصدر','Direct answer from the source'):x.answer).dir='auto'
 if(x.cards)strategy(card,x)
 if(x.copy_memory){
  const m=x.copy_memory
  const details=add(card,'details','','copy-memory')
  details.addEventListener('toggle',()=>{if(details.open)details.scrollIntoView({block:'nearest'})})
  add(details,'summary',t('تفاصيل الإعلان','Campaign details')+' · '+t('طلب ','Request ')+m.turn)
  const fields=[[t('العلامة','Brand'),m.brand],[t('المنتج','Product'),m.product||m.item],[t('الجمهور','Audience'),m.audience],[t('لغة النص','Copy language'),m.lang==='ar'?t('مصري','Egyptian Arabic'):'English'],[t('السعر','Price'),m.price||t('دون سعر','No price')]]
  for(const [label,value] of fields){
   if(!value)continue
   const line=add(details,'div','','spread')
   add(line,'small',label)
   add(line,'bdi',value).dir='auto'
  }
  if(m.message)add(details,'small',t('دعوة لإرسال رسالة','Invite a message'))
 }
 if(x.plan){
  add(card,'p',filters(x)+' · '+x.count+t(' سجل',' records'))
  if(x.change){
   const chip=add(card,'b',x.change,'delta '+(x.cents<0?'decrease':''))
   chip.dir='ltr'
  }
  add(card,'small',x.formula).dir=x.plan.metric==='compare'?'ltr':'auto'
  if(x.bars.length){
   const graph=add(card,'div','','chart'),max=Math.max(...x.bars.map(y=>Math.abs(y[1])),1)
   for(const [k,n] of x.bars){const line=add(graph,'div','','spread');add(line,'span',k);add(line,'b',fmt(n)).dir='ltr';const bar=add(graph,'div','','bar');add(bar,'i','',n<0?'minus':'').style.width=100*Math.abs(n)/max+'%'}
   if(x.groups>x.bars.length)add(graph,'small',t('المعروض من الإجمالي','Shown of total')+' '+x.bars.length+' / '+x.groups)
  }
  add(card,'p',now.source+' '+(now.sheet||'')).dir='auto'
  btn(card,t('عرض الصفوف المستخدمة ←','Show source rows →'),()=>{active=x;details();$('#panel').classList.add('open')})
 }
 if(x.excerpts){
  const count=x.excerpts.length
  const more=document.createElement('details')
  add(more,'summary',t('مقاطع أخرى','Other matches')+' ('+(count-1)+')')
  x.excerpts.forEach((e,i)=>{
   const wrap=add(i?more:card,'section','','ref')
   const line=add(wrap,'div','','spread')
   add(line,'small',now.source+' · '+tr(e.unit)+' '+e.number)
   if(e.offset!==undefined)btn(line,t('افتح المصدر ↗','Open source ↗'),()=>showSource(x,i),'inspect')
   add(wrap,'blockquote',e.text).dir='auto'
  })
  if(count>1)card.append(more)
  if(x.retrieval)add(card,'small',x.retrieval==='hybrid'?t('بحث بالمعنى والكلمات','Semantic + keyword search'):t('بحث بالكلمات فقط','Keyword search only'),'mode')
 }
 if(x.suggestion)btn(card,x.suggestion,()=>send(x.suggestion))
 btn(card,t('نسخ','Copy'),async e=>{await navigator.clipboard.writeText(x.cards?[x.answer,...(x.ranking||[]).map(([k,v,g,n])=>[k,n,fmt(v),g===null?'—':fmt(g)].join(' · ')),...x.cards.map(c=>c.join(' — ')),...(x.plan?[now.source,filters(x),x.formula]:[])].join('\n'):direct?x.answer+'\n'+now.source+' · '+x.excerpts[0].number:x.answer+(x.bars||[]).map(([k,v])=>'\n'+k+' '+fmt(v)).join('')+(x.excerpts||[]).map(y=>'\n'+now.source+' · '+y.number+'\n'+y.text).join(''));e.target.textContent='✓'})
 if(x.selection)btn(card,t('تعديل الفلاتر','Edit filters'),()=>guide(x.selection))
 else btn(card,t('تعديل كسؤال جديد','Edit as new'),()=>{$('#q').value=x.q;$('#q').focus()})
}
async function showSource(x,i){
 const cid=now.id
 const r=await api('/source/'+cid+'/'+x.id+'/'+i)
 if(now?.id!==cid)return
 active=x
 const p=reset('#detail')
 $('#panel').classList.add('open')
 add(p,'h3',now.source)
 add(p,'span',tr(r.unit)+' '+r.number,'pill')
 add(p,'p',t('النص المستخرج حول المقطع المحدد','Extracted text around the selected passage'))
 const context=add(p,'div','','source-context')
 context.dir='auto'
 add(context,'span',r.before)
 const selected=add(context,'mark',r.match)
 add(context,'span',r.after)
 p.scrollTop=Math.max(0,selected.getBoundingClientRect().top-p.getBoundingClientRect().top+p.scrollTop-140)
}
async function details(page=0){
 const p=reset('#detail');if(!now||now.kind==='chat'){add(p,'p',t('مساعد التسويق لا يقرأ ملفاتك. راجع المسودات قبل استخدامها.','Marketing chat cannot read your files. Review drafts before use.'));return}
 const section=add(p,'section');add(section,'h3',now.source);add(section,'p',[now.sheet,now.count+t(' سجل / جزء',' records / sections')].filter(Boolean).join(' · '))
 for(const [k,v] of Object.entries(now.columns||{}))add(section,'div',tr(k)+' ← '+v)
 if(now.kind==='text'&&active?.excerpts)active.excerpts.forEach((e,i)=>{
  if(e.offset!==undefined)btn(p,tr(e.unit)+' '+e.number+' · '+e.text.slice(0,65)+'…',()=>showSource(active,i),'source-link')
 })
 if(active?.plan){
  const x=active;add(p,'h3',x.answer);add(p,'p',x.formula).dir=x.plan.metric==='compare'?'ltr':'auto';add(p,'small',filters(x))
  const rows=await api('/evidence/'+x.id+'?page='+page)
  if(!rows.length||x!==active)return
  const keys=Object.keys(rows[0]);table(p,keys.map(tr),rows.map(r=>keys.map(k=>['cost','sales'].includes(k)?fmt(r[k]):r[k])))
  const line=add(p,'div','','spread')
  if(page)btn(line,t('السابق','Previous'),()=>details(page-1))
  add(line,'small',(page+1)+' / '+Math.ceil(x.count/50))
  if(x.count>(page+1)*50)btn(line,t('التالي','Next'),()=>details(page+1))
 }
}
function render(){
 const feed=reset('#feed'),quick=reset('#quick')
 $('#title').textContent=now?.title||t('مساحة التحليل','Analysis workspace')
 $('#export').hidden=!now?.messages.length;$('#toggle').hidden=!now
 $('footer').hidden=!now
 if(!now){welcome(feed);return}
 const filemode=now.kind!=='chat',tab=now.kind==='table'
 $('#guide').hidden=!tab
 $('#noFallback').hidden=filemode
 $('#noFallback span').textContent=t('كتابة بدون قوالب احتياطية','Write without fallback templates')
 $('#q').placeholder=tab?t('اسأل عن المبيعات…','Ask about sales…'):filemode?t('اسأل عن المستند…','Ask about this document…'):t('صف نشاطك وهدف الحملة…','Describe your campaign goal…')
 $('#hint').textContent=tab?t('الحسابات بالجنيه المصري • اكتب التاريخ بصيغة 2026-03 • راجع الفلاتر','EGP • Use dates like 2026-03 • Check applied filters'):filemode?t('المقتطفات بلغة المصدر • راجع سياق المقطع قبل الاعتماد عليه','Excerpts keep the original language • Check the source context'):t('مسودات محلية بدون وصول للملفات أو الإنترنت','Local drafts without access to files or the web')
 if(now.unreadable?.length)add(feed,'p',t('صفحات بدون نص قابل للبحث — ','Pages without searchable text — ')+now.unreadable.join(', '),'missing-text')
 if(now.duplicates)add(feed,'p',t('تكرارات محتملة محسوبة ضمن الإجمالي — ','Potential repeats included in totals — ')+now.duplicates)
 if(!now.messages.length){
  add(feed,'div','✦','hero');add(feed,'h1',tab?t('ملفك جاهز للتحليل','Ready for analysis'):filemode?t('ابحث في المستند','Search this document'):t('مساعد التسويق','Marketing assistant'))
  add(feed,'p',tab?now.count+t(' سجل • راجع الأعمدة من لوحة المصادر.',' records • Review columns in Sources.'):filemode?t('جرّب عبارة مميزة من المستند.','Try a distinctive phrase from your document.'):t('اكتب نوع النشاط والجمهور والميزانية والهدف. راجع اقتراحات النموذج قبل استخدامها.','Share your business, audience, budget and goal. Review generated suggestions.'))
 }
 const ideas=tab?[['إجمالي المبيعات','Total sales'],['ملخص الملف','File summary'],...('cost' in now.columns?[['مجمل الربح','Gross profit']]:[]),...('product' in now.columns?[['أعلى منتج مبيعًا','Top product by sales']]:[]),...('channel' in now.columns?[['المبيعات حسب القناة','Sales by channel']]:[]),...('date' in now.columns?[['قارن آخر شهرين','Compare last two months'],['المبيعات حسب الشهر','Monthly sales']]:[])]:filemode?[]:[['اسألني عن تفاصيل حملتي','Ask me about my campaign'],['اقترح ٣ أفكار لمتجر قهوة','Suggest 3 ideas for a coffee shop']]
 for(const pair of ideas)btn(quick,t(...pair),()=>send(t(...pair)))
 if(!filemode){
  quick.prepend(btn(quick,t('قارن حملتين','Compare campaigns'),()=>compareAds(),'compare-btn'))
  quick.prepend(btn(quick,t('جهّز خطة حملة','Build campaign'),()=>campaign(),'strategy-btn'))
 }
 if(tab){
  const actions=add(feed,'div','','strategy-actions')
  if(now.columns.product)btn(actions,t('أروّج لأنهي منتج؟','What should I promote?'),()=>send(t('أروّج لأنهي منتج؟','What should I promote?')),'strategy-btn')
  if(now.columns.channel)btn(actions,t('أركّز على أنهي قناة؟','Which channel?'),()=>send(t('أركّز على أنهي قناة؟','Which channel?')),'strategy-btn')
 }
 now.messages.forEach(x=>response(feed,x));details()
 if(tab&&now.messages.length)feed.append(feed.querySelector('.strategy-actions'))
 requestAnimationFrame(()=>{
  const scroll=$('#scroll')
  scroll.scrollTop=scroll.scrollHeight
  if(now?.messages.at(-1)?.cards)feed.querySelector('article:last-of-type')?.scrollIntoView({block:'start'})
 })
}
async function send(s,selection=null,brief=null,comparison=null){
 const text=s.trim();if(!text||!now||busy)return
 busy=true;$('#send').disabled=true;$('#q').value=''
 add($('#feed'),'div',text,'bubble');add($('#feed'),'p',now.kind==='chat'?t('جارٍ كتابة المسودة…','Writing draft…'):t('جارٍ التحقق من البيانات…','Checking data…'))
 $('#scroll').scrollTop=$('#scroll').scrollHeight
 try{active=await api('/ask/'+now.id,'POST',JSON.stringify({text,lang:ar?'ar':'en',selection,brief,comparison,allow_templates:!$('#draftOnly').checked}));now.messages.push(active);if(now.kind==='chat'&&now.messages.length===1)now.title=text.slice(0,55);refresh()}
 catch(e){alertUser(e.message);$('#q').value=text}
 finally{busy=false;$('#send').disabled=false;render();$('#q').focus()}
}
$('#new').onclick=home;$('#free').onclick=free
$('#search').oninput=historyList
$('#export').onclick=()=>window.print()
$('#toggle').onclick=()=>$('#panel').classList.toggle('open')
$('#close').onclick=()=>$('#panel').classList.remove('open')
$('#menu').onclick=()=>$('#rail').classList.add('open')
$('#hide').onclick=()=>$('#rail').classList.remove('open')
$('#theme').onclick=()=>{localStorage.theme=document.body.classList.contains('dark')?'light':'dark';theme()}
$('#language').onclick=()=>{if(!busy){ar=!ar;localStorage.lang=ar?'ar':'en';translate()}}
$('#attach').onclick=()=>{if(!busy)$('#file').click()}
$('#file').onchange=e=>{const f=e.target.files[0];if(f)review(f);e.target.value=''}
$('#dismiss').onclick=()=>$('#dialog').close()
$('#ask').onsubmit=e=>{e.preventDefault();send($('#q').value)}
$('#q').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();send(e.target.value)}}
translate();refresh();setInterval(health,10000)
