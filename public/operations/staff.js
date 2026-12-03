/* Blue Ocean Operations Studio — authenticated staff operations */
(()=>{
'use strict';
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)],page=document.body.dataset.studioPage,API='/api/staff';
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const I=window.StudioI18n||{t:key=>key,locale:'fr',numberLocale:'fr-CM',dateLocale:'fr-FR'},t=key=>I.t(key);
const money=v=>new Intl.NumberFormat(I.numberLocale).format(Number(v)||0)+' FCFA';
let session=null, state=null, month=new Date(); month.setDate(1);
const dateValue=value=>{if(!value)return '';const parsed=new Date(value+'T12:00:00');return Number.isNaN(parsed.getTime())?String(value):new Intl.DateTimeFormat(I.dateLocale,{day:'2-digit',month:'short',year:'numeric'}).format(parsed);};
const statusLabel={pending:'En attente',confirmed:'Confirmé',checked_in:'En séjour',checked_out:'Départ effectué',cancelled:'Annulé',open:'À faire',in_progress:'En cours',done:'Terminé',resolved:'Résolu',awaiting_payment:'En attente PSP',paid:'Réglé',failed:'Échec',canceled:'Annulé',timeout:'Délai dépassé'};
function showToast(msg){msg=t(msg);const el=$('[data-studio-toast]');if(!el)return;el.textContent=msg;el.hidden=false;setTimeout(()=>el.hidden=true,5200)}
async function api(path,{method='GET',body}={}){
 let res;try{res=await fetch(API+path,{method,credentials:'same-origin',headers:{Accept:'application/json',...(body?{'Content-Type':'application/json'}:{}),...(session&&method!=='GET'?{'X-CSRF-Token':session.csrf}:{})},body:body?JSON.stringify(body):undefined})}catch{throw Error(t('Le service des opérations ne répond pas. Réessayez ou contactez votre administrateur.'));}
 let data;try{data=await res.json()}catch{throw Error(t('Réponse inattendue du service des opérations'))}
 if(!res.ok)throw Object.assign(Error(t(data.error||'Erreur API')),{code:res.status});return data;
}
function status(v){return `<span class="status-chip ${esc(v)}">${esc(t(statusLabel[v]||v))}</span>`}
function tr(cells){return '<tr>'+cells.map(x=>`<td>${x}</td>`).join('')+'</tr>'}
function empty(cols=5,msg=t('Aucun enregistrement disponible.')){return `<tr><td colspan="${cols}" class="table-empty">${esc(msg)}</td></tr>`}
function setTable(name,rows,cols){const table=$(`[data-table="${name}"]`);if(!table)return;const tbody=$('tbody',table);tbody.innerHTML=rows.length?rows.join(''):empty(cols)}
function setMetric(key,val){const el=$(`[data-metric="${key}"]`);if(el)el.textContent=['billed','settled','revenue'].includes(key)?money(val):new Intl.NumberFormat(I.numberLocale).format(Number(val)||0)}
function occupiedForDate(bookings,date){return bookings.filter(b=>b.checkin<=date&&b.checkout>date&&['confirmed','checked_in','checked_out'].includes(b.status))}
function renderCalendar(bookings){const grid=$('[data-calendar-grid]'),label=$('[data-calendar-label]');if(!grid)return;const year=month.getFullYear(),mo=month.getMonth();if(label)label.textContent=new Intl.DateTimeFormat(I.dateLocale,{month:'long',year:'numeric'}).format(month);const first=new Date(year,mo,1),start=(first.getDay()+6)%7;const daysInMonth=new Date(year,mo+1,0).getDate();let html='';for(const d of (I.locale==='en'?['M','T','W','T','F','S','S']:['L','M','M','J','V','S','D']))html+=`<div class="calendar-day outside" aria-hidden="true"><b>${d}</b></div>`;for(let i=0;i<start;i++)html+='<div class="calendar-day outside"></div>';for(let day=1;day<=daysInMonth;day++){const date=`${year}-${String(mo+1).padStart(2,'0')}-${String(day).padStart(2,'0')}`;const occupied=occupiedForDate(ofResidence(bookings),date);const pending=ofResidence(bookings).some(b=>b.checkin<=date&&b.checkout>date&&b.status==='pending');const blocked=ofResidence(state?.calendar_blocks).some(b=>b.from_date<=date&&b.to_date>date);const label=blocked?(I.locale==='en'?'Blocked':'Bloqué'):t(occupied.length?'Occupé':pending?'Demande':'Disponible');html+=occupied.length?`<button type="button" class="calendar-day booked calendar-day-button" data-calendar-date="${esc(date)}" aria-label="${esc(dateValue(date)+' · '+label)}"><b>${day}</b><small>${esc(label)}</small></button>`:`<div class="calendar-day ${blocked?'blocked':pending?'pending':''}" title="${esc(date)}"><b>${day}</b><small>${esc(label)}</small></div>`}grid.innerHTML=html}
const residenceName=b=>({EBENE:'Résidence Ebène',AMARA:'Résidence Amara'})[b?.property]||'Résidence Miague';
const RESIDENCES=[['MIAGUE','Résidence Miague'],['EBENE','Résidence Ebène'],['AMARA','Résidence Amara']];
const en=()=>I.locale==='en';
const residenceSelect=(selected='MIAGUE')=>`<label>${esc(en()?'Residence':'Résidence')}<select name="property">${RESIDENCES.map(([code,name])=>`<option value="${code}"${code===selected?' selected':''}>${esc(name)}</option>`).join('')}</select></label>`;
let calendarResidence='MIAGUE';
const ofResidence=list=>(list||[]).filter(x=>(x.property||'MIAGUE')===calendarResidence);
function lateNote(b){const today=state?.today;if(!today)return '';const text=b.status==='pending'&&b.checkin<today?(en()?'Arrival date passed':'Date d’arrivée dépassée'):b.status==='checked_in'&&b.checkout<today?(en()?'Check-out overdue':'Départ dépassé'):'';return text?`<small class="late-note">${esc(text)}</small>`:''}
function roomDisplay(code){const name=state?.rooms?.find(room=>room.room_number===code)?.display_name;return name&&name!==code?`${name} · ${code}`:code}
function showOccupiedDate(date){const occupied=occupiedForDate(ofResidence(state?.calendar_bookings||state?.bookings),date);const rooms=[...new Set(occupied.map(b=>b.room_number).filter(Boolean))].sort();const unassigned=occupied.filter(b=>!b.room_number).length;const en=I.locale==='en';const roomList=rooms.map(room=>`<li>${esc(roomDisplay(room))}</li>`).join('');const count=en?`${rooms.length} occupied room${rooms.length===1?'':'s'}`:`${rooms.length} chambre${rooms.length===1?'':'s'} occupée${rooms.length===1?'':'s'}`;const missing=unassigned?`<p class="calendar-unassigned">${esc(en?`${unassigned} confirmed reservation(s) without an assigned room; not included in the room count.`:`${unassigned} réservation(s) confirmée(s) sans chambre attribuée ; non comprise(s) dans le nombre de chambres.`)}</p>`:'';modal((en?'Occupied rooms · ':'Chambres occupées · ')+dateValue(date),`<div class="calendar-detail"><p><strong>${esc(count)}</strong></p>${roomList?`<ul>${roomList}</ul>`:''}${missing}</div>`)}
function button(label,action,id,disabled=false){return `<button type="button" class="cell-action" data-write="${esc(action)}" data-id="${id}" ${disabled?'disabled':''}>${esc(t(label))}</button>`}
function bookingActions(b){if(!session)return '';const role=session.role;const receiptBtn=['confirmed','checked_in','checked_out'].includes(b.status)?`<button type="button" class="cell-action receipt-button" data-action="print-booking-receipt" data-id="${b.id}" title="${esc(t('Imprimer le reçu de séjour'))}"><svg aria-hidden="true" class="ui-icon" style="width:12px;height:12px;margin-right:2px;vertical-align:-1px;"><use href="/experience/assets/icons.svg#printer"></use></svg>${esc(t('Reçu'))}</button>`:'';if(!['reception','manager'].includes(role))return `<span class="quiet-pill">${esc(t('Lecture'))}</span> ${receiptBtn}`;if(b.status==='pending'){const rooms=b.available_room_numbers||[];if(!rooms.length)return `<span class="quiet-pill">${esc(t('Aucune chambre libre'))}</span> ${button('Refuser','cancel',b.id)}`;const options=rooms.map(room=>`<option value="${esc(room)}">${esc(roomDisplay(room))}</option>`).join('');return `<div class="room-assignment"><label class="sr-only" for="room-${b.id}">${esc(t('Choisir une chambre libre'))}</label><select id="room-${b.id}" data-room-select="${b.id}"><option value="">${esc(t('Choisir une chambre'))}</option>${options}</select>${button('Confirmer et attribuer','confirm',b.id)}</div>${button('Refuser','cancel',b.id)}<small>${esc(I.locale==='en'?'Check availability before confirming.':'Vérifiez la disponibilité avant confirmation.')}</small>`}if(b.status==='confirmed')return `${b.room_number?`<strong>${esc(roomDisplay(b.room_number))}</strong> `:''}${button('Check-in','checkin',b.id)} ${receiptBtn}`;if(b.status==='checked_in')return `${b.room_number?`<strong>${esc(roomDisplay(b.room_number))}</strong> `:''}${button('Check-out','checkout',b.id)} ${receiptBtn}`;return `<span class="quiet-pill">${esc(t('Terminé'))}</span> ${receiptBtn}`}
function bookingList(data){let list=[...data.bookings];const input=$('[data-filter-search]'),statusFilter=$('[data-filter-status]');if(input?.value){const t=input.value.toLowerCase();list=list.filter(x=>`${x.guest} ${x.reference}`.toLowerCase().includes(t))}if(statusFilter?.value)list=list.filter(x=>x.status===statusFilter.value);return list}
const opLabel=v=>({MTN_MOMO:'MTN MoMo',ORANGE_MONEY:'Orange Money',I_CARD:'Carte bancaire'})[v]||v||'—';

