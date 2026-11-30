/* SCI Blue Ocean — 200 XAF NOKASH Integration Quick Checkout */
(() => {
  'use strict';

  const COPY = {
    en: {
      eyebrow: 'NOKASH INTEGRATION · FIXED 200 XAF',
      titleStart: 'Quick Stay Checkout — ',
      titleEm: '200 FCFA Test',
      lead: 'Integration mode caps NOKASH transactions at 200–1,000 XAF. Complete your stay dates and guest details below to trigger a real 200 FCFA Mobile Money prompt.',
      gwChecking: 'Checking NOKASH gateway…',
      gwIntegration: 'NOKASH Integration · 200 XAF Active',
      gwLiveOnly: 'NOKASH Live Mode (200 XAF Test Disabled)',
      gwOffline: 'NOKASH Gateway Unavailable',
      formTitle: 'Stay & guest details',
      checkin: 'Check-in',
      checkout: 'Check-out',
      guests: 'Guests',
      guest1: '1 guest',
      guest2: '2 guests (Studio max)',
      fullName: 'Full Name',
      fullNamePh: 'e.g. Jean-Paul Mbarga',
      email: 'Email Address',
      emailPh: 'guest@example.com',
      phone: 'Mobile Money Number (Cameroon)',
      phoneHelp: 'Enter a Cameroon 6XX XX XX XX number (MTN MoMo or Orange Money).',
      operator: 'Mobile Money Operator',
      opAuto: 'Operator auto-detected from number; tap to switch.',
      tariffLabel: 'Résidence Miague · Integration Tariff',
      tariffSub: 'Fixed test rate · real NOKASH Mobile Money prompt',
      submit: 'Book & Pay 200 FCFA · Mobile Money',
      submitting: 'Initiating 200 FCFA NOKASH prompt…',
      prodNotice: 'Integration 200 XAF checkout is only enabled while NOKASH is in integration mode.',
      refLabel: 'Booking Reference',
      guestLabel: 'Guest',
      stayLabel: 'Stay Dates',
      night: 'night',
      nights: 'nights',
      amountLabel: 'Fixed Total',
      methodLabel: 'Operator & Phone',
      txLabel: 'NOKASH Transaction ID',
      ussdTitle: 'Approve the payment on your phone',
      ussdMtn: 'Dial or confirm the MTN MoMo prompt (*126#) with your PIN. Keep this page open.',
      ussdOrange: 'Dial or confirm the Orange Money prompt (#150#) with your PIN. Keep this page open.',
      checkBtn: 'Check Status (611)',
      checking: 'Checking NOKASH status…',
      nextPoll: (s) => `Next Check Status 611 allowed in ${s}s`,
      paidTitle: 'Payment Confirmed',
      paidMsg: 'Your 200 FCFA payment has been verified by NOKASH Check Status 611 on the server.',
      failedTitle: 'Payment Not Completed',
      retryBtn: 'Retry 200 FCFA Payment',
      retrying: 'Sending new payment prompt…',
      printBtn: 'Print Receipt',
      newBtn: 'New 200 XAF Test',
      statusLabels: {
        pending: 'Pending Approval',
        paid: 'Paid (Verified)',
        failed: 'Failed',
        canceled: 'Canceled',
        timeout: 'Timed Out',
        unknown: 'Needs Reconciliation',
        submitting: 'Submitting',
        not_initiated: 'Not Initiated',
      },
      errors: {
        invalidDates: 'Check-out must be 1 to 180 nights after check-in (today or later).',
        network: 'Cannot reach the booking server. Check your connection and try again.',
        'Too many requests': 'Too many requests from your IP. Please wait a few minutes and retry.',
        'Online payments are not connected': 'Online NOKASH payments are currently offline.',
        'Integration 200 XAF checkout is disabled in production mode': 'Integration 200 XAF checkout is disabled in production mode.',
        'Integration 200 XAF checkout is only available in NOKASH integration mode': 'Integration 200 XAF checkout is only available in NOKASH integration mode.',
        'Valid guest name and email are required': 'Please enter a valid full name (at least 2 characters) and email address.',
        'Phone must be a valid Cameroon mobile number (2376XXXXXXXX)': 'Enter a valid Cameroon mobile number (e.g. 67XXXXXXX or 69XXXXXXX).',
        'Unable to detect Cameroon Mobile Money operator; specify MTN_MOMO or ORANGE_MONEY': 'Could not detect operator. Select MTN MoMo or Orange Money.',
        'Only MTN_MOMO and ORANGE_MONEY are supported for Cameroon': 'Only MTN MoMo and Orange Money are supported.',
        'Dates unavailable in demo inventory': 'No Miague studio rooms are available for those dates.',
        'Payment provider error': 'NOKASH gateway returned an error. Please check your number and retry shortly.',
      },
    },
    fr: {
      eyebrow: 'INTÉGRATION NOKASH · TARIF FIXE 200 XAF',
      titleStart: 'Paiement rapide — ',
      titleEm: 'Test 200 FCFA',
      lead: 'Le mode intégration NOKASH limite chaque transaction entre 200 et 1 000 XAF. Renseignez vos dates et coordonnées pour lancer un paiement Mobile Money de 200 FCFA.',
      gwChecking: 'Vérification de la passerelle NOKASH…',
      gwIntegration: 'NOKASH Intégration · 200 XAF Actif',
      gwLiveOnly: 'NOKASH Live (Test 200 XAF désactivé)',
      gwOffline: 'Passerelle NOKASH indisponible',
      formTitle: 'Séjour et coordonnées',
      checkin: 'Arrivée',
      checkout: 'Départ',
      guests: 'Voyageurs',
      guest1: '1 voyageur',
      guest2: '2 voyageurs (Studio max)',
      fullName: 'Nom complet',
      fullNamePh: 'ex. Jean-Paul Mbarga',
      email: 'Adresse e-mail',
      emailPh: 'voyageur@exemple.com',
      phone: 'Numéro Mobile Money (Cameroun)',
      phoneHelp: 'Saisissez un numéro camerounais 6XX XX XX XX (MTN MoMo ou Orange Money).',
      operator: 'Opérateur Mobile Money',
      opAuto: 'Opérateur détecté automatiquement ; cliquez pour modifier.',
      tariffLabel: 'Résidence Miague · Tarif Intégration',
      tariffSub: 'Tarif test fixe · validation réelle NOKASH Mobile Money',
      submit: 'Réserver & Payer 200 FCFA · Mobile Money',
      submitting: 'Envoi de la demande NOKASH 200 FCFA…',
      prodNotice: 'Le checkout test 200 XAF est uniquement disponible en mode intégration NOKASH.',
      refLabel: 'Référence',
      guestLabel: 'Voyageur',
      stayLabel: 'Dates du séjour',
      night: 'nuit',
      nights: 'nuits',
      amountLabel: 'Montant fixe',
      methodLabel: 'Opérateur & Téléphone',
      txLabel: 'Transaction NOKASH',
      ussdTitle: 'Validez le paiement sur votre téléphone',
      ussdMtn: 'Confirmez la demande MTN MoMo (*126#) avec votre code PIN. Gardez cette page ouverte.',
      ussdOrange: 'Confirmez la demande Orange Money (#150#) avec votre code secret. Gardez cette page ouverte.',
      checkBtn: 'Vérifier le statut (611)',
      checking: 'Vérification NOKASH en cours…',
      nextPoll: (s) => `Prochaine vérification 611 possible dans ${s}s`,
      paidTitle: 'Paiement confirmé',
      paidMsg: 'Votre paiement de 200 FCFA a été vérifié côté serveur via NOKASH Check Status 611.',
      failedTitle: 'Paiement non abouti',
      retryBtn: 'Relancer le paiement 200 FCFA',
      retrying: 'Nouvelle demande en cours…',
      printBtn: 'Imprimer le reçu',
      newBtn: 'Nouveau test 200 XAF',
      statusLabels: {
        pending: 'En attente de validation',
        paid: 'Payé (Vérifié)',
        failed: 'Échec',
        canceled: 'Annulé',
        timeout: 'Délai dépassé',
        unknown: 'À réconcilier',
        submitting: 'Envoi en cours',
        not_initiated: 'Non initié',
      },
      errors: {
        invalidDates: 'Le départ doit suivre l’arrivée (1 à 180 nuits, à partir d’aujourd’hui).',
        network: 'Impossible de joindre le serveur de réservation. Réessayez.',
        'Too many requests': 'Trop de tentatives. Patientez quelques minutes avant de réessayer.',
        'Online payments are not connected': 'Le paiement en ligne NOKASH est actuellement indisponible.',
        'Integration 200 XAF checkout is disabled in production mode': 'Le test 200 XAF est désactivé en mode production.',
        'Integration 200 XAF checkout is only available in NOKASH integration mode': 'Le test 200 XAF est disponible uniquement en mode intégration NOKASH.',
        'Valid guest name and email are required': 'Saisissez un nom complet valide et une adresse e-mail valide.',
        'Phone must be a valid Cameroon mobile number (2376XXXXXXXX)': 'Saisissez un numéro mobile camerounais valide (ex. 67XXXXXXX ou 69XXXXXXX).',
        'Unable to detect Cameroon Mobile Money operator; specify MTN_MOMO or ORANGE_MONEY': 'Opérateur non détecté. Choisissez MTN MoMo ou Orange Money.',
        'Only MTN_MOMO and ORANGE_MONEY are supported for Cameroon': 'Seuls MTN MoMo et Orange Money sont acceptés.',
        'Dates unavailable in demo inventory': 'Aucune chambre disponible à Miague pour ces dates.',
        'Payment provider error': 'Erreur du fournisseur NOKASH. Vérifiez votre numéro et réessayez.',
      },
    },
  };

  const q = (s, root = document) => root.querySelector(s);
  const qa = (s, root = document) => Array.from(root.querySelectorAll(s));
  const xss = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  const MTN_RE = /^(?:237)?6(5[0-4]\d{6}|7\d{7}|8[0-4]\d{6})$/;
  const ORANGE_RE = /^(?:237)?6(40\d{6}|5[5-9]\d{6}|8[5-9]\d{6}|9\d{7})$/;
  const digits = (v) => String(v || '').replace(/\D+/g, '');
  const detectOp = (v) => {
    const d = digits(v);
    if (MTN_RE.test(d)) return 'MTN_MOMO';
    if (ORANGE_RE.test(d)) return 'ORANGE_MONEY';
    return '';
  };

  const params = new URLSearchParams(location.search);
  let lang = params.get('lang') === 'fr' ? 'fr' : 'en';
  let gatewayState = { loaded: false, enabled: false, integration_mode: false };
  let selectedOp = 'MTN_MOMO';
  let attempt = null;
  let activeState = null;
  let pollTimer = null;

  const form = q('[data-integration-checkout]');
  const statusCard = q('[data-checkout-status]');
  const errorBox = q('[data-checkout-error]');
  const gwPill = q('[data-gw-pill]');
  const submitBtn = q('[data-submit-btn]');

  const isoPlus = (days) => {
    const d = new Date();
    d.setUTCDate(d.getUTCDate() + days);
    return d.toISOString().slice(0, 10);
  };

  function t() {
    return COPY[lang];
  }

  function mapError(raw) {
    const dict = t().errors;
    return dict[raw] || raw || t().errors.network;
  }

  function showError(msg) {
    if (!errorBox) return;
    if (!msg) {
      errorBox.hidden = true;
      errorBox.textContent = '';
      return;
    }
    errorBox.hidden = false;
    errorBox.textContent = msg;
  }

  function renderGatewayPill() {
    if (!gwPill) return;
    const c = t();
    if (!gatewayState.loaded) {
      gwPill.textContent = c.gwChecking;
      gwPill.dataset.state = 'loading';
      return;
    }
    if (gatewayState.enabled && gatewayState.integration_mode) {
      gwPill.textContent = c.gwIntegration;
      gwPill.dataset.state = 'on';
      if (submitBtn) submitBtn.disabled = false;
    } else if (gatewayState.enabled) {
      gwPill.textContent = c.gwLiveOnly;
      gwPill.dataset.state = 'off';
      if (submitBtn) submitBtn.disabled = true;
      showError(c.prodNotice);
    } else {
      gwPill.textContent = c.gwOffline;
      gwPill.dataset.state = 'off';
      if (submitBtn) submitBtn.disabled = true;
    }
  }

  function applyLocale() {
    document.documentElement.lang = lang;
    const c = t();
    qa('[data-i18n]').forEach((el) => {
      const k = el.dataset.i18n;
      if (k in c && typeof c[k] === 'string') {
        el.textContent = c[k];
      }
    });
    const guestInput = form?.elements.namedItem('guest');
    const emailInput = form?.elements.namedItem('email');
    if (guestInput) guestInput.placeholder = c.fullNamePh;
    if (emailInput) emailInput.placeholder = c.emailPh;
    qa('[data-lang-btn]').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.langBtn === lang));
    });
    renderGatewayPill();
    if (activeState) drawStatus();
  }

  function setOperator(nextOp) {
    selectedOp = nextOp;
    qa('[data-op]').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.op === selectedOp));
    });
  }

  function stopPoll() {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  }

  function startPoll() {
    stopPoll();
    pollTimer = setInterval(() => {
      checkStatus(false);
    }, 35000);
  }

  async function api(path, options = {}) {
    let resp;
    try {
      resp = await fetch('/api/booking' + path, {
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        cache: 'no-store',
        ...options,
      });
    } catch {
      throw new Error(t().errors.network);
    }
    let data = {};
    try {
      data = await resp.json();
    } catch {
      throw new Error(t().errors.network);
    }
    if (!resp.ok) {
      throw new Error(mapError(data.error));
    }
    return data;
  }

  async function checkStatus(manual) {
    if (!activeState) return;
    const note = q('[data-status-note]', statusCard);
    const btn = q('[data-check-status]', statusCard);
    if (manual && note) note.textContent = t().checking;
    if (manual && btn) btn.disabled = true;
    try {
      const d = await api('/public/nokash/status', {
        method: 'POST',
        body: JSON.stringify({
          reference: activeState.booking.reference,
          email: activeState.booking.email,
        }),
      });
      activeState.payment = d.intent;
      if (d.final) stopPoll();
      drawStatus();
      if (manual && d.next_poll_in_seconds) {
        const freshNote = q('[data-status-note]', statusCard);
        if (freshNote) freshNote.textContent = t().nextPoll(d.next_poll_in_seconds);
      }
    } catch (err) {
      if (note) note.textContent = err.message;
    } finally {
      const freshBtn = q('[data-check-status]', statusCard);
      if (freshBtn) freshBtn.disabled = false;
    }
  }

  async function retryPay() {
    if (!activeState) return;
    const btn = q('[data-retry-pay]', statusCard);
    const note = q('[data-status-note]', statusCard);
    if (btn) btn.disabled = true;
    if (note) note.textContent = t().retrying;
    try {
      const d = await api('/public/nokash/payin', {
        method: 'POST',
        body: JSON.stringify({
          reference: activeState.booking.reference,
          email: activeState.booking.email,
          phone: activeState.phoneRaw,
          payment_method: activeState.payment_method,
        }),
      });
      activeState.payment = d.intent;
      activeState.payment_method = d.payment_method;
      activeState.phone_masked = d.phone_masked;
      activeState.instructions = d.instructions;
      drawStatus();
    } catch (err) {
      if (note) note.textContent = err.message;
      if (btn) btn.disabled = false;
    }
  }

  function drawStatus() {
    if (!statusCard || !activeState) return;
    const c = t();
    const b = activeState.booking;
    const p = activeState.payment || { state: 'pending' };
    const st = p.state || 'pending';
    const stLabel = c.statusLabels[st] || st;
    const opName = (p.payment_method || activeState.payment_method) === 'ORANGE_MONEY' ? 'Orange Money' : 'MTN MoMo';
    const ussdCode = (p.payment_method || activeState.payment_method) === 'ORANGE_MONEY' ? '#150#' : '*126#';
    const ussdText = (p.payment_method || activeState.payment_method) === 'ORANGE_MONEY' ? c.ussdOrange : c.ussdMtn;
    const txid = p.provider_transaction_id || '—';
    const nightsText = `${b.nights} ${b.nights === 1 ? c.night : c.nights}`;

    let actionPanel = '';
    if (st === 'paid') {
      stopPoll();
      actionPanel = `
        <div class="tp-alert is-paid" role="status">
          <strong>${xss(c.paidTitle)}</strong>
          <p>${xss(c.paidMsg)}</p>
        </div>
        <div class="tp-actions">
          <button type="button" class="button primary" data-print-receipt>${xss(c.printBtn)}</button>
          <button type="button" class="button outline" data-reset-checkout>${xss(c.newBtn)}</button>
        </div>`;
    } else if (st === 'failed' || st === 'canceled' || st === 'timeout') {
      stopPoll();
      actionPanel = `
        <div class="tp-alert is-error" role="alert">
          <strong>${xss(c.failedTitle)}</strong>
          <p>${xss(p.status_reason || stLabel)}</p>
        </div>
        <div class="tp-actions">
          <button type="button" class="button primary" data-retry-pay>${xss(c.retryBtn)}</button>
          <button type="button" class="button outline" data-reset-checkout>${xss(c.newBtn)}</button>
        </div>
        <p class="tp-note" data-status-note></p>`;
    } else {
      startPoll();
      actionPanel = `
        <div class="tp-ussd" role="status">
          <span class="tp-ussd-label">${xss(c.ussdTitle)}</span>
          <div class="tp-ussd-code">${xss(ussdCode)}</div>
          <p>${xss(ussdText)}</p>
        </div>
        <div class="tp-actions">
          <button type="button" class="button primary" data-check-status>${xss(c.checkBtn)}</button>
          <button type="button" class="button outline" data-reset-checkout>${xss(c.newBtn)}</button>
        </div>
        <p class="tp-note" data-status-note></p>`;
    }

    statusCard.hidden = false;
    statusCard.innerHTML = `
      <div class="tp-status-head">
        <div>
          <span class="eyebrow">${xss(c.refLabel)}</span>
          <h2><code>${xss(b.reference)}</code></h2>
        </div>
        <span class="tp-chip is-${xss(st)}">${xss(stLabel)}</span>
      </div>
      <dl class="tp-summary-grid">
        <div><dt>${xss(c.guestLabel)}</dt><dd>${xss(b.guest)}</dd></div>
        <div><dt>${xss(c.stayLabel)}</dt><dd>${xss(b.checkin)} → ${xss(b.checkout)} (${xss(nightsText)})</dd></div>
        <div><dt>${xss(c.amountLabel)}</dt><dd><strong>200 FCFA (XAF)</strong></dd></div>
        <div><dt>${xss(c.methodLabel)}</dt><dd>${xss(opName)} · ${xss(activeState.phone_masked || p.payer_phone_masked || '')}</dd></div>
        <div><dt>${xss(c.txLabel)}</dt><dd><code>${xss(txid)}</code></dd></div>
      </dl>
      ${actionPanel}
    `;
  }

  function resetToForm() {
    stopPoll();
    activeState = null;
    attempt = null;
    if (statusCard) {
      statusCard.hidden = true;
      statusCard.innerHTML = '';
    }
    if (form) form.hidden = false;
    showError('');
  }

  if (form) {
    const todayStr = isoPlus(0);
    const checkinEl = form.elements.namedItem('checkin');
    const checkoutEl = form.elements.namedItem('checkout');
    const phoneEl = form.elements.namedItem('phone');

    checkinEl.min = todayStr;
    checkinEl.max = '2099-12-31';
    checkoutEl.min = isoPlus(1);
    checkoutEl.max = '2099-12-31';
    if (!checkinEl.value) checkinEl.value = isoPlus(1);
    if (!checkoutEl.value) checkoutEl.value = isoPlus(2);

    const syncDateBounds = () => {
      const a = checkinEl.value;
      if (a && /^\d{4}-\d{2}-\d{2}$/.test(a)) {
        const minOut = new Date(Date.parse(a + 'T00:00:00Z') + 86400000).toISOString().slice(0, 10);
        if (checkoutEl.min !== minOut) checkoutEl.min = minOut;
        if (!checkoutEl.value || checkoutEl.value <= a) {
          checkoutEl.value = minOut;
        }
      }
    };

    checkinEl.addEventListener('change', syncDateBounds);
    syncDateBounds();

    phoneEl?.addEventListener('input', () => {
      const auto = detectOp(phoneEl.value);
      if (auto) setOperator(auto);
    });

    qa('[data-op]').forEach((btn) => {
      btn.addEventListener('click', () => setOperator(btn.dataset.op));
    });

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      showError('');

      const a = checkinEl.value;
      const b = checkoutEl.value;
      const count = (Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 86400000;
      if (!/^\d{4}-\d{2}-\d{2}$/.test(a) || !/^\d{4}-\d{2}-\d{2}$/.test(b) || a < todayStr || !Number.isFinite(count) || count < 1 || count > 180) {
        showError(t().errors.invalidDates);
        return;
      }

      const payload = {
        checkin: a,
        checkout: b,
        guests: Number(form.elements.namedItem('guests').value || 1),
        guest: form.elements.namedItem('guest').value.trim(),
        email: form.elements.namedItem('email').value.trim(),
        phone: phoneEl.value.trim(),
        payment_method: selectedOp,
      };
      const fp = JSON.stringify(payload);
      if (!attempt || attempt.fp !== fp) {
        attempt = { id: crypto.randomUUID(), fp };
      }

      const originalText = submitBtn.textContent;
      submitBtn.disabled = true;
      submitBtn.textContent = t().submitting;

      try {
        const res = await api('/public/nokash/integration-checkout', {
          method: 'POST',
          body: JSON.stringify({ ...payload, request_id: attempt.id }),
        });
        activeState = { ...res, phoneRaw: payload.phone };
        form.hidden = true;
        drawStatus();
      } catch (err) {
        showError(err.message);
      } finally {
        submitBtn.disabled = !(gatewayState.enabled && gatewayState.integration_mode);
        submitBtn.textContent = originalText;
      }
    });
  }

  statusCard?.addEventListener('click', (e) => {
    if (e.target.closest('[data-check-status]')) {
      checkStatus(true);
    } else if (e.target.closest('[data-retry-pay]')) {
      retryPay();
    } else if (e.target.closest('[data-print-receipt]')) {
      window.print();
    } else if (e.target.closest('[data-reset-checkout]')) {
      resetToForm();
    }
  });

  qa('[data-lang-btn]').forEach((btn) => {
    btn.addEventListener('click', () => {
      lang = btn.dataset.langBtn === 'fr' ? 'fr' : 'en';
      applyLocale();
    });
  });

  fetch('/api/booking/health', { cache: 'no-store' })
    .then((r) => r.json())
    .then((data) => {
      const gw = data.payment_gateway || {};
      gatewayState = {
        loaded: true,
        enabled: Boolean(gw.enabled),
        integration_mode: Boolean(gw.integration_mode),
      };
      renderGatewayPill();
    })
    .catch(() => {
      gatewayState = { loaded: true, enabled: false, integration_mode: false };
      renderGatewayPill();
    });

  applyLocale();
})();
