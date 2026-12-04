/* Blue Ocean Guest V3: explicit locale-specific templates; no text replacements. */
(()=>{'use strict';
const lang=document.documentElement.lang==='en'?'en':'fr';
document.addEventListener('click',event=>{const link=event.target.closest('a[href]');if(!link)return;const dest=new URL(link.href,location.href);if(dest.origin===location.origin&&dest.pathname==='/studio/'){try{localStorage.setItem('bo_studio_locale',lang)}catch{}}});
const L={fr:{date:'Veuillez sélectionner des dates valides (1 à 180 nuits).',error:'La connexion au service de réservation est indisponible. Aucune demande n’a été envoyée.',sent:'Demande enregistrée. Référence',copy:'Copier la référence',copied:'Référence copiée',pending:'En attente de confirmation',confirmed:'Confirmée',status:'Statut',price:'Montant indicatif',payment:'Paiement',unavailable:'Aucune chambre Miague n’est libre pour ces dates.',onlyInterest:'Projet en construction : inscription d’intérêt seulement.',interestSent:'Votre intérêt a été enregistré dans notre registre.',contactSent:'Message enregistré dans notre registre.',request:'Poursuivre la demande',view:'Voir la résidence',money:'FCFA',availability:'Disponibilité à confirmer par l’équipe.',unconnected:'Demande en attente de confirmation par notre équipe.',after:'Une fois votre demande confirmée par notre équipe, vous pourrez régler votre séjour par Mobile Money (MTN MoMo ou Orange Money).',checkout:'Accéder au paiement sécurisé',noCharge:'Encaissement en ligne non connecté. Aucun compte n’est débité.',noFake:'Encaissement en ligne non connecté. Contactez la résidence pour organiser le règlement.',noMatch:'Aucune demande trouvée avec cette référence et cet e-mail.',nights:'nuits',from:'Dès'},
 en:{date:'Choose valid dates (1–180 nights).',error:'The reservation service is unavailable. No booking request was sent.',sent:'Request saved. Reference',copy:'Copy reference',copied:'Reference copied',pending:'Awaiting confirmation',confirmed:'Confirmed',status:'Status',price:'Indicative amount',payment:'Payment',unavailable:'No Miague rooms are available for these dates.',onlyInterest:'Under construction: expression of interest only.',interestSent:'Your interest was saved in our register.',contactSent:'Your message was saved in our register.',request:'Continue with request',view:'Explore property',money:'FCFA',availability:'Final availability is confirmed by the team.',unconnected:'Your request needs confirmation from our team.',after:'Once our team confirms your request, you can pay for your stay using Mobile Money (MTN MoMo or Orange Money).',checkout:'Open secure checkout',noCharge:'Online payments are not connected. No account is charged.',noFake:'Online payments are not connected. Contact the property to arrange payment.',noMatch:'No request matches that reference and email.',nights:'nights',from:'From'}}[lang];
const q=(s,p=document)=>p.querySelector(s),qa=(s,p=document)=>[...p.querySelectorAll(s)];
const cash=x=>`${Number(x||0).toLocaleString(lang==='fr'?'fr-FR':'en-US')} FCFA`;
const get=(form,name)=>form?.elements.namedItem(name)?.value?.trim()||'';
const url=(path)=>'/experience/'+(lang==='en'?'en/':'')+path;
const xss=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const QS=params=>new URLSearchParams(params).toString();
// The API returns server messages in English; show only known, localized messages.
const publicErrors={
 'A valid phone number is required':['Veuillez saisir un numéro de téléphone valide, avec l’indicatif du pays.','Please enter a valid phone number, including the country code.'],
 'Valid guest name and email required':['Veuillez saisir un nom et une adresse e-mail valides.','Please enter a valid name and email address.'],
 'Valid guest name and email are required':['Veuillez saisir un nom et une adresse e-mail valides.','Please enter a valid name and email address.'],
 'Invalid check-in/check-out date format':['Veuillez saisir des dates valides.','Please enter valid dates.'],
 'Dates must be YYYY-MM-DD':['Veuillez saisir des dates valides.','Please enter valid dates.'],
 'Check-in date cannot be in the past':['La date d’arrivée ne peut pas être passée.','The check-in date cannot be in the past.'],
 'Arrival date must be today or later':['La date d’arrivée doit être aujourd’hui ou plus tard.','The check-in date must be today or later.'],
 'Choose a stay of 1 to 180 nights':['Choisissez un séjour de 1 à 180 nuits.','Choose a stay of 1 to 180 nights.'],
 'Length of stay must be 1–180 nights':['Choisissez un séjour de 1 à 180 nuits.','Choose a stay of 1 to 180 nights.'],
 'Guests must be between 1 and 6':['Choisissez entre 1 et 6 voyageurs.','Choose between 1 and 6 guests.'],
 'Guests must be an integer':['Choisissez un nombre entier de voyageurs.','Choose a whole number of guests.'],
 'Dates unavailable in demo inventory':['Aucune chambre n’est disponible pour ces dates.','No rooms are available for these dates.'],
 'No room is available for these months':['Aucune chambre n’est libre pour cette période.','No room is free for this period.'],
 'Choose a stay of 1 to 12 months':['Choisissez une durée de 1 à 12 mois.','Choose a stay of 1 to 12 months.'],
 'Booking is currently closed for this residence':['Les réservations sont actuellement fermées pour cette résidence.','Booking is currently closed for this residence.'],
 'This residence is not accepting requests yet':['Cette résidence n’accepte pas encore de demandes.','This residence is not accepting requests yet.'],
 'Only future residences accept interest':['Sélectionnez une résidence en développement.','Select a residence under development.'],
 'Message too short':['Veuillez saisir un message plus détaillé.','Please enter a longer message.'],
 'No matching request':['Aucune demande ne correspond à cette référence et cet e-mail.','No request matches this reference and email.'],
 'Too many requests':['Trop de demandes. Veuillez réessayer plus tard.','Too many requests. Please try again later.'],
 'Request identifier already used for different booking details':['Les détails ont changé. Vérifiez-les avant de réessayer.','Your details have changed. Check them before retrying.'],
  'A payment is already pending; check its status before trying again':['Un paiement est déjà en attente. Vérifiez son statut avant de réessayer.','A payment is already pending. Check its status before trying again.'],
  'Booking is already paid':['Cette réservation est déjà réglée.','This booking is already paid.'],
  'Reservation must be confirmed before payment can start':['Le paiement s’ouvre après confirmation de la réservation par notre équipe.','Payment opens after our team confirms the reservation.'],
  'Online payments are not connected':['Le paiement en ligne est momentanément indisponible. Veuillez réessayer ou contacter la réception.','Online payment is temporarily unavailable. Please try again or contact reception.'],
  'Phone must be a valid Cameroon mobile number (2376XXXXXXXX)':['Saisissez un numéro mobile camerounais valide (6XX XX XX XX).','Enter a valid Cameroon mobile number (6XX XX XX XX).'],
  'Unable to detect Cameroon Mobile Money operator; specify MTN_MOBILEMONEY':['Choisissez MTN ou Orange Money.','Choose MTN or Orange Money.'],
  'Unable to detect Cameroon Mobile Money operator; specify MTN_MOMO or ORANGE_MONEY':['Choisissez MTN ou Orange Money.','Choose MTN or Orange Money.'],
  'Card payment is not available':['Le paiement par carte n’est pas disponible pour le moment.','Card payment is not available right now.'],
  'Payment provider error':['Le fournisseur de paiement est indisponible. Réessayez dans quelques minutes.','The payment provider is unavailable. Please try again in a few minutes.']
};
window.BOPublicError=(message,status)=>{const known=publicErrors[message];if(known)return known[lang==='fr'?0:1];if(status===429)return lang==='fr'?'Trop de demandes. Veuillez réessayer plus tard.':'Too many requests. Please try again later.';if(status>=400&&status<500)return lang==='fr'?'Vérifiez les informations saisies et réessayez.':'Check the information entered and try again.';return lang==='fr'?'Le service est indisponible. Veuillez réessayer.':'The service is unavailable. Please try again.';};
const statusLabels={pending:['En attente','Pending'],confirmed:['Confirmée','Confirmed'],checked_in:['En séjour','Checked in'],checked_out:['Séjour terminé','Checked out'],cancelled:['Annulée','Cancelled'],awaiting_payment:['En attente de paiement','Awaiting payment'],paid:['Payé','Paid'],not_initiated:['Non initié','Not initiated'],failed:['Échec','Failed'],canceled:['Annulé','Canceled'],timeout:['Délai dépassé','Timed out']};
const fmtDay=iso=>{const d=new Date(String(iso)+'T00:00:00Z');return isNaN(d)?String(iso??''):d.toLocaleDateString(lang==='fr'?'fr-FR':'en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'})};
const span=(a,b)=>`${fmtDay(a)} → ${fmtDay(b)}`;
const guestsText=n=>n==null?'—':`${n} ${lang==='fr'?(+n===1?'voyageur':'voyageurs'):(+n===1?'guest':'guests')}`;
const ICON={building:'<path d="M5 20.5V5a1.5 1.5 0 0 1 1.500-1.500h7A1.500 1.500 0 0 1 15 5v15.500M15 9h2.500A1.500 1.500 0 0 1 19 10.500v10M3 20.500h18"/>',calendar:'<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.500 10h17M8 3v4M16 3v4"/>',users:'<circle cx="9" cy="8.500" r="3.200"/><path d="M3 20c.5-3.200 3-5 6-5s5.500 1.800 6 5"/>',shield:'<path d="M12 3.200 4.500 6v5.500c0 4.600 3.100 8 7.500 9.300 4.400-1.300 7.500-4.700 7.500-9.300V6L12 3.200Z"/>',tag:'<path d="M3.500 12.200V4.500a1 1 0 0 1 1-1h7.700l8.300 8.300a1.500 1.500 0 0 1 0 2.100l-6.400 6.4a1.500 1.500 0 0 1-2.100 0L3.500 12.200Z"/>',wallet:'<rect x="3.500" y="8" width="17" height="12" rx="2.500"/><path d="M4 7.500A2.500 2.500 0 0 1 6.500 5H18v3M16 14h2.500"/>'};
const row=(icon,html)=>`<p class="bo-row"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${ICON[icon]}</svg><span>${html}</span></p>`;
const residence=code=>({EBENE:'Résidence Ebène',AMARA:'Résidence Amara'})[code]||'Résidence Miague';
const localizedStatus=value=>{const pair=statusLabels[value];return pair?pair[lang==='fr'?0:1]:(lang==='fr'?'Non disponible':'Unavailable')};
function nights(a,b){const start=new Date(a+'T00:00:00Z'),end=new Date(b+'T00:00:00Z');const n=Math.round((end-start)/86400000);if(!Number.isFinite(n)||n<1||n>180||start<new Date(new Date().toISOString().slice(0,10)+'T00:00:00Z'))throw Error(L.date);return n;}
function result(form,html,error=false){const el=q('[data-form-result]',form);if(el){el.classList.toggle('error',error);el.innerHTML=html;}else{const toast=q('[data-toast]');if(toast){toast.textContent=html.replace(/<[^>]+>/g,'');toast.hidden=false;setTimeout(()=>toast.hidden=true,6500)}}}
async function api(path,options={}){const res=await fetch('/api/booking'+path,{credentials:'same-origin',headers:{'Content-Type':'application/json'},cache:'no-store',...options});let data;try{data=await res.json()}catch{throw Error(L.error)}if(!res.ok)throw Error(window.BOPublicError(data.error,res.status));return data;}
const toggle=q('[data-menu-toggle]');const mobile=q('#mobile-nav');toggle?.addEventListener('click',()=>{const show=mobile.hasAttribute('hidden');mobile.toggleAttribute('hidden',!show);toggle.setAttribute('aria-expanded',String(show));});
qa('details.locale').forEach(d=>{document.addEventListener('click',e=>{if(!d.contains(e.target))d.removeAttribute('open')});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&d.open){d.open=false;d.querySelector('summary')?.focus()}})});
const param=new URLSearchParams(location.search); const today=new Date().toISOString().slice(0,10);
qa('input[type=date]').forEach(i=>{
  i.min=today;i.max='2099-12-31';
  if(param.has(i.name)&&/^\d{4}-\d\d-\d\d$/.test(param.get(i.name)))i.value=param.get(i.name);
  if(i.name==='checkin'){
    i.addEventListener('change',()=>{
      const form=i.closest('form');
      const checkout=form?.elements.namedItem('checkout');
      if(checkout&&i.value){
        checkout.min=i.value;
        if(checkout.value&&checkout.value<=i.value){
          checkout.value=new Date(Date.parse(i.value+'T00:00:00Z')+86400000).toISOString().slice(0,10);
          checkout.dispatchEvent(new Event('input',{bubbles:true}));
          checkout.dispatchEvent(new Event('change',{bubbles:true}));
        }
      }
    });
  }
  i.addEventListener('input',()=>{
    if(i.value&&i.value.length>10){
      const parts=i.value.split('-');
      if(parts[0]&&parts[0].length>4){parts[0]=parts[0].slice(0,4);i.value=parts.join('-');}
    }
  });
});
qa('.sf-field').forEach(field=>{
  field.style.cursor='pointer';
  field.addEventListener('click',e=>{
    const input=field.querySelector('input,select');
    if(input&&e.target!==input&&!e.target.closest('label')){
      input.focus();
      if(typeof input.showPicker==='function')try{input.showPicker();}catch{}
    }
  });
});
qa('select[name=property],select[name=guests]').forEach(s=>{if(param.has(s.name)&&[...s.options].some(o=>o.value===param.get(s.name)))s.value=param.get(s.name)});
qa('[data-search-bar]').forEach(f=>{f.addEventListener('submit',e=>{try{nights(get(f,'checkin'),get(f,'checkout'))}catch(err){e.preventDefault();result(f,xss(err.message),true)}})});
qa('[data-filter]').forEach(b=>b.addEventListener('click',()=>{qa('[data-filter]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));qa('[data-filter-grid] .property-card').forEach(card=>{card.hidden=b.dataset.filter!=='all'&&card.dataset.status!==b.dataset.filter;card.style.display=card.hidden?'none':'';})}));
const quotes=q('[data-stay-quote]');function quote(form){if(!quotes)return;try{const n=nights(get(form,'checkin'),get(form,'checkout'));quotes.textContent=`${n} ${L.nights} × ${cash(40000)} = ${cash(n*40000)}`;}catch{quotes.textContent=L.availability;}}
const book=q('[data-guest-booking]');
function saveGuestContext(reference,email){try{sessionStorage.setItem('bo_guest_context',JSON.stringify({reference,email,expires:Date.now()+600000}));}catch{}}
function consumeGuestContext(form){try{const raw=sessionStorage.getItem('bo_guest_context');sessionStorage.removeItem('bo_guest_context');if(!raw)return false;const data=JSON.parse(raw);if(data.expires<Date.now()||typeof data.reference!=='string'||typeof data.email!=='string')return false;form.elements.namedItem('reference').value=data.reference;form.elements.namedItem('email').value=data.email;return true;}catch{return false;}}
if(book){
 const submit=q('button[type=submit]',book);let attempt=null,saved=false,submitting=false,quoteState='empty';
 const syncSubmit=()=>{submit.disabled=saved||submitting||quoteState==='unavailable';};
 const payload=()=>({property:'miague',checkin:get(book,'checkin'),checkout:get(book,'checkout'),guests:+get(book,'guests'),guest:get(book,'guest'),email:get(book,'email'),phone:get(book,'phone')});
 ['checkin','checkout','guests'].forEach(key=>{if(param.has(key))book.elements.namedItem(key).value=param.get(key)});
 book.addEventListener('bo:quote-state',event=>{quoteState=event.detail.state;book.dataset.available=quoteState==='available'?'yes':quoteState==='unavailable'?'no':quoteState;syncSubmit();});
 book.addEventListener('input',event=>{if(event.target.matches('input,select')){if(saved){saved=false;result(book,'');}if(['checkin','checkout','guests'].includes(event.target.name)){quoteState='checking';book.dataset.available='checking';}syncSubmit();}});
 quote(book);syncSubmit();
 book.addEventListener('submit',async event=>{
   event.preventDefault();if(saved||submitting)return;submitting=true;syncSubmit();
   try{
     nights(get(book,'checkin'),get(book,'checkout'));
     if(!book.elements.namedItem('ack').checked)throw Error(lang==='fr'?'Veuillez accepter les conditions de la demande.':'Please accept the booking request terms.');
     const data=payload(),fingerprint=JSON.stringify(data);
     if(!attempt||attempt.fingerprint!==fingerprint)attempt={id:crypto.randomUUID(),fingerprint};
     const live=await api('/public/quote?'+QS({property:'miague',checkin:data.checkin,checkout:data.checkout,guests:data.guests}));
     if(!live.available){quoteState='unavailable';book.dataset.available='no';throw Error(L.unavailable);}
     quoteState='available';book.dataset.available='yes';
     const answer=await api('/public/request',{method:'POST',body:JSON.stringify({...data,request_id:attempt.id})});
     saveGuestContext(answer.reference,data.email);saved=true;
     result(book,`<div><strong>${L.sent}: <code>${xss(answer.reference)}</code></strong></div>
<p>${L.pending} · ${xss(span(data.checkin,data.checkout))} · ${xss(guestsText(data.guests))}</p>
<p>${L.price}: ${cash(answer.estimate_xaf)}</p>
<p>${L.after}</p>
<div style="margin:16px 0;display:flex;flex-wrap:wrap;gap:10px;">
<a class="button primary" href="${url('manage/?reference='+encodeURIComponent(answer.reference)+'&email='+encodeURIComponent(data.email))}" data-track-booking>${lang==='fr'?'Suivre ma demande':'Track my request'}</a>
<button type="button" class="button outline" data-copy="${xss(answer.reference)}">${L.copy}</button>
<button type="button" class="button outline" data-action="print-customer-voucher" style="display:inline-flex;align-items:center;gap:6px;"><svg class="icon" aria-hidden="true" style="stroke:currentColor;fill:none;width:15px;height:15px;"><use href="/experience/assets/icons.svg#printer"></use></svg>${lang==='fr'?'Imprimer le reçu':'Print voucher'}</button>
</div>`);
     book.dataset.available='submitted';
   }catch(error){result(book,xss(error.message),true);}finally{submitting=false;syncSubmit();}
 });
 book.addEventListener('click',async event=>{const button=event.target.closest('[data-copy]');if(!button)return;try{await navigator.clipboard.writeText(button.dataset.copy);button.textContent=L.copied}catch{button.textContent=button.dataset.copy}});
}
const monthly=q('[data-monthly-booking]');
if(monthly){
 const M=lang==='fr'?{pick:'Choisissez vos dates pour voir le montant et la disponibilité.',loading:'Vérification des disponibilités…',month:'mois',months:'mois',total:'Montant indicatif',left:(n,t)=>`${n} chambre(s) disponible(s) sur ${t}.`,none:'Aucune chambre n’est libre pour cette période.',closed:'Les réservations sont actuellement fermées pour cette résidence.',ack:'Veuillez accepter les conditions de la demande.',confirm:'Départ'}:{pick:'Choose your dates to see the amount and availability.',loading:'Checking availability…',month:'month',months:'months',total:'Indicative amount',left:(n,t)=>`${n} of ${t} rooms available.`,none:'No room is free for this period.',closed:'Booking is currently closed for this residence.',ack:'Please accept the booking request terms.',confirm:'Check-out'};
 const out=q('[data-monthly-quote]'),submit=q('button[type=submit]',monthly);let serial=0,attempt=null,busy=false,saved=false;
 const data=()=>({property:get(monthly,'property'),checkin:get(monthly,'checkin'),months:+get(monthly,'months'),guests:+get(monthly,'guests')});
 const quoteFor=d=>api('/public/quote?'+QS(d));
 const blockedText=live=>live.booking_enabled===false?M.closed:M.none;
 async function refresh(){
  const turn=++serial,d=data();
  if(!d.property||!d.checkin){out.textContent=M.pick;return}
  out.textContent=M.loading;
  try{const live=await quoteFor(d);if(turn!==serial)return;
   out.innerHTML=`<div class="bo-quote-dates">${xss(span(live.checkin,live.checkout))}</div><div class="bo-quote-line"><span>${live.months} ${live.months===1?M.month:M.months} × ${cash(live.monthly_rate_xaf)}</span></div><div class="bo-quote-total"><span>${M.total}</span><strong>${cash(live.total_estimate_xaf)}</strong></div><p class="bo-room-availability">${live.available?xss(M.left(live.available_rooms,live.room_count)):xss(blockedText(live))}</p>`;
  }catch(err){if(turn===serial)out.textContent=err.message}
 }
 if(param.has('months')){const m=monthly.elements.namedItem('months');if([...m.options].some(o=>o.value===param.get('months')))m.value=param.get('months')}
 monthly.addEventListener('change',e=>{if(['property','checkin','months','guests'].includes(e.target.name)){saved=false;submit.disabled=false;refresh()}});
 monthly.addEventListener('submit',async e=>{
  e.preventDefault();if(busy||saved)return;busy=true;submit.disabled=true;
  try{
   if(!monthly.elements.namedItem('ack').checked)throw Error(M.ack);
   const body={...data(),guest:get(monthly,'guest'),email:get(monthly,'email'),phone:get(monthly,'phone')},fingerprint=JSON.stringify(body);
   if(!attempt||attempt.fingerprint!==fingerprint){
    const live=await quoteFor(data());if(!live.available)throw Error(blockedText(live));
    attempt={id:crypto.randomUUID(),fingerprint};
   }
   const answer=await api('/public/request',{method:'POST',body:JSON.stringify({...body,request_id:attempt.id})});
   saveGuestContext(answer.reference,body.email);saved=true;
   result(monthly,`<div><strong>${L.sent}: <code>${xss(answer.reference)}</code></strong></div><p>${L.pending} · ${xss(span(answer.checkin,answer.checkout))}</p><p>${L.price}: ${cash(answer.estimate_xaf)}</p><p>${L.after}</p><div style="margin:16px 0;display:flex;flex-wrap:wrap;gap:10px;"><a class="button primary" href="${url('manage/?reference='+encodeURIComponent(answer.reference)+'&email='+encodeURIComponent(body.email))}">${lang==='fr'?'Suivre ma demande':'Track my request'}</a></div>`);
  }catch(err){result(monthly,xss(err.message),true)}finally{busy=false;submit.disabled=saved}
 });
 refresh();
}
async function lookup(form){const reference=get(form,'reference'),email=get(form,'email');const data=await api('/public/lookup',{method:'POST',body:JSON.stringify({reference,email})});return data.booking;}
const manage=q('[data-booking-lookup]');manage?.addEventListener('submit',async e=>{
  e.preventDefault();
  try{
    const b=await lookup(manage);
    result(manage,`<strong class="bo-ref">${xss(b.reference)}</strong>${row('building',xss(residence(b.property)))}
${row('calendar',`${xss(span(b.checkin,b.checkout))} · ${xss(guestsText(b.guests))}`)}
${row('shield',`${L.status}: <strong>${xss(localizedStatus(b.status))}</strong>`)}
${row('tag',`${L.price}: <strong>${cash(b.estimate_xaf)}</strong>`)}
${row('wallet',`${L.payment}: ${b.payment?.state?xss(localizedStatus(b.payment.state)):(lang==='fr'?'Non initié':'Not initiated')}`)}
<div style="margin:16px 0;display:flex;flex-wrap:wrap;gap:10px;">
<button type="button" class="button outline" data-action="print-customer-voucher" style="display:inline-flex;align-items:center;gap:6px;"><svg class="icon" aria-hidden="true" style="stroke:currentColor;fill:none;width:15px;height:15px;"><use href="/experience/assets/icons.svg#printer"></use></svg>${lang==='fr'?'Imprimer le bon de séjour':'Print stay voucher'}</button>
<a class="button primary" href="${url('payment/?reference='+encodeURIComponent(b.reference)+'&email='+encodeURIComponent(get(manage,'email')))}">${lang==='fr'?'Payer / suivre le paiement':'Pay / track payment'}</a>
</div>`);
  }catch(err){result(manage,xss(err.message),true)}
});
document.addEventListener('click',e=>{const btn=e.target.closest('[data-action="print-customer-voucher"]');if(btn)window.print();});
if(manage){
  if(param.has('reference')&&param.has('email')){
    manage.elements.namedItem('reference').value=param.get('reference');
    manage.elements.namedItem('email').value=param.get('email');
    manage.requestSubmit();
  } else if(consumeGuestContext(manage)){
    manage.requestSubmit();
  }
}
const pay=q('[data-payment-lookup]');
if(pay){
  const T=lang==='fr'?{mm:'Mobile Money',pay:'Payer',op:'Opérateur',phone:'Numéro Mobile Money',check:'Vérifier le statut',wait:'En attente de votre validation sur le téléphone. Ne fermez pas cette page.',paid:'Paiement confirmé',paidMsg:'Votre paiement a été vérifié par notre serveur.',failed:'Paiement non abouti',retry:'Vous pouvez relancer un nouveau paiement.',tx:'Référence NOKASH',amount:'Montant à régler',print:'Imprimer le reçu',live:'Paiement en ligne actif',test:'Mode intégration',off:'Paiement en ligne indisponible',notyet:'Le paiement s’ouvre après confirmation de votre réservation par notre équipe.',sending:'Envoi de la demande…',checking:'Vérification…',next:'Prochain contrôle possible dans',sec:'s',reasons:{FAILED:'Échec',CANCELED:'Annulé',TIMEOUT:'Délai dépassé'},hint:'Opérateur détecté automatiquement, modifiable.',card:'Carte bancaire',cardPay:'Payer par carte',how:'Mode de paiement',cardNote:'Vous saisissez votre carte sur la page sécurisée NOKASH, jamais sur ce site. Visa et Mastercard.',cardWait:'Finalisez le paiement sur la page sécurisée. Cette page se met à jour dès que NOKASH confirme.',cardOpen:'Ouvrir la page de paiement sécurisée',cardOpenBlocked:'La page de paiement ne s’est pas ouverte automatiquement : utilisez le bouton ci-dessous.'}:{mm:'Mobile Money',pay:'Pay',op:'Operator',phone:'Mobile Money number',check:'Check status',wait:'Waiting for your approval on the phone. Keep this page open.',paid:'Payment confirmed',paidMsg:'Your payment was verified by our server.',failed:'Payment did not complete',retry:'You can start a new payment.',tx:'NOKASH reference',amount:'Amount due',print:'Print receipt',live:'Online payment active',test:'Integration mode',off:'Online payment unavailable',notyet:'Payment opens after our team confirms your reservation.',sending:'Sending request…',checking:'Checking…',next:'Next check possible in',sec:'s',reasons:{FAILED:'Failed',CANCELED:'Canceled',TIMEOUT:'Timed out'},hint:'Operator detected automatically, editable.',card:'Bank card',cardPay:'Pay by card',how:'Payment method',cardNote:'You enter your card on the secure NOKASH page, never on this site. Visa and Mastercard.',cardWait:'Complete the payment on the secure page. This page updates as soon as NOKASH confirms.',cardOpen:'Open the secure payment page',cardOpenBlocked:'The payment page did not open automatically: use the button below.'};
  const gw=q('[data-gateway-status]');
  fetch('/api/booking/health',{cache:'no-store'}).then(r=>r.json()).then(h=>{if(!gw)return;const g=h.payment_gateway||{};gw.textContent=g.enabled?(g.integration_mode?T.test:T.live):T.off;gw.dataset.state=g.enabled?'on':'off';}).catch(()=>{if(gw)gw.textContent=T.off;});
  let pollTimer=null,ctx=null,op='MTN_MOMO',current=null,mode='momo';
  const safeUrl=u=>/^https:\/\/[^\s"'<>]+$/.test(String(u||''))?u:'';
  const MTN=/^(?:237)?6(5[0-4]\d{6}|7\d{7}|8[0-4]\d{6})$/,ORANGE=/^(?:237)?6(40\d{6}|5[5-9]\d{6}|8[5-9]\d{6}|9\d{7})$/;
  const digits=v=>String(v||'').replace(/\D+/g,'');
  const detect=v=>{const d=digits(v);return MTN.test(d)?'MTN_MOMO':ORANGE.test(d)?'ORANGE_MONEY':''};
  const chip=state=>`<span class="bo-pay-chip is-${xss(state)}">${xss(localizedStatus(state)||state)}</span>`;
  function stopPoll(){if(pollTimer){clearInterval(pollTimer);pollTimer=null}}
  function startPoll(){stopPoll();pollTimer=setInterval(()=>check(false),35000)}
  async function check(manual){
    if(!ctx)return;const note=q('[data-pay-note]',pay);if(manual&&note)note.textContent=T.checking;
    try{const d=await api('/public/nokash/status',{method:'POST',body:JSON.stringify(ctx)});
      if(d.next_poll_in_seconds&&manual&&note)note.textContent=`${T.next} ${d.next_poll_in_seconds}${T.sec}`;
      current.payment=d.intent;draw();
      if(d.final)stopPoll();
    }catch(err){if(note)note.textContent=err.message}
  }
  function draw(){
    const b=current,p=b.payment||{state:'not_initiated'},st=p.state;
    let html=`<strong class="bo-ref">${xss(b.reference)}</strong>${row('building',xss(residence(b.property)))}${row('calendar',xss(span(b.checkin,b.checkout)))}${row('shield',`${L.status}: ${xss(localizedStatus(b.status))} · ${chip(st)}`)}${row('tag',`${T.amount}: <strong>${cash(b.payable_xaf)}</strong>`)}`;
    if(st==='paid'){html+=`<div class="bo-pay-panel is-paid" role="status"><strong>${T.paid}</strong><p>${T.paidMsg}</p><p>${T.tx}: <code>${xss(p.provider_transaction_id)}</code></p><button type="button" class="button outline" data-action="print-customer-voucher">${T.print}</button></div>`}
    else if(st==='pending'&&p.payment_method==='I_CARD'){const link=safeUrl(p.checkout_url);html+=`<div class="bo-pay-panel" role="status"><strong>${T.card}</strong><p>${T.cardWait}</p>${link?`<a class="button primary" href="${xss(link)}" target="_blank" rel="noopener noreferrer" data-pay-open>${T.cardOpen}</a>`:''}<p>${T.tx}: <code>${xss(p.provider_transaction_id)}</code></p><div class="bo-pay-actions"><button type="button" class="button outline" data-pay-check>${T.check}</button></div><p class="quiet" data-pay-note></p></div>`}
    else if(st==='pending'){const ussd=p.payment_method==='ORANGE_MONEY'?'#150#':'*126#';html+=`<div class="bo-pay-panel" role="status"><strong>${T.wait}</strong><div class="bo-ussd-box">${xss(ussd)}</div><p>${T.tx}: <code>${xss(p.provider_transaction_id)}</code></p><div class="bo-pay-actions"><button type="button" class="button primary" data-pay-check>${T.check}</button></div><p class="quiet" data-pay-note></p></div>`}
    else if(b.can_pay){
      const bad=['failed','canceled','timeout'].includes(st);
      const cardOn=!!b.payment_gateway?.card_enabled;if(!cardOn)mode='momo';
      const err=bad?`<p class="bo-pay-error"><strong>${T.failed}</strong>${p.status_reason?' · '+xss(p.status_reason):''}. ${T.retry}</p>`:'';
      const tabs=cardOn?`<div class="bo-op-grid" role="group" aria-label="${T.how}"><button type="button" class="bo-op-btn" data-mode="momo" aria-pressed="${mode==='momo'}">${T.mm}</button><button type="button" class="bo-op-btn" data-mode="card" aria-pressed="${mode==='card'}">${T.card}</button></div>`:`<strong>${T.mm}</strong>`;
      if(mode==='card'){html+=`<div class="bo-pay-panel"${bad?' data-bad':''}>${err}${tabs}<p class="quiet">${T.cardNote}</p><div class="bo-pay-actions"><button type="button" class="button primary" data-pay-card>${T.cardPay} ${cash(b.payable_xaf)}</button></div><p class="quiet" data-pay-note></p></div>`}
      else{html+=`<div class="bo-pay-panel"${bad?' data-bad':''}>${err}${tabs}<div class="bo-op-grid" role="group" aria-label="${T.op}"><button type="button" class="bo-op-btn" data-op="MTN_MOMO" aria-pressed="${op==='MTN_MOMO'}">MTN MoMo</button><button type="button" class="bo-op-btn" data-op="ORANGE_MONEY" aria-pressed="${op==='ORANGE_MONEY'}">Orange Money</button></div><label>${T.phone}<input data-pay-phone type="tel" inputmode="tel" autocomplete="tel" placeholder="6XX XX XX XX" value="${xss(b.phone_hint||'')}"></label><p class="quiet">${T.hint}</p><div class="bo-pay-actions"><button type="button" class="button primary" data-pay-submit>${T.pay} ${cash(b.payable_xaf)} · ${T.mm}</button></div><p class="quiet" data-pay-note></p></div>`}
    } else if(['pending','confirmed'].includes(b.status)===false&&st==='not_initiated'){html+=`<p>${T.notyet}</p>`}
    else if(b.status==='pending'){html+=`<p>${T.notyet}</p>`}
    result(pay,html);
    const phoneEl=q('[data-pay-phone]',pay);if(phoneEl){const auto=detect(phoneEl.value);if(auto){op=auto;qa('[data-op]',pay).forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.op===op)))}}
    if(st==='pending')startPoll();else stopPoll();
  }
  pay.addEventListener('input',e=>{if(e.target.matches('[data-pay-phone]')){const a=detect(e.target.value);if(a){op=a;qa('[data-op]',pay).forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.op===op)))}}});
  pay.addEventListener('click',async e=>{
    const m=e.target.closest('[data-mode]');if(m){mode=m.dataset.mode;draw();return}
    const o=e.target.closest('[data-op]');if(o){op=o.dataset.op;qa('[data-op]',pay).forEach(x=>x.setAttribute('aria-pressed',String(x===o)));return}
    if(e.target.closest('[data-pay-check]')){check(true);return}
    const card=e.target.closest('[data-pay-card]');
    if(card){
      const note=q('[data-pay-note]',pay);card.disabled=true;if(note)note.textContent=T.sending;
      const tab=window.open('about:blank','_blank');
      try{
        const d=await api('/public/nokash/payin',{method:'POST',body:JSON.stringify({...ctx,payment_method:'I_CARD'})});
        const link=safeUrl(d.payment_url);current.payment=d.intent;current.can_pay=false;
        if(tab&&link){tab.opener=null;tab.location.href=link}else if(tab){tab.close()}
        draw();
        if(!tab||!link){const n=q('[data-pay-note]',pay);if(n)n.textContent=T.cardOpenBlocked}
      }catch(err){if(tab)tab.close();if(note)note.textContent=err.message;card.disabled=false}
      return;
    }
    const go=e.target.closest('[data-pay-submit]');if(!go)return;
    const note=q('[data-pay-note]',pay),phone=q('[data-pay-phone]',pay)?.value||'';go.disabled=true;if(note)note.textContent=T.sending;
    try{const d=await api('/public/nokash/payin',{method:'POST',body:JSON.stringify({...ctx,phone,payment_method:op})});current.payment=d.intent;current.can_pay=false;draw()}
    catch(err){if(note)note.textContent=err.message;go.disabled=false}
  });
  pay.addEventListener('submit',async e=>{
    e.preventDefault();stopPoll();
    try{const b=await lookup(pay);ctx={reference:get(pay,'reference'),email:get(pay,'email')};current=b;draw()}
    catch(err){result(pay,xss(err.message),true)}
  });
  if(param.has('reference')&&param.has('email')){pay.elements.namedItem('reference').value=param.get('reference');pay.elements.namedItem('email').value=param.get('email');pay.requestSubmit();}
  else if(consumeGuestContext(pay)){pay.requestSubmit();}
}
const interest=q('[data-interest-form]');interest?.addEventListener('submit',async e=>{e.preventDefault();const b=q('button[type=submit]',interest);b.disabled=true;try{const data=await api('/public/interest',{method:'POST',body:JSON.stringify({property:get(interest,'property'),guest:get(interest,'guest'),email:get(interest,'email'),movein:get(interest,'movein'),message:get(interest,'message')})});result(interest,`${L.interestSent} <strong>${xss(data.reference)}</strong>`);interest.reset()}catch(err){result(interest,xss(err.message),true)}finally{b.disabled=false}});
const contact=q('[data-contact]');contact?.addEventListener('submit',async e=>{e.preventDefault();const b=q('button[type=submit]',contact);b.disabled=true;try{const data=await api('/public/contact',{method:'POST',body:JSON.stringify({guest:get(contact,'guest'),email:get(contact,'email'),reason:get(contact,'reason'),message:get(contact,'message'),website:get(contact,'website')})});result(contact,`${L.contactSent} <strong>${xss(data.reference)}</strong>`);contact.reset()}catch(err){result(contact,xss(err.message),true)}finally{b.disabled=false}});
const selectedStay={};for(const key of ['checkin','checkout','guests'])if(param.has(key))selectedStay[key]=param.get(key);if(Object.keys(selectedStay).length)qa('a[href]').forEach(a=>{const target=new URL(a.href,location.href);if(target.origin===location.origin&&(/\/stays\/miague\/$/.test(target.pathname)||/\/booking\/$/.test(target.pathname))){for(const [key,value]of Object.entries(selectedStay))target.searchParams.set(key,value);a.href=target.pathname+target.search;}});
const searchResults=q('[data-search-results]');if(searchResults&&param.has('checkin')&&param.has('checkout')){const a=param.get('checkin'),b=param.get('checkout'),selected=param.get('property')||'all';try{const n=nights(a,b);const cards=qa('.property-card',searchResults);cards.forEach(card=>{if(selected!=='all'&&!card.querySelector('h3')?.textContent.toLowerCase().includes(selected==='miague'?'miague':selected)){card.hidden=true;card.style.display='none';}const p=q('.property-copy>p',card);if(p&&card.dataset.status==='active')p.textContent=`${n} ${L.nights} · ${L.availability}`;const btn=q('.round-link',card);if(btn&&card.dataset.status==='active')btn.href=url('booking/?'+QS({checkin:a,checkout:b,guests:param.get('guests')||2}))});const count=q('.results-title>span');if(count)count.textContent=String(cards.filter(card=>!card.hidden).length).padStart(2,'0');api('/public/quote?'+QS({checkin:a,checkout:b,guests:param.get('guests')||1,property:'miague'})).then(data=>{const card=q('.property-card[data-status=active]',searchResults);if(card&&data.available){const p=q('.property-copy>p',card);if(p)p.textContent=`${data.nights} ${L.nights} · ${cash(data.total_estimate_xaf)} · ${L.availability}`;}if(!data.available){const card=q('.property-card[data-status=active]',searchResults);if(card){card.classList.add('unavailable');q('.property-copy>p',card).textContent=L.unavailable;q('.round-link',card).href=url('stays/miague/')}}}).catch(()=>{const p=document.createElement('p');p.className='info-note';p.textContent=L.unconnected;searchResults.prepend(p)});}catch(err){searchResults.innerHTML=`<p class="info-note">${xss(err.message)}</p>`}}
const dialog=q('[data-gallery-dialog]');qa('[data-lightbox]').forEach(b=>b.addEventListener('click',()=>{if(dialog){q('img',dialog).src=b.dataset.lightbox;dialog.showModal()}}));q('[data-close-dialog]')?.addEventListener('click',()=>dialog?.close());dialog?.addEventListener('click',e=>{if(e.target===dialog)dialog.close()});
})();