const maskPhone=v=>{const d=String(v||'').replace(/\D+/g,'');return d.length<8?d:d.slice(0,5)+'****'+d.slice(-3)};

function paymentActions(x){const bits=[];if(x.state==='pending')bits.push(`<button type="button" class="cell-action" data-action="sync-payment" data-booking="${x.booking_id}">${esc(t('Vérifier 611'))}</button>`);if(x.state==='paid')bits.push(`<button type="button" class="cell-action receipt-button" data-action="print-booking-receipt" data-id="${x.booking_id}">${esc(t('Reçu'))}</button>`);return bits.join(' ')||`<span class="quiet-pill">${esc(t('Clôturé'))}</span>`}

function payoutActions(x){return x.state==='pending'?`<button type="button" class="cell-action" data-action="sync-payout" data-payout="${x.id}">${esc(t('Vérifier 611'))}</button>`:`<span class="quiet-pill">${esc(t('Clôturé'))}</span>`}

function draw(){if(!state)return;const b=state.bookings||[],tasks=state.tasks||[],m=state.maintenance||[],charges=state.charges||[];
Object.entries(state.metrics||{}).forEach(([k,v])=>setMetric(k,v));

$$('[data-gateway-badge]').forEach(el=>{const g=state.payment_gateway||{};el.textContent=g.enabled?(g.integration_mode?'NOKASH · INTEGRATION':'NOKASH · LIVE'):t('LIVE NON CONNECTÉ')});

$$('[data-finance-actions]').forEach(el=>{el.hidden=!(['manager','finance'].includes(session?.role)&&state.payment_gateway?.enabled)});
setTable('today',b.filter(x=>x.status!=='cancelled'&&(x.checkin===state.today||x.checkout===state.today||x.status==='checked_in')).slice(0,7).map(x=>tr([esc(x.reference),esc(x.guest),`${esc(dateValue(x.checkin))}<br/>${esc(dateValue(x.checkout))}`,status(x.status)+lateNote(x),bookingActions(x)])),5);
setTable('bookings',bookingList(state).map(x=>tr([`<strong>${esc(x.reference)}</strong>${x.property&&x.property!=='MIAGUE'?`<small>${esc(residenceName(x))}</small>`:''}${x.room_number?`<small>${esc(roomDisplay(x.room_number))}</small>`:''}`,`${esc(x.guest)}${x.phone?`<small>${esc(x.phone)}</small>`:''}${x.identity_type?`<small>${esc(x.identity_type==='PASSPORT'?t('Passeport'):x.identity_type)} · ${esc(x.identity_number)}</small>`:''}`,esc(dateValue(x.checkin)),esc(dateValue(x.checkout)),status(x.status)+lateNote(x),money(x.estimate_xaf),bookingActions(x)])),7);
setTable('arrivals',b.filter(x=>['confirmed','checked_in','checked_out'].includes(x.status)).map(x=>tr([esc(x.reference),esc(x.guest),`${esc(dateValue(x.checkin))} — ${esc(dateValue(x.checkout))}`,status(x.status)+lateNote(x),bookingActions(x)])),5);
const guests=Object.values(b.reduce((a,x)=>{const key=x.email;if(!a[key]||a[key].id<x.id)a[key]=x;return a},{}));setTable('guests',guests.map(x=>tr([esc(x.guest),esc(x.email),esc(dateValue(x.checkin)),status(x.status)])),4);
setTable('housekeeping',tasks.map(x=>tr([esc(x.room)+(x.property&&x.property!=='MIAGUE'?`<small>${esc(residenceName(x))}</small>`:''),esc(x.title),status(x.status),esc(x.assignee||t('Non affecté')),session?.role==='housekeeping'||session?.role==='manager'?x.status==='done'?esc(t('Terminé')):button(x.status==='open'?'Commencer':'Terminer','task-'+(x.status==='open'?'in_progress':'done'),x.id):esc(t('Lecture'))])),5);
setTable('maintenance',m.map(x=>tr([`MT-${String(x.id).padStart(4,'0')}`,esc(x.room)+' · '+esc(x.title)+(x.property&&x.property!=='MIAGUE'?`<small>${esc(residenceName(x))}</small>`:''),esc(t(({normal:'Normale',low:'Faible',urgent:'Urgente'})[x.priority]||x.priority)),status(x.status),['maintenance','manager'].includes(session?.role)?x.status==='resolved'?esc(t('Résolu')):button(x.status==='open'?'Prendre en charge':'Résoudre','maintenance-'+(x.status==='open'?'in_progress':'resolved'),x.id):esc(t('Lecture'))])),5);
setTable('payments',(state.payments||[]).map(x=>tr([esc(x.external_reference)+(x.provider_transaction_id?`<small>${esc(x.provider_transaction_id)}</small>`:''),esc(x.booking_reference)+`<small>${esc(x.guest||'')}</small>`,esc(opLabel(x.payment_method))+(x.payer_phone?`<small>${esc(maskPhone(x.payer_phone))}</small>`:''),money(x.amount_xaf),status(x.state)+(x.status_reason?`<small>${esc(x.status_reason)}</small>`:''),paymentActions(x)])),6);

setTable('payouts',(state.payouts||[]).map(x=>tr([esc(x.external_reference)+(x.provider_transaction_id?`<small>${esc(x.provider_transaction_id)}</small>`:''),esc(maskPhone(x.beneficiary_phone))+`<small>${esc(opLabel(x.payment_method))}</small>`,esc(x.reason),money(x.amount_xaf),status(x.state)+(x.status_reason?`<small>${esc(x.status_reason)}</small>`:''),payoutActions(x)])),6);
setTable('folios',charges.map(x=>tr([`FL-${String(x.id).padStart(4,'0')}`,esc(x.reference),esc(x.label),money(x.amount_xaf),status(x.booking_status),`<button type="button" class="cell-action receipt-button" data-action="print-booking-receipt" data-ref="${esc(x.reference)}" title="${esc(t('Imprimer la facture'))}"><svg aria-hidden="true" class="ui-icon" style="width:12px;height:12px;margin-right:2px;vertical-align:-1px;"><use href="/experience/assets/icons.svg#printer"></use></svg>${esc(t('Facture'))}</button>`])),6);
renderCalendar(state.calendar_bookings||b);
const activity=$('[data-activity-list]');if(activity){activity.innerHTML=b.length?b.slice(0,6).map(x=>`<div class="activity-row"><strong>${esc(x.reference)} · ${esc(x.guest)}</strong><span>${esc(dateValue(x.checkin))} → ${esc(dateValue(x.checkout))} · ${esc(t(statusLabel[x.status]||x.status))}</span></div>`).join(''):`<p class="empty-block">${esc(t('Aucune demande en base locale. Créez une demande sur le site public ou dans Réservations.'))}</p>`}
const chart=$('[data-report-chart]');if(chart){const groups={};b.forEach(x=>{const key=x.created_at?.slice(0,10);if(key)groups[key]=(groups[key]||0)+1});const values=Array.isArray(state.report_daily)?state.report_daily.map(x=>[x.day,x.count]):Object.entries(groups).sort(([a],[b])=>a.localeCompare(b)).slice(-12);const max=Math.max(...values.map(x=>x[1]),1);chart.innerHTML=values.length?values.map(([k,v])=>`<div class="report-bar" style="height:${Math.max(8,v/max*100)}%"><span>${v}</span><small style="position:absolute;top:calc(100% + 9px);left:0;font-size:9px;color:#738a84">${esc(k.slice(5))}</small></div>`).join(''):`<p class="empty-block">${esc(t('Aucune demande de réservation enregistrée.'))}</p>`}
}
function liveBanner(){return t(state?.payment_gateway?.enabled?'Production en direct · Registre sécurisé · Paiement NOKASH (Mobile Money et carte) actif.':'Production en direct · Registre sécurisé · Paiement en ligne non connecté (virement bancaire actif).')}
const words=()=>I.locale==='en'
 ?{on:'ENABLED',off:'DISABLED',units:'rooms',unset:'Room count not set',toggle:'Guests can order',count:'Number of rooms',save:'Save',saved:'Building updated.',booking:'Online booking, per night',request:'Online booking, per month',closed:'Guests cannot order',opened:'Guests can book by the month. The team confirms, then the guest pays by Mobile Money.',confirmOff:'Guests will no longer be able to order from this residence. Existing reservations are kept. Continue?'}
 :{on:'ACTIVÉE',off:'DÉSACTIVÉE',units:'chambres',unset:'Nombre de chambres non défini',toggle:'Les clients peuvent commander',count:'Nombre de chambres',save:'Enregistrer',saved:'Résidence mise à jour.',booking:'Réservation en ligne à la nuit',request:'Réservation en ligne au mois',closed:'Les clients ne peuvent pas commander',opened:'Les clients réservent au mois. L’équipe confirme, puis le client paie par Mobile Money.',confirmOff:'Les clients ne pourront plus commander dans cette résidence. Les réservations existantes sont conservées. Continuer ?'};
