/* Team and Settings pages. staff.js signs the user in, then hands over its helpers. */
(()=>{'use strict';
const I=()=>window.StudioI18n||{locale:'fr'};
const words=()=>I().locale==='en'?{
 team:'Staff accounts',add:'+ New account',user:'Username',role:'Role',state:'Status',actions:'Actions',active:'Active',disabled:'Disabled',you:'You',
 reset:'New password',disable:'Disable',enable:'Enable',changeRole:'Change role',password:'Password',generate:'Generate',copyNote:'Copy this password now and hand it over privately. It is not shown again.',minimum:'At least 16 characters.',
 confirmDisable:name=>`Disable ${name}? This person is signed out immediately.`,confirmEnable:name=>`Enable ${name} again?`,readOnly:'Only the owner can change accounts.',
 roles:{owner:'Owner',manager:'Manager',reception:'Reception',finance:'Finance',housekeeping:'Housekeeping',maintenance:'Maintenance'},
 can:{owner:'Staff accounts, building switches and overview',manager:'Reservations, rates, rooms, folios, payments',reception:'Reservations, check-in and check-out',finance:'Folios, payments and reports',housekeeping:'Room preparation tasks',maintenance:'Maintenance tickets'},
 rolesTitle:'What each role can do',
 services:'Services',api:'Operations service',connected:'Connected',payment:'NOKASH (Mobile Money / carte)',live:'Live payments',test:'Integration (test) mode: limited amounts',off:'Not connected',callback:'Payment notifications',set:'Configured',unset:'Not configured',
 data:'Records',bookings:'Reservations',payments:'Payment attempts',accounts:'Active accounts',buildings:'Buildings',open:'Open to guests',closed:'Closed to guests',rooms:'rooms',manage:'Manage buildings',
 security:'Sign-in security',blocked:n=>`${n} blocked address(es) after repeated wrong passwords.`,unblock:'Clear all sign-in blocks',unblocked:'Sign-in blocks cleared.',account:'My account',myPassword:'Change my password',loading:'Loading…'}
:{team:'Comptes du personnel',add:'+ Nouveau compte',user:'Identifiant',role:'Rôle',state:'État',actions:'Actions',active:'Actif',disabled:'Désactivé',you:'Vous',
 reset:'Nouveau mot de passe',disable:'Désactiver',enable:'Réactiver',changeRole:'Changer le rôle',password:'Mot de passe',generate:'Générer',copyNote:'Copiez ce mot de passe maintenant et transmettez-le en privé. Il ne sera plus affiché.',minimum:'16 caractères minimum.',
 confirmDisable:name=>`Désactiver ${name} ? Cette personne est déconnectée immédiatement.`,confirmEnable:name=>`Réactiver ${name} ?`,readOnly:'Seul le propriétaire peut modifier les comptes.',
 roles:{owner:'Propriétaire',manager:'Direction',reception:'Réception',finance:'Finance',housekeeping:'Housekeeping',maintenance:'Maintenance'},
 can:{owner:'Comptes du personnel, ouverture des résidences et synthèse',manager:'Réservations, tarifs, chambres, folios, paiements',reception:'Réservations, check-in et check-out',finance:'Folios, paiements et rapports',housekeeping:'Tâches de préparation',maintenance:'Tickets d’intervention'},
 rolesTitle:'Droits par rôle',
 services:'Services',api:'Service d’exploitation',connected:'Connecté',payment:'NOKASH (Mobile Money / carte)',live:'Paiements réels actifs',test:'Mode intégration (test) : montants limités',off:'Non connecté',callback:'Notifications de paiement',set:'Configurées',unset:'Non configurées',
 data:'Registre',bookings:'Réservations',payments:'Tentatives de paiement',accounts:'Comptes actifs',buildings:'Résidences',open:'Ouverte aux clients',closed:'Fermée aux clients',rooms:'chambres',manage:'Gérer les résidences',
 security:'Sécurité des connexions',blocked:n=>`${n} adresse(s) bloquée(s) après des mots de passe erronés répétés.`,unblock:'Lever tous les blocages',unblocked:'Blocages levés.',account:'Mon compte',myPassword:'Changer mon mot de passe',loading:'Chargement…'};

document.addEventListener('studio:ready',event=>{
 const ui=event.detail,page=document.body.dataset.studioPage,content=document.querySelector('[data-page-content]');
 if(!content||!['people','settings'].includes(page))return;
 const {esc,api,showToast}=ui;
 const panel=(eyebrow,title,body,action='')=>`<div class="studio-panel"><div class="panel-heading"><div><span>${esc(eyebrow)}</span><h2>${esc(title)}</h2></div>${action}</div>${body}</div>`;
 const row=(title,note,value)=>`<div class="integration-row"><div><strong>${esc(title)}</strong>${note?`<span>${esc(note)}</span>`:''}</div><b>${esc(value)}</b></div>`;
 const randomPassword=()=>{const chars='ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789-_';return [...crypto.getRandomValues(new Uint32Array(20))].map(n=>chars[n%chars.length]).join('')};
 const passwordField=w=>`<label>${esc(w.password)}<input name="password" type="text" minlength="16" maxlength="256" autocomplete="off" spellcheck="false" required></label><button type="button" class="cell-action" data-generate>${esc(w.generate)}</button><p>${esc(w.minimum)} ${esc(w.copyNote)}</p>`;
 const wireGenerate=()=>{const button=document.querySelector('[data-dialog] [data-generate]');button?.addEventListener('click',()=>{button.closest('form').elements.password.value=randomPassword()})};
 const roleSelect=(w,roles,current)=>`<label>${esc(w.role)}<select name="role">${roles.map(r=>`<option value="${esc(r)}"${r===current?' selected':''}>${esc(w.roles[r]||r)}</option>`).join('')}</select></label>`;
 let team=null,turn=0;

 async function drawTeam(){
  const mine=++turn,w=words();const data=await api('/users');if(mine!==turn)return;team=data;
  const rows=data.users.map(u=>{const self=u.id===data.me;const buttons=!data.can_edit?'—':self?esc(w.you):`<button type="button" class="cell-action" data-user-action="password" data-user="${u.id}">${esc(w.reset)}</button> <button type="button" class="cell-action" data-user-action="role" data-user="${u.id}">${esc(w.changeRole)}</button> <button type="button" class="cell-action" data-user-action="active" data-user="${u.id}">${esc(u.active?w.disable:w.enable)}</button>`;return `<tr><td><strong data-no-i18n>${esc(u.username)}</strong></td><td>${esc(w.roles[u.role]||u.role)}</td><td><span class="status-chip ${u.active?'confirmed':'cancelled'}">${esc(u.active?w.active:w.disabled)}</span></td><td>${buttons}</td></tr>`}).join('');
  content.innerHTML=panel('SCI BLUE OCEAN',w.team,`<div class="table-shell"><div class="table-scroll"><table data-table="users"><thead><tr><th scope="col">${esc(w.user)}</th><th scope="col">${esc(w.role)}</th><th scope="col">${esc(w.state)}</th><th scope="col">${esc(w.actions)}</th></tr></thead><tbody>${rows}</tbody></table></div></div>`,data.can_edit?`<button type="button" class="studio-primary" data-user-action="create">${esc(w.add)}</button>`:'')
   +(data.can_edit?'':`<p class="studio-hint">${esc(w.readOnly)}</p>`)
   +panel('SCI BLUE OCEAN',w.rolesTitle,`<div class="role-grid">${Object.keys(w.roles).map(r=>`<div><strong>${esc(w.roles[r])}</strong><span>${esc(w.can[r])}</span></div>`).join('')}</div>`);
 }

 async function drawSettings(){
  const mine=++turn,w=words();const s=await api('/system');if(mine!==turn)return;
  const gateway=!s.gateway.enabled?w.off:s.gateway.integration_mode?w.test:w.live;
  content.innerHTML=`<div class="settings-grid">${panel('SCI BLUE OCEAN',w.services,row(w.api,'',w.connected)+row(w.payment,'MTN MoMo · Orange Money',gateway)+row(w.callback,'',s.callback_configured?w.set:w.unset))}${panel('SCI BLUE OCEAN',w.buildings,s.residences.map(p=>row(p.name,`${p.units} ${w.rooms}`,p.enabled?w.open:w.closed)).join(''),`<a class="studio-primary" href="/studio/portfolio/">${esc(w.manage)}</a>`)}${panel('SCI BLUE OCEAN',w.data,row(w.bookings,'',s.counts.bookings)+row(w.payments,'',s.counts.payments)+row(w.accounts,'',s.counts.accounts))}${panel('SCI BLUE OCEAN',w.security,`<p class="studio-hint">${esc(w.blocked(s.counts.blocked_addresses))}</p>`,s.can_unblock?`<button type="button" class="studio-primary" data-unblock>${esc(w.unblock)}</button>`:'')}${panel('SCI BLUE OCEAN',w.account,'',`<button type="button" class="studio-primary" data-action="change-password">${esc(w.myPassword)}</button>`)}</div>`;
 }

 const draw=()=>(page==='people'?drawTeam():drawSettings()).catch(err=>showToast(err.message));

 content.addEventListener('click',async e=>{
  if(e.target.closest('[data-unblock]')){try{await api('/security/unblock',{method:'POST',body:{}});showToast(words().unblocked);await draw()}catch(err){showToast(err.message)}return}
  const button=e.target.closest('[data-user-action]');if(!button||!team)return;
  const w=words(),action=button.dataset.userAction,user=team.users.find(u=>String(u.id)===button.dataset.user);
  const send=body=>api('/users',{method:'POST',body});
  if(action==='create'){ui.modal(w.add,ui.formWrap(`<label>${esc(w.user)}<input name="username" required minlength="3" maxlength="254" autocomplete="off" spellcheck="false"></label>${roleSelect(w,team.roles,'reception')}${passwordField(w)}`),f=>send({action:'create',...f}));wireGenerate();return}
  if(action==='password'){ui.modal(`${w.reset} · ${user.username}`,ui.formWrap(passwordField(w)),f=>send({id:user.id,action:'password',password:f.password}));wireGenerate();return}
  if(action==='role'){ui.modal(`${w.changeRole} · ${user.username}`,ui.formWrap(roleSelect(w,team.roles,user.role)),f=>send({id:user.id,action:'role',value:f.role}));return}
  if(!confirm((user.active?w.confirmDisable:w.confirmEnable)(user.username)))return;
  button.disabled=true;try{await send({id:user.id,action:'active',value:!user.active});await draw()}catch(err){showToast(err.message);button.disabled=false}
 });
 document.addEventListener('studio:refresh',draw);
 document.addEventListener('studio:localechange',draw);
 draw();
});
})();