/* Follow the owner's switch on public pages. The server enforces it; static copy
   stays as the fallback when the service is unreachable. */
(()=>{'use strict';
const all=(s,r=document)=>[...r.querySelectorAll(s)];
const en=document.documentElement.lang.startsWith('en');
const here=slug=>location.pathname.includes('/stays/'+slug+'/');
const retext=(el,value)=>{const node=[...el.childNodes].reverse().find(n=>n.nodeType===3&&n.textContent.trim());if(node)node.textContent=' '+value};
// style.display, because layout CSS overrides the hidden attribute on forms and buttons.
const closeOff=(el,message)=>{el.style.display='none';const p=document.createElement('p');p.className='info-note';p.setAttribute('role','status');p.dataset.bookingClosed='';p.textContent=message;el.before(p)};
function flags(slug,label,active){all('article.property-card').filter(c=>c.querySelector(`a[href$="/stays/${slug}/"]`)).forEach(card=>{card.dataset.status=active?'active':'planned';all('.property-flag',card).forEach(x=>{x.textContent=label;x.classList.toggle('planned',!active);x.classList.toggle('active',active)})})}
fetch('/api/booking/public/properties',{headers:{Accept:'application/json'},cache:'no-store'}).then(r=>r.ok?r.json():null).then(data=>{
 const rows=data?.properties||[];
 rows.forEach(p=>{const slug=p.code.toLowerCase();
  if(p.billing==='nightly'){
   all('p').filter(x=>!x.children.length&&x.textContent.includes('Miague')).forEach(x=>{x.textContent=x.textContent.replace(/\d+ (chambres|rooms)/,p.units+' $1')});
   if(p.enabled)return;
   const message=en?'Booking for Résidence Miague is currently closed.':'Les réservations pour la Résidence Miague sont actuellement fermées.';
   all('[data-guest-booking], [data-search-bar]').forEach(f=>closeOff(f,message));
   flags(slug,en?'Booking closed':'Réservation fermée',false);return}
  const monthlyForm=document.querySelector('[data-monthly-booking]');
  if(!p.enabled){
   const message=en?`${p.name} is not accepting requests yet.`:`${p.name} n’accepte pas encore de demandes.`;
   monthlyForm?.elements.property.querySelector(`option[value="${slug}"]`)?.remove();
   if(here(slug))all('.booking-panel a.button').forEach(a=>closeOff(a,message));return}
  const label=(en?'Now open':'Ouverte')+' · '+p.units+' '+(en?'rooms':'chambres');
  const note=en?`${p.name} is open with ${p.units} rooms. Book by the month and pay by Mobile Money once the team confirms.`:`${p.name} est ouverte avec ${p.units} chambres. Réservez au mois et payez par Mobile Money après confirmation par l’équipe.`;
  flags(slug,label,true);
  all('article.property-card').filter(c=>c.querySelector(`a[href$="/stays/${slug}/"]`)).forEach(c=>{const copy=c.querySelector('.property-copy p');if(copy)copy.textContent=note});
  if(!here(slug))return;
  all('.booking-panel a.button').forEach(a=>{a.href='/experience/'+(en?'en/':'')+'booking/monthly/?property='+slug;retext(a,en?'Book this residence':'Réserver cette résidence');const first=[...a.childNodes].find(n=>n.nodeType===3&&n.textContent.trim());if(first)first.textContent=first.textContent.trim()+' '});
  all('.status.planned').forEach(x=>{x.textContent=label});
  const lead=document.querySelector('.property-head p');if(lead)lead.textContent=note;
  all('.room-capacity-note').forEach(x=>{x.hidden=true});
  all('.detail-note, .amenities li, .booking-panel p').forEach(x=>{if(/construction|development|développement/i.test(x.textContent))retext(x,x.matches('li')?label:note)});
 });
 const stayForm=document.querySelector('[data-monthly-booking]');
 if(stayForm&&rows.length){const select=stayForm.elements.property;
  if(!select.options.length)closeOff(stayForm,en?'Booking for these residences is not open yet.':'Les réservations pour ces résidences ne sont pas encore ouvertes.');
  else select.dispatchEvent(new Event('change',{bubbles:true}))}
 const interest=document.querySelector('[data-interest-form]');
 if(interest&&rows.length){const select=interest.elements.property;
  [...select.options].forEach(o=>{if(!rows.some(p=>p.code.toLowerCase()===o.value&&p.enabled))o.remove()});
  if(!select.options.length)closeOff(interest,en?'Requests for these residences are not open yet.':'Les demandes pour ces résidences ne sont pas encore ouvertes.')}
}).catch(()=>{});
})();