async function loadPortfolio(){if(page!=='portfolio')return;try{const data=await api('/properties');data.properties.forEach(p=>drawProperty(p,data.can_edit))}catch(err){showToast(err.message)}}
function drawProperty(p,canEdit){const card=$(`[data-property="${p.code}"]`);if(!card)return;const w=words(),body=card.lastElementChild;$(':scope > span',body).textContent=p.enabled?w.on:w.off;
 const blurb=$(':scope > p:not(.property-units)',body);if(blurb&&p.billing==='monthly')blurb.hidden=p.enabled;
 $('.property-control',body)?.remove();const box=document.createElement('div');box.className='property-control';
 const mode=!p.enabled?w.closed:p.billing==='nightly'?w.booking:w.request;
 const summary=`<p class="property-units"><strong>${p.units?esc(p.units)+' '+esc(w.units):esc(w.unset)}</strong> · ${esc(mode)}</p>`;
 const form=!canEdit?'':`<form data-property-form="${esc(p.code)}"><label class="property-switch"><input name="enabled" type="checkbox" role="switch"${p.enabled?' checked':''}><span>${esc(w.toggle)}</span></label><label>${esc(w.count)}<input name="units" type="number" inputmode="numeric" min="0" max="99" step="1" required value="${esc(p.units)}"></label><button type="submit" class="studio-primary">${esc(w.save)}</button><p class="property-error" role="alert"></p></form>`;
 box.innerHTML=summary+(p.enabled&&p.billing==='monthly'?`<p>${esc(w.opened)}</p>`:'')+form;body.append(box);
 $('form',box)?.addEventListener('submit',async e=>{e.preventDefault();const f=e.currentTarget,button=$('button',f),error=$('.property-error',f),enabled=f.elements.enabled.checked;error.textContent='';if(p.enabled&&!enabled&&!confirm(words().confirmOff))return;button.disabled=true;
  try{const result=await api('/properties',{method:'POST',body:{code:p.code,enabled,units:Number(f.elements.units.value)}});drawProperty(result.property,true);showToast(words().saved)}catch(err){error.textContent=err.message;button.disabled=false}});
}
async function refresh(){loadPortfolio();document.dispatchEvent(new CustomEvent('studio:refresh'));try{state=await api('/snapshot');draw();$$('[data-api-state]').forEach(x=>x.textContent=t('CONNECTÉ'));const banner=$('[data-connection-banner]');if(banner){banner.className='connection-banner ok';banner.textContent=liveBanner()}}catch(err){const banner=$('[data-connection-banner]');if(banner){banner.className='connection-banner error';banner.textContent=err.message;}$$('[data-api-state]').forEach(x=>x.textContent=t('HORS LIGNE'));if(err.code===401)location.replace('/studio/')}}
function openReceiptModal(idOrRef){
  const b=(state?.bookings||[]).find(x=>x.id==idOrRef||x.reference===idOrRef);
  if(!b)return showToast(t('Réservation introuvable.'));
  const charges=(state?.charges||[]).filter(c=>c.booking_id==b.id||c.reference===b.reference);
  const start=new Date(b.checkin+'T00:00:00Z'),end=new Date(b.checkout+'T00:00:00Z');
  const n=Math.max(1,Math.round((end-start)/86400000))||1;
  const monthlyStay=b.property==='EBENE'||b.property==='AMARA';
  const quantity=monthlyStay?Math.max(1,(end.getUTCFullYear()-start.getUTCFullYear())*12+end.getUTCMonth()-start.getUTCMonth()):n;
  const baseRate=40000;
  const stayAmount=b.estimate_xaf!=null&&Number(b.estimate_xaf)>0?Number(b.estimate_xaf):(n*baseRate);
  const unitRate=Math.round(stayAmount/quantity);
  const discountVal=Number(b.discount_xaf)||0;
  const discountNote=discountVal>0?`<small style="display:block;color:#059669;">Remise appliquée : -${money(discountVal)}</small>`:'';
  const chargesTotal=charges.reduce((sum,c)=>sum+(Number(c.amount_xaf)||0),0);
  const grandTotal=stayAmount+chargesTotal;
  const todayStr=state?.today||new Intl.DateTimeFormat('en-CA',{timeZone:'Africa/Douala'}).format(new Date());

  const paidNk=(state?.payments||[]).find(p=>(p.booking_id==b.id||p.booking_reference===b.reference)&&p.state==='paid');
  const payLabel=paidNk?('NOKASH '+opLabel(paidNk.payment_method)+(paidNk.provider_transaction_id?' · '+paidNk.provider_transaction_id:'')):t('En attente (paiement en ligne / Réception)');
  const paidAmt=paidNk?Math.min(grandTotal,Number(paidNk.amount_xaf)||grandTotal):0;
  const balanceDue=Math.max(0,grandTotal-paidAmt);

  const chargeRows=charges.length?charges.map(c=>`
    <tr style="border-bottom:1px solid #e2e8f0;">
      <td style="padding:6px 8px;">${esc(c.label||t('Service complémentaire'))}</td>
      <td style="padding:6px 8px;text-align:center;">1</td>
      <td style="padding:6px 8px;text-align:right;">${money(c.amount_xaf)}</td>
      <td style="padding:6px 8px;text-align:right;"><strong>${money(c.amount_xaf)}</strong></td>
    </tr>`).join(''):'';

  const receiptHtml=`
    <div class="printable-receipt" id="printable-receipt" style="background:#fff;color:#0f172a;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px;">
        <div style="display:flex;align-items:center;gap:12px;">
          <img src="/experience/assets/original-sci-logo.png" alt="SCI Blue Ocean" style="height:48px;width:auto;object-fit:contain;" />
          <div>
            <h2 style="margin:0;font-size:15pt;font-family:Georgia,serif;color:#0f172a;letter-spacing:0.02em;">SCI BLUE OCEAN</h2>
            <p style="margin:2px 0;font-size:8.5pt;color:#475569;">Résidence Hôtelière ${esc(residenceName(b).replace('Résidence ',''))} · Bonapriso, Douala, Cameroun</p>
            <small style="color:#64748b;font-size:8pt;">Service Réception & Facturation · Paiement NOKASH</small>
          </div>
        </div>
        <div style="text-align:right;">
          <span style="display:inline-block;padding:3px 8px;background:#0f172a;color:#fff;border-radius:4px;font-size:8pt;font-weight:700;letter-spacing:0.06em;">REÇU OFFICIEL DE SÉJOUR</span>
          <div style="font-size:12pt;font-weight:700;color:#0f172a;margin-top:4px;">N° ${esc(b.reference)}</div>
          <small style="color:#64748b;font-size:8pt;">Date : ${esc(todayStr)}</small>
        </div>
      </div>
      <hr style="border:none;border-top:1.5px solid #0f172a;margin:10px 0;" />
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px;font-size:9pt;">
        <div style="background:#f8fafc;padding:10px;border-radius:6px;border:1px solid #e2e8f0;">
          <span style="font-size:7.5pt;text-transform:uppercase;color:#64748b;font-weight:700;letter-spacing:0.05em;">Informations Client</span>
          <p style="margin:4px 0 2px;font-weight:700;color:#0f172a;font-size:10.5pt;">${esc(b.guest)}</p>
          <p style="margin:2px 0;color:#334155;">Tél : <strong>${esc(b.phone||'Non renseigné')}</strong></p>
          <p style="margin:2px 0;color:#334155;">E-mail : ${esc(b.email||'—')}</p>
          ${b.identity_number?`<p style="margin:2px 0;color:#334155;">Pièce : ${esc(b.identity_type||'ID')} ${esc(b.identity_number)}</p>`:''}
        </div>
        <div style="background:#f8fafc;padding:10px;border-radius:6px;border:1px solid #e2e8f0;">
          <span style="font-size:7.5pt;text-transform:uppercase;color:#64748b;font-weight:700;letter-spacing:0.05em;">Détails du Séjour</span>
          <p style="margin:4px 0 2px;font-weight:700;color:#0f172a;font-size:10.5pt;">${esc(roomDisplay(b.room_number)||residenceName(b))}</p>
          <p style="margin:2px 0;color:#334155;">Arrivée : <strong>${esc(b.checkin)}</strong> (14:00)</p>
          <p style="margin:2px 0;color:#334155;">Départ : <strong>${esc(b.checkout)}</strong> (12:00)</p>
          <p style="margin:2px 0;color:#334155;">Durée : <strong>${quantity} ${monthlyStay?'mois':'nuits'}</strong> · ${b.guests||1} personne(s)</p>
        </div>
      </div>
      <table style="width:100%;border-collapse:collapse;margin-bottom:12px;font-size:9pt;">
        <thead>
          <tr style="background:#f1f5f9;border-bottom:1.5px solid #cbd5e1;">
            <th style="padding:6px 8px;text-align:left;">Désignation</th>
            <th style="padding:6px 8px;text-align:center;">Qté / ${monthlyStay?'Mois':'Nuits'}</th>
            <th style="padding:6px 8px;text-align:right;">Prix Unit. (XAF)</th>
            <th style="padding:6px 8px;text-align:right;">Total (XAF)</th>
          </tr>
        </thead>
        <tbody>
          <tr style="border-bottom:1px solid #e2e8f0;">
            <td style="padding:6px 8px;">Hébergement - ${esc(residenceName(b))}${discountNote}</td>
            <td style="padding:6px 8px;text-align:center;">${quantity}</td>
            <td style="padding:6px 8px;text-align:right;">${money(unitRate)}</td>
            <td style="padding:6px 8px;text-align:right;"><strong>${money(stayAmount)}</strong></td>
          </tr>
          ${chargeRows}
          <tr style="border-top:1.5px solid #0f172a;font-weight:700;background:#f8fafc;">
            <td colspan="3" style="padding:8px;text-align:right;font-size:9.5pt;">TOTAL FACTURÉ :</td>
            <td style="padding:8px;text-align:right;font-size:10.5pt;color:#0f172a;">${money(grandTotal)}</td>
          </tr>
          ${paidNk?`
          <tr style="font-weight:700;background:#f8fafc;">
            <td colspan="3" style="padding:4px 8px;text-align:right;color:#059669;">RÈGLEMENT VALIDÉ (${esc(payLabel)}) :</td>
            <td style="padding:4px 8px;text-align:right;color:#059669;">${money(paidAmt)}</td>
          </tr>`:`
          <tr style="font-weight:700;background:#f8fafc;">
            <td colspan="3" style="padding:4px 8px;text-align:right;color:#b45309;">STATUT RÈGLEMENT :</td>
            <td style="padding:4px 8px;text-align:right;color:#b45309;">${esc(payLabel)}</td>
          </tr>`}
          <tr style="font-weight:700;background:#f8fafc;border-bottom:1px solid #cbd5e1;">
            <td colspan="3" style="padding:4px 8px;text-align:right;color:${balanceDue>0?'#0f172a':'#64748b'};">SOLDE RESTANT DÛ :</td>
            <td style="padding:4px 8px;text-align:right;color:${balanceDue>0?'#0f172a':'#64748b'};">${money(balanceDue)}</td>
          </tr>
        </tbody>
      </table>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:14px;padding-top:10px;border-top:1px dashed #cbd5e1;font-size:8.5pt;">
        <div>
          <p style="margin:0 0 35px;color:#64748b;">Pour la Direction & Réception :</p>
          <p style="margin:0;font-weight:700;color:#0f172a;">SCI Blue Ocean · Cachet officiel</p>
        </div>
        <div style="text-align:right;">
          <p style="margin:0 0 35px;color:#64748b;">Signature du client :</p>
          <p style="margin:0;font-weight:700;color:#0f172a;">${esc(b.guest)}</p>
        </div>
      </div>
      <div class="receipt-print-actions" style="margin-top:16px;text-align:center;display:flex;justify-content:center;gap:10px;">
        <button type="button" class="studio-primary" data-action="print-receipt-dialog" style="padding:8px 18px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;gap:6px;">
          <svg aria-hidden="true" class="ui-icon" style="width:14px;height:14px;"><use href="/experience/assets/icons.svg#printer"></use></svg>
          Imprimer le reçu (A4)
        </button>
      </div>
    </div>`;

  const d=$('[data-dialog]');if(!d)return;
  $('[data-dialog-title]').textContent=t('Reçu officiel de séjour')+' · '+b.reference;
  $('[data-dialog-body]').innerHTML=receiptHtml;
  d.showModal();
}
function modal(title,content,onSubmit){const d=$('[data-dialog]');if(!d)return;const heading=$('[data-dialog-title]'),body=$('[data-dialog-body]');heading.textContent=t(title);body.innerHTML=content;const f=$('form',body);if(f)f.addEventListener('submit',async e=>{e.preventDefault();const obj=Object.fromEntries(new FormData(f).entries());const save=$('button[type=submit]',f);if(save)save.disabled=true;try{const out=await onSubmit(obj);if(out&&out.html){body.innerHTML=out.html;heading.textContent=t(out.title||title);$('[data-copy-link]',body)?.addEventListener('click',async ev=>{try{await navigator.clipboard.writeText(out.copy);ev.currentTarget.textContent=t('Copié')}catch{$('input[readonly]',body)?.select()}});await refresh();return}d.close();showToast('Enregistré dans la base des opérations.');await refresh()}catch(err){const error=$('.dialog-error',f);if(error)error.textContent=err.message;else showToast(err.message)}finally{if(save)save.disabled=false}});d.showModal()}
const field=(name,label,type='text',value='',required=true)=>`<label>${esc(t(label))}<input name="${name}" type="${type}" value="${esc(value)}" ${required?'required':''}></label>`;
const formWrap=(html)=>`<form class="stack-form">${html}<p class="dialog-error form-response" role="status"></p><button class="studio-primary" type="submit">${esc(en()?'Save':'Enregistrer')}</button></form>`;
function newBooking(){modal('Nouvelle demande de séjour',formWrap(residenceSelect()+field('guest','Nom du voyageur')+field('email','E-mail','email')+field('phone','Téléphone avec indicatif international','tel')+field('checkin','Arrivée','date')+`<div data-nightly>${field('checkout','Départ','date')}</div><div data-monthly hidden><label>${esc(en()?'Length of stay (months)':'Durée (mois)')}<input name="months" type="number" min="1" max="12" value="1"></label></div>`+`<fieldset class="identity-options"><legend>${esc(t('Pièce d’identité'))}</legend><label><input type="radio" name="identity_type" value="CNI" required> CNI</label><label><input type="radio" name="identity_type" value="PASSPORT" required> ${esc(t('Passeport'))}</label></fieldset>`+field('identity_number','Numéro de CNI ou de passeport')+field('guests','Nombre de voyageurs','number','2')),async f=>{const monthly=f.property!=='MIAGUE';const body={...f,property:f.property.toLowerCase(),guests:Number(f.guests)};if(monthly){delete body.checkout;body.months=Number(f.months)}else delete body.months;await api('/booking/create',{method:'POST',body})});
 const form=$('[data-dialog-body] form');const switchTerm=()=>{const monthly=form.elements.property.value!=='MIAGUE';$('[data-nightly]',form).hidden=monthly;$('[data-monthly]',form).hidden=!monthly;form.elements.checkout.required=!monthly;form.elements.months.required=monthly};form.elements.property.addEventListener('change',switchTerm);switchTerm()}
