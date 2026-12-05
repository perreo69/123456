/* Mobile navigation, account preferences only. */
(()=>{
'use strict';
if(document.getElementById('erpBottomNav')||!document.getElementById('sidebar')||typeof quickOptions==='undefined')return;
const defaults=['stock','input','history'];
const fixed=[{key:'home',label:'홈',icon:'home',action:'page',target:'대시보드',group:'기본'},{key:'stock',label:'재고',icon:'box',action:'page',target:'재고현황',group:'기본'},{key:'input',label:'입력',icon:'plus',action:'input',target:'',group:'기본'},{key:'history',label:'내역',icon:'list',action:'page',target:'입출고내역',group:'기본'}];
const menu={key:'menu',label:'전체메뉴',icon:'menu'};
const catalog=()=>[...fixed,...quickOptions.filter(([label,target,icon,action])=>!(action==='page'&&fixed.some(x=>x.target===target))).map(([label,target,icon,action,group])=>({key:'quick:'+label,label,target,icon,action,group:group||'기타'}))];
const find=k=>k==='menu'?menu:catalog().find(x=>x.key===k);
const clean=v=>{const allowed=k=>k!=='home'&&k!=='menu'&&!!find(k);const a=Array.isArray(v)?[...new Set(v.filter(allowed))].slice(0,3):[];for(const k of defaults)if(a.length<3&&!a.includes(k))a.push(k);return a};
const current=()=>clean(preferences().mobileBottomNav);
const stockPages=new Set(['재고현황','소비기한관리','해동관리','재고조정']);
const historyPages=new Set(['입출고내역','입고입력','출고입력','이동입력']);
const entryActive=()=>typeof txEntryActive==='function'&&txEntryActive();
function mobilePageGroup(view){return stockPages.has(view)?'재고현황':historyPages.has(view)?'입출고내역':view}
const css=document.createElement('style');css.textContent=`
#erpBottomNav,#erpBottomEditEntry{display:none}
#erpBottomEditor,#erpBottomInput{width:min(420px,calc(100vw - 20px));max-height:85dvh;margin:auto;border-radius:14px}
#erpBottomEditor .dialoghead,#erpBottomInput .dialoghead{font-size:18px}
#erpBottomEditor .dialogbody{display:grid;gap:12px}
#erpBottomEditor .bottom-label{font-size:12px;color:var(--muted);font-weight:600}
#erpBottomEditor .bottom-row{display:flex;align-items:center;gap:7px;min-width:0;border-bottom:1px solid var(--line);padding:7px 0}
#erpBottomEditor .bottom-row>span{flex:1;min-width:0;overflow-wrap:anywhere}
#erpBottomEditor .bottom-row button{min-width:36px;min-height:36px;padding:4px}
#erpBottomEditor .bottom-catalog{display:grid;gap:3px}
#erpBottomEditor .bottom-catalog h4{margin:9px 0 3px;font-size:12px;color:var(--muted)}
#erpBottomEditor .bottom-choice,#erpBottomInput .dialogbody button{width:100%;text-align:left;min-height:44px;display:flex;align-items:center;gap:8px;white-space:normal}
#erpBottomEditor .bottom-choice{border:0;border-radius:6px;background:white;box-shadow:none;padding:9px;color:var(--ink)}
#erpBottomEditor .bottom-choice>span{flex:1;text-align:left;min-width:0;overflow-wrap:anywhere}
#erpBottomEditor .bottom-choice[aria-pressed=true]{background:#e5e5ea}
#erpBottomEditor .bottom-search{width:100%;min-height:42px;font-size:16px}
#erpBottomEditor .bottom-preview{display:flex;justify-content:space-evenly;gap:3px;background:#f2f4f8;padding:9px 3px;border-radius:8px}
#erpBottomEditor .bottom-preview>div{flex:1;min-width:0;text-align:center;font-size:10px;overflow:hidden}
#erpBottomEditor .bottom-preview span{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#erpBottomEditor .bottom-drag{touch-action:none;cursor:grab}
#erpBottomEditor .bottom-row.dragging{background:#e5e5ea}
#erpBottomEditor .bottom-context .bottom-choice{border-bottom:1px solid var(--line);border-radius:0}
#erpBottomEditor .dialogfoot{display:flex;justify-content:flex-end;gap:8px;padding:12px 15px;border-top:1px solid var(--line);flex-wrap:wrap}
#erpBottomEditor .dialogfoot button{min-height:40px}
#erpBottomEditor .dialogfoot[hidden]{display:none!important}
#erpBottomInput .dialogbody{display:grid;gap:8px}
@media(max-width:760px){
main#main{padding-bottom:calc(82px + env(safe-area-inset-bottom,0px))!important}
#erpBottomNav{position:fixed;display:flex;align-items:stretch;justify-content:space-evenly;bottom:0;left:0;right:0;z-index:23;min-height:62px;padding:4px 3px calc(4px + env(safe-area-inset-bottom,0px));background:#fff;border-top:1px solid var(--line,#ddd);box-shadow:0 -2px 12px #20273309}
#erpBottomNav button{display:flex;flex:1 1 0;min-width:0;min-height:52px;align-items:center;justify-content:center;flex-direction:column;gap:3px;border:0;background:transparent;box-shadow:none;padding:3px 1px;color:var(--muted,#697483);font-size:11px;line-height:1.2;font-weight:500;border-radius:8px;touch-action:manipulation;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
#erpBottomNav button .ico{width:23px;height:23px;stroke-width:1.7;flex:none;margin:0;color:inherit}
#erpBottomNav button span{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#erpBottomNav button[aria-current=page]{color:var(--blue,#1260db);font-weight:700}
body:has(dialog[open]:not(.tx-page)) #erpBottomNav,body:has(#sidebar.shown) #erpBottomNav,body:has(#filterpanel:not([hidden])) #erpBottomNav,body.erp-bottom-keyboard #erpBottomNav{display:none!important}
#erpBottomEditEntry{display:flex;width:100%;align-items:center;gap:8px;padding:10px 12px;margin:4px 0 12px;background:transparent;color:inherit;border:1px solid currentColor;border-radius:7px;font-size:13px;text-align:left}
#erpBottomEditEntry .ico{width:18px;height:18px}.toast{bottom:calc(76px + env(safe-area-inset-bottom,0px))}
#erpBottomEditor[open]{display:flex;flex-direction:column;overflow:hidden;max-height:min(85dvh,calc(100dvh - 20px))}
#erpBottomEditor>.dialoghead,#erpBottomEditor>.dialogfoot{flex:none;background:#fff}
#erpBottomEditor>.dialogbody{min-height:0;overflow:auto;overscroll-behavior:contain}
}`;document.head.append(css);
const bar=document.createElement('nav');bar.id='erpBottomNav';bar.setAttribute('aria-label','하단 메뉴');document.body.append(bar);
const input=document.createElement('dialog');input.id='erpBottomInput';input.setAttribute('aria-label','입력 선택');input.innerHTML='<div class="dialoghead"><strong>입력</strong><button type="button" class="iconbtn" aria-label="닫기">'+I('x')+'</button></div><div class="dialogbody">'+[['입고입력','box'],['출고입력','truck'],['이동입력','move']].map(([p,ic])=>'<button type="button" data-bottom-input="'+p+'">'+I(ic)+esc(p)+'</button>').join('')+'</div>';document.body.append(input);
input.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;e.stopPropagation();input.close();if(b.dataset.bottomInput)openEditor(b.dataset.bottomInput)});
const editor=document.createElement('dialog');editor.id='erpBottomEditor';editor.setAttribute('aria-labelledby','bottom-editor-title');editor.innerHTML='<div class="dialoghead"><strong id="bottom-editor-title"></strong><button type="button" class="iconbtn" data-bottom-close aria-label="닫기">'+I('x')+'</button></div><div class="dialogbody"></div><div class="dialogfoot"></div>';document.body.append(editor);
const body=editor.querySelector('.dialogbody'),foot=editor.querySelector('.dialogfoot'),title=editor.querySelector('strong');
let draft=[],mode='',slot=0,chosen='',signature='',drag=null;
const action=(a,t,ic)=>'<button type="button" class="bottom-choice" data-bottom-action="'+a+'">'+I(ic)+'<span>'+esc(t)+'</span></button>';
const preview=keys=>'<div class="bottom-preview">'+['home',...keys,'menu'].map(k=>{const x=find(k);return '<div>'+I(x.icon)+'<span>'+esc(x.label)+'</span></div>'}).join('')+'</div>';
function execute(x){if(!x)return;if(x.action==='page'){if(x.target==='입출고내역'&&typeof txHistory==='function')txHistory();else go(x.target);}else if(x.action==='new')openEditor(x.target);else if(x.action==='thaw'){if(typeof txLeave==='function'&&!txLeave())return;openThaw(x.target)}else if(x.action==='input'){if(typeof txEntryActive==='function'&&logisticsOnly){if(txEntryActive())return;if(txHistory())openEditor('입고입력')}else input.showModal()}}
function drawBar(){if(device()!=='mobile')return;const keys=current(),entry=entryActive(),sig=JSON.stringify([keys,page,entry]);const visibleKeys=['home',...keys,'menu'],exact=visibleKeys.find(k=>{const x=find(k);return x?.action==='page'&&x.target===page});const groupActive=k=>entry?k==='input':k===exact||(!exact&&((k==='stock'&&stockPages.has(page))||(k==='history'&&historyPages.has(page))));if(sig!==signature){signature=sig;bar.innerHTML=['home',...keys,'menu'].map(k=>{const x=find(k);return '<button type="button" data-bottom-key="'+esc(k)+'" aria-label="'+esc(x.label)+'"'+(groupActive(k)?' aria-current="page"':'')+'>'+I(x.icon)+'<span>'+esc(x.label)+'</span></button>'}).join('')}
 const sidebar=document.getElementById('sidebar');if(!document.getElementById('erpBottomEditEntry')){const b=document.createElement('button');b.type='button';b.id='erpBottomEditEntry';b.innerHTML=I('editSliders')+'하단 메뉴 편집';b.addEventListener('click',e=>{e.stopPropagation();closeNav();openMode('manage')});sidebar.prepend(b)}
}
function footer(save='저장'){foot.innerHTML='<button type="button" data-bottom-close>취소</button><button type="button" class="primary" data-bottom-save>'+save+'</button>'}
function openMode(m,k){draft=current();slot=Math.max(0,draft.indexOf(k));chosen=draft[slot];drawMode(m);if(!editor.open)editor.showModal()}
function drawMode(m){mode=m;body.scrollTop=0;foot.innerHTML='';title.textContent=({context:find(draft[slot]).label+' 메뉴',manage:'하단 메뉴 편집',change:'메뉴 변경',position:'위치 변경',reset:'기본값 복원'})[m];
 if(m==='context'){body.innerHTML='<div class="bottom-context">'+action('change','메뉴 변경','editSliders')+action('position','위치 변경','move')+action('reset','기본값 복원','reset')+'</div>';foot.hidden=true;return}
 foot.hidden=false;
 if(m==='manage'){body.innerHTML='<div class="bottom-label">홈과 전체메뉴는 고정됩니다.</div>'+preview(draft)+'<div>'+draft.map((k,i)=>'<div class="bottom-row">'+I(find(k).icon)+'<span>'+esc(find(k).label)+'</span><button type="button" data-bottom-slot="'+i+'">변경</button></div>').join('')+'</div>'+action('position','위치 변경','move')+action('reset','기본값 복원','reset');foot.innerHTML='<button type="button" data-bottom-close>닫기</button>';return}
 if(m==='change'){body.innerHTML='<div class="bottom-label">현재 메뉴: '+esc(find(draft[slot]).label)+'</div><input class="bottom-search" type="search" placeholder="메뉴 또는 분류 검색" aria-label="메뉴 검색"><div class="bottom-catalog"></div>';drawCatalog();footer();return}
 if(m==='position'){body.innerHTML='<div class="bottom-label">화살표 또는 손잡이로 순서를 변경하세요.</div><div id="bottom-position-preview">'+preview(draft)+'</div><div id="bottom-position-rows"></div>';drawPositions();footer();return}
 if(m==='reset'){body.innerHTML='<p>하단 메뉴를 처음 설정으로 복원하시겠습니까?</p>'+preview(defaults);footer('복원')}
}
function drawCatalog(){const q=body.querySelector('input').value.normalize('NFKC').toLowerCase().replace(/\s+/g,'');const opts=catalog().filter(x=>x.key!=='home'&&(!draft.includes(x.key)||x.key===draft[slot])&&(!q||(x.label+' '+x.group+' '+x.target).normalize('NFKC').toLowerCase().replace(/\s+/g,'').includes(q)));body.querySelector('.bottom-catalog').innerHTML=opts.length?[...new Set(opts.map(x=>x.group))].map(g=>'<h4>'+esc(g)+'</h4>'+opts.filter(x=>x.group===g).map(x=>'<button type="button" class="bottom-choice" data-bottom-choice="'+esc(x.key)+'" aria-pressed="'+(x.key===chosen)+'">'+I(x.icon)+'<span>'+esc(x.label)+'</span>'+(x.key===draft[slot]?'<small>현재</small>':'')+'</button>').join('')).join(''):'<small>검색 결과 없음</small>'}
function drawPositions(){body.querySelector('#bottom-position-preview').innerHTML=preview(draft);body.querySelector('#bottom-position-rows').innerHTML=draft.map((k,i)=>'<div class="bottom-row" data-position="'+i+'">'+I(find(k).icon)+'<span>'+esc(find(k).label)+'</span><button type="button" data-bottom-move="'+i+'" data-dir="-1" aria-label="위로" '+(i===0?'disabled':'')+'>↑</button><button type="button" data-bottom-move="'+i+'" data-dir="1" aria-label="아래로" '+(i===2?'disabled':'')+'>↓</button><button type="button" class="bottom-drag" data-bottom-drag="'+i+'" aria-label="순서 끌기">'+I('menu')+'</button></div>').join('')}
function save(){if(device()!=='mobile')return;const value=mode==='reset'?[...defaults]:mode==='change'?draft.map((k,i)=>i===slot?chosen:k):draft;const old=data.__prefs;data.__prefs={...(old||{}),mobile:{...preferences(),mobileBottomNav:['home',...clean(value)]}};if(!persist()){data.__prefs=old;toast('설정 저장 실패');return}editor.close();drawBar();toast('하단 메뉴를 저장했습니다.')}
editor.addEventListener('input',e=>{if(mode==='change'&&e.target.matches('.bottom-search'))drawCatalog()});
editor.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;e.stopPropagation();const d=b.dataset;if(d.bottomClose!==undefined){editor.close();return}if(d.bottomSave!==undefined){save();return}if(d.bottomSlot!==undefined){slot=Number(d.bottomSlot);chosen=draft[slot];drawMode('change');return}if(d.bottomAction){chosen=draft[slot];drawMode(d.bottomAction);return}if(d.bottomChoice!==undefined){chosen=d.bottomChoice;drawCatalog();return}if(d.bottomMove!==undefined){const i=Number(d.bottomMove),j=i+Number(d.dir);if(i>=0&&j>=0&&i<3&&j<3){[draft[i],draft[j]]=[draft[j],draft[i]];drawPositions()}}});
editor.addEventListener('pointerdown',e=>{const b=e.target.closest('[data-bottom-drag]');if(!b||mode!=='position'||!e.isPrimary)return;e.preventDefault();drag={id:e.pointerId,index:Number(b.dataset.bottomDrag)};editor.setPointerCapture(e.pointerId);b.closest('.bottom-row').classList.add('dragging')});
editor.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;const row=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-position]');if(!row)return;const j=Number(row.dataset.position),i=drag.index;if(j!==i&&j>=0&&j<3){const [k]=draft.splice(i,1);draft.splice(j,0,k);drag.index=j;drawPositions();body.querySelector('[data-position="'+j+'"]').classList.add('dragging')}});
function endDrag(e){if(drag&&drag.id===e.pointerId){drag=null;body.querySelectorAll('.dragging').forEach(x=>x.classList.remove('dragging'));if(editor.hasPointerCapture(e.pointerId))editor.releasePointerCapture(e.pointerId)}}editor.addEventListener('pointerup',endDrag);editor.addEventListener('pointercancel',endDrag);editor.addEventListener('close',()=>{drag=null});
let press=null,suppress=0;
function cancelPress(){if(press){clearTimeout(press.timer);press=null}}
const editable=k=>k&&k!=='home'&&k!=='menu';
bar.addEventListener('pointerdown',e=>{suppress=0;const k=e.target.closest('button')?.dataset.bottomKey;if(!editable(k)||!e.isPrimary||e.button!==0)return;cancelPress();press={id:e.pointerId,x:e.clientX,y:e.clientY,timer:setTimeout(()=>{press=null;suppress=Date.now()+1000;openMode('context',k)},500)}});
bar.addEventListener('pointermove',e=>{if(press&&press.id===e.pointerId&&Math.hypot(e.clientX-press.x,e.clientY-press.y)>10)cancelPress()});
window.addEventListener('pointerup',cancelPress,true);window.addEventListener('pointercancel',cancelPress,true);bar.addEventListener('pointerleave',cancelPress);
bar.addEventListener('contextmenu',e=>{const k=e.target.closest('button')?.dataset.bottomKey;if(!editable(k))return;e.preventDefault();cancelPress();suppress=Date.now()+1000;if(!editor.open)openMode('context',k)});
bar.addEventListener('keydown',e=>{const k=e.target.closest('button')?.dataset.bottomKey;if(editable(k)&&(e.key==='ContextMenu'||(e.shiftKey&&e.key==='F10'))){e.preventDefault();openMode('context',k)}});
bar.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;e.stopPropagation();if(Date.now()<suppress){e.preventDefault();suppress=0;return}const k=b.dataset.bottomKey;if(k==='menu')openCardMenu(b);else execute(find(k))});
/* Full-screen mobile menu; desktop navigation and routes remain unchanged. */
const cardMenu=document.createElement('dialog');
cardMenu.id='erpMobileCardMenu';
cardMenu.setAttribute('aria-labelledby','erpMobileCardTitle');
cardMenu.innerHTML='<div class="erp-card-menu-head"><div><h2 id="erpMobileCardTitle">메뉴</h2><button class="erp-card-menu-close" type="button" data-sheet-close aria-label="메뉴 닫기" autofocus>'+I('x')+'</button></div></div><div class="erp-card-menu-body"></div>';
document.body.append(cardMenu);
const cardMenuStyle=document.createElement('style');
cardMenuStyle.textContent=`
#erpMobileCardMenu{display:none}
@media(max-width:760px){
html.erp-card-menu-enabled #sidebar,html.erp-card-menu-enabled #navscrim{display:none!important}
html body #erpMobileCardMenu[open]{display:flex!important;flex-direction:column;position:fixed;inset:0!important;width:100%;height:100%;height:100dvh;max-width:none;max-height:none!important;margin:0;padding:0;border:0;border-radius:0;overflow:hidden;min-height:0;background:#fff;color:#152a45;box-shadow:none}
#erpMobileCardMenu::backdrop{background:#fff}
#erpMobileCardMenu .erp-card-menu-head{flex:none;padding:env(safe-area-inset-top,0px) 18px 0;background:#fff}
#erpMobileCardMenu .erp-card-menu-head>div{display:flex;align-items:center;justify-content:space-between;min-height:63px;border-bottom:1px solid #dce6f0}
#erpMobileCardMenu h2{margin:0;font-size:25px;line-height:1.15;letter-spacing:-.035em}
#erpMobileCardMenu .erp-card-menu-close{display:grid;place-items:center;width:45px;min-width:45px;min-height:45px;padding:0;border:0;border-radius:50%;background:#edf2f8;color:#405b76;box-shadow:none}
#erpMobileCardMenu .erp-card-menu-close .ico{width:21px;height:21px}
#erpMobileCardMenu .erp-card-menu-body{overflow:auto;overscroll-behavior:contain;min-height:0;padding:12px 18px calc(13px + env(safe-area-inset-bottom,0px));scrollbar-width:thin}
#erpMobileCardMenu .erp-card-list{display:grid;gap:9px}
#erpMobileCardMenu .erp-mobile-card{display:grid;grid-template-columns:45px minmax(0,1fr) 16px;align-items:center;gap:12px;width:100%;min-height:72px;padding:9px 11px;text-align:left;border:1px solid #d7e3f0;border-radius:13px;background:#fff;color:#152a45;box-shadow:none;white-space:normal;touch-action:manipulation}
#erpMobileCardMenu .erp-mobile-card[aria-current=page]{background:#f2f7ff;border-color:#9bb8df}
#erpMobileCardMenu .erp-card-icon{display:grid;place-items:center;width:45px;height:45px;border-radius:11px;color:#245bac;background:#eaf2ff}
#erpMobileCardMenu .erp-card-icon svg{width:23px;height:23px;margin:0}
#erpMobileCardMenu .erp-mobile-card strong,#erpMobileCardMenu .erp-mobile-card small{display:block;line-height:1.32;overflow-wrap:anywhere}
#erpMobileCardMenu .erp-mobile-card strong{font-size:18px;letter-spacing:-.025em}
#erpMobileCardMenu .erp-mobile-card small{margin-top:4px;font-size:13px;color:#506680}
#erpMobileCardMenu .erp-mobile-card>.ico{width:16px;height:16px;color:#587994}
#erpMobileCardMenu .erp-menu-work{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px 9px;margin:2px 0}
#erpMobileCardMenu .erp-menu-work h3{grid-column:1/-1;margin:0 0 0 2px;color:var(--mr-muted,#506680);font-size:13px;line-height:1.25}
#erpMobileCardMenu .erp-menu-work button{display:grid;place-items:center;min-width:0;min-height:44px;padding:6px;border:1px solid var(--mr-border,#d7e3f0);border-radius:var(--mr-radius,8px);background:var(--mr-surface,#fff);color:var(--mr-ink,#152a45);font-size:14px;font-weight:650;box-shadow:none}
#erpMobileCardMenu .erp-menu-work button[aria-current=page]{background:var(--mr-selected,#eaf2ff);border-color:var(--mr-primary,#145bc7);color:var(--mr-primary,#145bc7)}
#erpMobileCardMenu .erp-menu-extra{margin-top:10px}
#erpMobileCardMenu .erp-menu-extra summary{min-height:44px;display:flex;align-items:center;justify-content:space-between;padding:3px 6px;cursor:pointer;color:#46627f;font-size:14px;font-weight:650;list-style:none}
#erpMobileCardMenu .erp-menu-extra summary::-webkit-details-marker{display:none}
#erpMobileCardMenu .erp-menu-extra[open]>summary .ico{transform:rotate(180deg)}
#erpMobileCardMenu .erp-menu-extra h3{margin:8px 6px 2px;font-size:13px;color:#506680}
#erpMobileCardMenu .erp-menu-extra button[aria-current=page]{background:var(--ws-soft,#e8f4ff);border-color:#9bbef0;color:var(--ws-dark,#095cbd)}
#erpMobileCardMenu .erp-menu-extra button{min-height:44px;width:100%;justify-content:flex-start;margin:2px 0;padding:7px 10px;border:1px solid #e3ebf5;box-shadow:none;border-radius:8px;background:#fff;text-align:left;white-space:normal}
#erpMobileCardMenu :is(button,summary):focus-visible{outline:2px solid #2867bd;outline-offset:-2px}
}
@media print{#erpMobileCardMenu{display:none!important}}
`;
document.head.append(cardMenuStyle);
const cardTrigger=document.getElementById('hamb');
const cardArea=cardMenu.querySelector('.erp-card-menu-body');
const extraGroups=()=>[
 ['재고 분류', categories().map(x=>[x.name,'stock',x.name])],
 ['기초정보', [['브랜드','page','브랜드관리'],['품목분류','page','품목분류관리']]],
 ['화면 설정', [['하단 메뉴 편집','edit','']]]
];
const workMenuItems=[['일정관리','일정관리'],['업무전달','업무공유']];
const cardItems=[
 ['대시보드','입출고와 재고 알림','dashboard','대시보드'],
 ['재고','품목별 재고 확인','box','재고현황'],
 ['입출고 입력','입고·출고·이동 등록','plus','','input'],
 ['입출고 내역','입고·출고·이동 기록','list','입출고내역'],
 ['품목','품목과 분류 조회','tag','품목관리'],
 ['거래처','등록 거래처 조회','partner','거래처관리'],
 ['설정','화면과 계정','settings','환경설정']
];
const sheetIcons={
 dashboard:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 tag:'M3 3h9l9 9-9 9-9-9z M7.5 7.5h.01',
 partner:'M3 9l9-6 9 6H3z M5 20h14 M7 11v7 M12 11v7 M17 11v7',
 chevron:'M9 6l6 6-6 6'
};
const sheetIcon=k=>sheetIcons[k]?'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="'+sheetIcons[k]+'"/></svg>':I(k);
let sheetClosing=false,sheetNext=null,sheetFrom=null,sheetTimer=0;
function drawCardMenu(){
 const view=page,entry=entryActive(),group=mobilePageGroup(view),extras=extraGroups();
 const primary=entry?cardItems.find(x=>x[4]==='input'):cardItems.find(x=>x[4]!=='input'&&x[3]===group);
 const exactExtra=primary?null:extras.flatMap(([,items])=>items).find(([,kind,target])=>kind==='page'&&target===view);
 const marker=(yes)=>yes?' aria-current="page"':'';
 const renderCard=item=>{const [label,note,ic,target,kind='page']=item;return '<button type="button" class="erp-mobile-card" data-sheet-action="'+kind+'" data-sheet-target="'+esc(target)+'"'+marker(item===primary)+'><span class="erp-card-icon">'+sheetIcon(ic)+'</span><span><strong>'+esc(label)+'</strong><small>'+esc(note)+'</small></span>'+sheetIcon('chevron')+'</button>'};
 const workSection='<section class="erp-menu-work" aria-labelledby="erpMobileWorkLabel"><h3 id="erpMobileWorkLabel">업무</h3>'+workMenuItems.map(([label,target])=>'<button type="button" data-sheet-action="page" data-sheet-target="'+esc(target)+'"'+marker(!entry&&target===view)+'>'+esc(label)+'</button>').join('')+'</section>';
 cardArea.innerHTML='<nav class="erp-card-list" aria-label="주 메뉴">'+cardItems.slice(0,4).map(renderCard).join('')+workSection+cardItems.slice(4).map(renderCard).join('')+'</nav><details class="erp-menu-extra"'+(exactExtra?' open':'')+'><summary>다른 메뉴'+I('down')+'</summary>'+extras.map(([label,items])=>'<h3>'+esc(label)+'</h3>'+items.map(item=>{const [text,kind,target]=item;return '<button type="button" data-sheet-action="'+kind+'" data-sheet-target="'+esc(target)+'"'+marker(item===exactExtra)+'>'+esc(text)+'</button>'}).join('')).join('')+'</details>';
 cardArea.scrollTop=0;
}
const menuHistoryKey='__mirstarCardMenu';
function openCardMenu(from){
 if(device()!=='mobile'||cardMenu.open||sheetClosing)return;
 if(document.querySelector('dialog[open]:not(.tx-page)'))return;
 closeNav();closeFilter();drawCardMenu();sheetFrom=from||cardTrigger;
 cardMenu.showModal();cardTrigger.setAttribute('aria-expanded','true');
 try{if(!history.state?.[menuHistoryKey])history.pushState({...history.state,[menuHistoryKey]:true},'')}catch{}
}
function finishCardMenu(){
 if(!cardMenu.open)return;
 clearTimeout(sheetTimer);
 const next=sheetNext,from=sheetFrom;
 sheetNext=null;sheetFrom=null;sheetClosing=false;cardMenu.close();
 cardTrigger.setAttribute('aria-expanded','false');
 if(next){
  if(next.kind==='edit')openMode('manage');
  else if(next.kind==='stock')go('재고현황',{category:next.target,warehouse:''});
  else execute({action:next.kind,target:next.target});
 }else if(device()==='mobile'&&from?.isConnected)from.focus({preventScroll:true});
}
function dismissCardMenu(next=null){
 if(!cardMenu.open||sheetClosing)return;
 sheetNext=next;
 if(history.state?.[menuHistoryKey]){
  sheetClosing=true;
  sheetTimer=setTimeout(()=>{
   if(!cardMenu.open||!sheetClosing)return;
   try{const state={...history.state};delete state[menuHistoryKey];history.replaceState(state,'')}catch{}
   finishCardMenu();
  },550);
  history.back();
 }
 else finishCardMenu();
}
function syncCardTrigger(){
 const mobile=device()==='mobile';
 document.documentElement.classList.toggle('erp-card-menu-enabled',mobile);
 if(mobile){
  cardTrigger.setAttribute('aria-haspopup','dialog');
  cardTrigger.setAttribute('aria-controls',cardMenu.id);
  cardTrigger.setAttribute('aria-expanded',String(cardMenu.open));
 }else{
  dismissCardMenu();
  for(const key of ['aria-haspopup','aria-controls','aria-expanded'])cardTrigger.removeAttribute(key);
 }
}
cardTrigger.addEventListener('click',e=>{
 if(device()!=='mobile')return;
 e.stopImmediatePropagation();
 openCardMenu(cardTrigger);
});
cardMenu.addEventListener('cancel',e=>{e.preventDefault();dismissCardMenu()});
cardMenu.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(b?.hasAttribute('data-sheet-close')){dismissCardMenu();return}
 if(b?.dataset.sheetAction){
  const kind=b.dataset.sheetAction,target=b.dataset.sheetTarget;
  if(kind!=='input'&&kind!=='edit'&&typeof txLeave==='function'&&!txLeave())return;
  dismissCardMenu({kind,target});return;
 }
});
window.addEventListener('popstate',()=>{
 if(cardMenu.open&&!history.state?.[menuHistoryKey])finishCardMenu();
 else if(!cardMenu.open&&history.state?.[menuHistoryKey]&&device()==='mobile')openCardMenu(cardTrigger);
});
if(history.state?.[menuHistoryKey]){
 const state={...history.state};delete state[menuHistoryKey];history.replaceState(state,'');
}
window.addEventListener('resize',syncCardTrigger);
syncCardTrigger();
const observer=new MutationObserver(drawBar);observer.observe(document.getElementById('main'),{childList:true});observer.observe(document.getElementById('sidebar'),{childList:true});
window.addEventListener('resize',()=>{if(device()!=='mobile'){cancelPress();if(editor.open)editor.close();if(input.open)input.close()}drawBar()});
const keyboard=()=>{const v=window.visualViewport;document.body.classList.toggle('erp-bottom-keyboard',!!v&&innerHeight-v.height>130)};window.visualViewport?.addEventListener('resize',keyboard);drawBar();
})();