function newTask(){modal('Nouvelle tâche de préparation',formWrap(residenceSelect()+field('room','Chambre ou espace concerné','text','')+field('title','Description de la tâche')),async f=>api('/task/create',{method:'POST',body:f}))}
function newMaintenance(){modal('Signaler une intervention',formWrap(residenceSelect()+field('room','Chambre ou espace concerné','text','')+field('title','Intervention')+`<label>${esc(t('Priorité'))}<select name="priority"><option value="normal">${esc(t('Normale'))}</option><option value="low">${esc(t('Faible'))}</option><option value="urgent">${esc(t('Urgente'))}</option></select></label>`),async f=>api('/maintenance/create',{method:'POST',body:f}))}
function addCharge(){const options=(state?.bookings||[]).filter(x=>['confirmed','checked_in','checked_out'].includes(x.status)).map(x=>`<option value="${x.id}">${esc(x.reference)} — ${esc(x.guest)}</option>`).join('');if(!options)return showToast('Confirmez une réservation avant de saisir une charge.');modal('Ajouter une charge au folio',formWrap(`<label>${esc(t('Réservation'))}<select name="booking_id">${options}</select></label>`+field('label','Libellé','text',t('Service complémentaire'))+field('amount_xaf','Montant XAF (sans encaissement)','number','5000')),async f=>api('/folio/charge',{method:'POST',body:{...f,booking_id:Number(f.booking_id),amount_xaf:Number(f.amount_xaf)}}))}
async function writeAction(btn){const action=btn.dataset.write;
 if(action==='settle')return showToast('Encaissement en ligne non connecté.');
 const id=Number(btn.dataset.id);if(!id)return;const types={confirm:'booking/transition',cancel:'booking/transition',checkin:'booking/transition',checkout:'booking/transition'};const isBooking=action in types;const isTask=action.startsWith('task-'),isMaintenance=action.startsWith('maintenance-');if(!isBooking&&!isTask&&!isMaintenance)return;const selectedRoom=action==='confirm'?$(`[data-room-select="${id}"]`)?.value||'':'';if(action==='confirm'&&!selectedRoom)return showToast('Choisir une chambre');const risky=['cancel','checkout'].includes(action);if(risky&&!confirm(t('Confirmer cette opération ?')))return;const currentBooking=(state?.bookings||[]).find(x=>x.id==id);const today=state?.today||new Intl.DateTimeFormat('en-CA',{timeZone:'Africa/Douala'}).format(new Date());const early=action==='checkin'&&currentBooking&&today&&currentBooking.checkin>today;if(early&&!confirm(I.locale==='en'?`The arrival date is in the future (${currentBooking.checkin}). Confirm early check-in?`:`La date d’arrivée est future (${currentBooking.checkin}). Confirmer le check-in anticipé ?`))return;btn.disabled=true;try{let endpoint,payload;if(isBooking){endpoint='/booking/transition';payload={id,action,...(action==='confirm'?{room_number:selectedRoom}:{}),...(early?{early_checkin_confirmed:true}:{})}}else if(isTask){endpoint='/task/update';payload={id,status:action.slice(5)}}else{endpoint='/maintenance/update';payload={id,status:action.slice(12)}}await api(endpoint,{method:'POST',body:payload});showToast(action==='checkin'&&early?'Check-in anticipé enregistré.':'Transition enregistrée. Aucun paiement réel exécuté.');await refresh()}catch(err){if(action==='checkin'&&(err.message||'').includes('explicit confirmation')){if(confirm(I.locale==='en'?'This reservation has a future arrival date. Do you want to confirm early check-in?':'Cette réservation est prévue pour une date ultérieure. Confirmer le check-in anticipé ?')){try{await api('/booking/transition',{method:'POST',body:{id,action:'checkin',early_checkin_confirmed:true}});showToast('Check-in anticipé enregistré.');await refresh();return;}catch(retryErr){showToast(retryErr.message);}}}else{showToast(err.message);}}finally{btn.disabled=false}}
function nokashPayin(){const opts=(state?.bookings||[]).filter(x=>['confirmed','checked_in'].includes(x.status)&&!(state.payments||[]).some(p=>p.booking_id===x.id&&['paid','pending'].includes(p.state))).map(x=>`<option value="${x.id}">${esc(x.reference)} — ${esc(x.guest)}</option>`).join('');if(!opts)return showToast('Aucune réservation confirmée à encaisser.');const test=state.payment_gateway?.integration_mode?field('test_amount_xaf','Montant test XAF (200–1000, mode intégration)','number','',false):'';modal('Encaisser via NOKASH',formWrap(`<label>${esc(t('Réservation'))}<select name="booking_id">${opts}</select></label>`+field('phone','Numéro Mobile Money','tel','')+`<label>${esc(t('Opérateur'))}<select name="payment_method"><option value="">Auto</option><option value="MTN_MOMO">MTN MoMo</option><option value="ORANGE_MONEY">Orange Money</option>${state.payment_gateway?.card_enabled?'<option value="I_CARD">Carte bancaire (lien de paiement)</option>':''}</select></label>`+test),async f=>{const card=f.payment_method==='I_CARD';const body={booking_id:Number(f.booking_id),phone:card?'':f.phone,payment_method:f.payment_method};if(f.test_amount_xaf)body.test_amount_xaf=Number(f.test_amount_xaf);const r=await api('/payments/nokash/payin',{method:'POST',body});if(card&&r.payment_url){const u=esc(r.payment_url);return{title:'Lien de paiement par carte',copy:r.payment_url,html:`<p>${esc(t('Envoyez ce lien au client : il règle sur la page sécurisée NOKASH. La réservation passe en payé dès que NOKASH confirme.'))}</p><input readonly value="${u}" aria-label="${esc(t('Lien de paiement par carte'))}" style="width:100%"><p><a href="${u}" target="_blank" rel="noopener noreferrer">${esc(t('Ouvrir la page de paiement sécurisée'))}</a></p><div class="dialog-actions"><button type="button" class="studio-primary" data-copy-link>${esc(t('Copier le lien'))}</button></div>`}}});const sel=$('[data-dialog-body] select[name=payment_method]'),ph=$('[data-dialog-body] input[name=phone]');if(sel&&ph){const sync=()=>{const card=sel.value==='I_CARD';ph.required=!card;ph.disabled=card;ph.closest('label').hidden=card};sel.addEventListener('change',sync);sync()}}

function nokashPayout(){modal('Envoyer un payout NOKASH',formWrap(field('phone','Numéro bénéficiaire','tel','')+`<label>${esc(t('Opérateur'))}<select name="payment_method"><option value="MTN_MOMO">MTN MoMo</option><option value="ORANGE_MONEY">Orange Money</option></select></label>`+field('amount_xaf','Montant XAF','number','500')+field('reason','Motif (remboursement, etc.)','text','')),async f=>{await api('/payments/nokash/payout',{method:'POST',body:{phone:f.phone,payment_method:f.payment_method,amount_xaf:Number(f.amount_xaf),reason:f.reason}})})}

function changePassword(){const label=(name,text)=>`<label>${esc(text)}<input name="${name}" type="password" required ${name==='current_password'?'autocomplete="current-password"':'minlength="16" autocomplete="new-password"'}></label>`;modal(en()?'Change my password':'Changer mon mot de passe',formWrap(label('current_password',en()?'Current password':'Mot de passe actuel')+label('new_password',en()?'New password (16 characters minimum)':'Nouveau mot de passe (16 caractères minimum)')+label('repeat_password',en()?'Repeat the new password':'Répétez le nouveau mot de passe')),async f=>{if(f.new_password!==f.repeat_password)throw Error(en()?'The two new passwords differ.':'Les deux nouveaux mots de passe diffèrent.');const r=await api('/account/password',{method:'POST',body:{current_password:f.current_password,new_password:f.new_password}});session.csrf=r.csrf})}

async function nokashBalance(){const slot=$('[data-nokash-balance]');try{const r=await api('/payments/nokash/balance');const b=r.balance||{};if(slot){slot.hidden=false;slot.textContent=t('Solde NOKASH')+' : '+money(b.totalBalance)}}catch(err){showToast(err.message)}}

async function nokashSync(body){try{const r=await api('/payments/nokash/sync',{method:'POST',body});showToast((r.intent?.state||r.payout?.state)==='paid'?'Paiement confirmé.':'Statut actualisé.');await refresh()}catch(err){showToast(err.message)}}

function dateStamp(){const date=$('[data-date-now]');if(date)date.textContent=new Intl.DateTimeFormat(I.dateLocale,{timeZone:'Africa/Douala',day:'2-digit',month:'short',year:'numeric'}).format(new Date());const time=$('[data-local-time]');if(time)time.textContent='Douala · '+new Intl.DateTimeFormat(I.dateLocale,{timeZone:'Africa/Douala',hour:'2-digit',minute:'2-digit'}).format(new Date())}
async function login(){const form=$('[data-studio-login]');if(!form)return;form.addEventListener('submit',async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(form));const out=$('[data-form-response]');const button=$('button[type=submit]',form);button.disabled=true;out.textContent='Vérification de la session locale…';try{const r=await api('/login',{method:'POST',body:data});session={csrf:r.csrf};location.href='/studio/dashboard/'}catch(err){out.textContent=err.message}finally{button.disabled=false}})}
async function studio(){if(page==='login')return login();try{session=await api('/me');if(!session.views.includes(page)){location.replace('/studio/dashboard/');return;}}catch{location.replace('/studio/');return;}
function sessionLabels(){const roleLabel=$('[data-role-label]');if(roleLabel)roleLabel.textContent=t(({reception:'Réception',manager:'Direction',housekeeping:'Housekeeping',finance:'Finance',maintenance:'Maintenance',owner:'Propriétaire'})[session.role]||'Personnel');$$('[data-current-scope]').forEach(x=>x.textContent=t('Site :')+' '+('SCI Blue Ocean'));}
sessionLabels();
$$('[data-need-view]').forEach(x=>{x.hidden=!session.views.includes(x.dataset.needView)});

// Pages whose functions are intentionally unavailable cannot present active controls.
if(!['reception','manager'].includes(session.role))$$('[data-action="new-booking"]').forEach(x=>x.hidden=true);
if(!['housekeeping','manager'].includes(session.role))$$('[data-action="new-task"]').forEach(x=>x.hidden=true);
if(!['maintenance','manager','reception'].includes(session.role))$$('[data-action="new-maintenance"]').forEach(x=>x.hidden=true);
if(session.role==='finance'||session.role==='manager'){$('[data-table="folios"]')?.closest('.studio-panel')?.querySelector('.panel-heading')?.insertAdjacentHTML('beforeend',`<button class="studio-primary" data-action="add-charge">${esc(t('+ Charge'))}</button>`);}
const shell=$('.studio-shell');const sidebar=$('.studio-sidebar');
if(sidebar&&!$('[data-sidebar-close]',sidebar)){sidebar.insertAdjacentHTML('afterbegin',`<button type="button" class="sidebar-close-btn" data-sidebar-close aria-label="${esc(t('Fermer le menu'))}">×</button>`);}
const isMobile=()=>window.innerWidth<=1024;
const setSidebar=(collapsed)=>{
  if(isMobile()){sidebar?.classList.toggle('mobile-open',!collapsed);}
  else{shell?.classList.toggle('sidebar-collapsed',collapsed);localStorage.setItem('blueocean-sidebar-collapsed',collapsed?'true':'false');}
};
if(!isMobile()&&localStorage.getItem('blueocean-sidebar-collapsed')==='true'){setSidebar(true);}
$('[data-studio-menu]')?.addEventListener('click',()=>{
  const isHidden=isMobile()?!sidebar?.classList.contains('mobile-open'):shell?.classList.contains('sidebar-collapsed');
  setSidebar(!isHidden);
});
$('[data-sidebar-close]')?.addEventListener('click',()=>setSidebar(true));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('[data-dialog]')?.open&&isMobile()&&sidebar?.classList.contains('mobile-open')){setSidebar(true);$('[data-studio-menu]')?.focus();}});
document.addEventListener('click',e=>{if(isMobile()&&sidebar?.classList.contains('mobile-open')&&!e.target.closest('.studio-sidebar')&&!e.target.closest('[data-studio-menu]')){setSidebar(true);}});
$('[data-dialog-close]')?.addEventListener('click',()=>$('[data-dialog]')?.close());
$('[data-dialog]')?.addEventListener('click',e=>{if(e.target.hasAttribute('data-dialog'))e.target.close()});
document.addEventListener('click',async e=>{const day=e.target.closest('[data-calendar-date]');if(day){showOccupiedDate(day.dataset.calendarDate);return}const write=e.target.closest('[data-write]');if(write){await writeAction(write);return}const control=e.target.closest('[data-action]');if(!control)return;switch(control.dataset.action){case 'print-report':window.print();return;case 'print-booking-receipt':openReceiptModal(control.dataset.id||control.dataset.ref);return;case 'print-receipt-dialog':document.body.classList.add('printing-receipt');window.print();setTimeout(()=>document.body.classList.remove('printing-receipt'),500);return;case 'refresh':return refresh();case 'new-booking':return newBooking();case 'new-task':return newTask();case 'new-maintenance':return newMaintenance();case 'add-charge':return addCharge();case 'change-password':return changePassword();case 'nokash-payin':return nokashPayin();case 'nokash-payout':return nokashPayout();case 'nokash-balance':return nokashBalance();case 'sync-payment':return nokashSync({booking_id:Number(control.dataset.booking)});case 'sync-payout':return nokashSync({payout_id:Number(control.dataset.payout)});case 'month-prev':month.setMonth(month.getMonth()-1);return renderCalendar(state?.calendar_bookings||state?.bookings||[]);case 'month-next':month.setMonth(month.getMonth()+1);return renderCalendar(state?.calendar_bookings||state?.bookings||[]);case 'logout':try{await api('/logout',{method:'POST',body:{}})}finally{location.href='/studio/'};}});
$('[data-filter-search]')?.addEventListener('input',draw);$('[data-filter-status]')?.addEventListener('change',draw);
document.addEventListener('studio:localechange',event=>{loadPortfolio();sessionLabels();dateStamp();draw();const banner=$('[data-connection-banner]');if(banner?.classList.contains('ok'))banner.textContent=liveBanner();$$('[data-api-state]').forEach(x=>x.textContent=t(state?'CONNECTÉ':'HORS LIGNE'));const charge=$('[data-action="add-charge"]');if(charge)charge.textContent=t('+ Charge');if($('[data-dialog]')?.open)window.StudioI18n?.translateDynamic($('[data-dialog]'),event.detail.previous);});
const signout=$('[data-action="logout"]');if(signout&&!$('[data-password-button]')){signout.insertAdjacentHTML('beforebegin',`<button type="button" class="signout" data-action="change-password" data-password-button>${esc(en()?'Password':'Mot de passe')}</button>`)}
const calendarTools=$('.calendar-tools');if(calendarTools){calendarTools.insertAdjacentHTML('afterbegin',`<select data-calendar-residence aria-label="${en()?'Residence':'Résidence'}">${RESIDENCES.map(([code,name])=>`<option value="${code}">${esc(name)}</option>`).join('')}</select>`);$('[data-calendar-residence]').addEventListener('change',e=>{calendarResidence=e.target.value;renderCalendar(state?.calendar_bookings||[])})}
document.addEventListener('studio:localechange',()=>{const b=$('[data-password-button]');if(b)b.textContent=en()?'Password':'Mot de passe'});
dateStamp();await refresh();document.dispatchEvent(new CustomEvent('studio:ready',{detail:{api,modal,formWrap,showToast,esc,session}}));}
studio().catch(err=>{console.error(err);showToast(t('Erreur Studio :')+' '+err.message)});
})();
