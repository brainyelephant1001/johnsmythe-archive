/* Local review UI. Saved drafts use a local API; live checkout is never enabled. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const accessKey = 'johnsmythe-preview-access-v1';
  let draft = null, credentials = null, savedMode = false, checkoutEnabled = false;
  const message = text => { byId('message').textContent = text; };
  const labels = {created:'Original request', correction:'Correct a typo, name or date',
    addition:'Add relevant information or a related question', our_error:'Flag an error in our report', new_topic:'Ask about a different investigation'};
  const guidance = {
    correction:'Included in your report — no extra charge.',
    addition:'Relevant additions are included. A change of scope would be agreed with you first.',
    our_error:'Fixing our error is free and never uses up your correction allowance.',
    new_topic:'Saved separately for a new quote. Your current report stays as it is. No charge without your agreement.'
  };
  const remember = value => {
    credentials = value;
    try { if (value) sessionStorage.setItem(accessKey, JSON.stringify(value)); else sessionStorage.removeItem(accessKey); }
    catch { message('This browser cannot remember access. Keep this page open while testing.'); }
  };
  const api = async (path, body) => {
    const headers = {};
    if (credentials) headers.Authorization = 'Bearer ' + credentials.access_token;
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const response = await fetch(path, {method:body === undefined ? 'GET' : 'POST', headers,
      body:body === undefined ? undefined : JSON.stringify(body), cache:'no-store'});
    let data; try { data = await response.json(); } catch { throw Error('Unable to read the server response. Please retry.'); }
    if (!response.ok) throw Error(data.error || 'Unable to save. Please retry.');
    return data;
  };
  const orderPath = () => '/api/order-preview/' + encodeURIComponent(credentials.order_id);
  const render = () => {
    byId('requestPanel').hidden = true; byId('workspace').hidden = false;
    byId('reference').textContent = 'Preview reference: ' + draft.id;
    const current = draft.request || draft;
    byId('currentQuestion').textContent = current.question;
    byId('currentScope').textContent = current.scope;
    byId('currentContext').textContent = current.context;
    byId('draftStatus').textContent = savedMode ? 'Draft saved locally · not a live order' : 'Draft · this page only';
    byId('refreshDraft').hidden = !savedMode;
    const history = byId('history'); history.replaceChildren();
    draft.history.forEach(entry => {
      const wrapper = document.createElement('div'); wrapper.className = 'change';
      const heading = document.createElement('strong'); heading.textContent = entry.label || labels[entry.type] || 'Request change';
      wrapper.append(heading);
      const snapshot = entry.request || entry;
      for (const text of [new Date(entry.at).toLocaleString('en-GB'), entry.details, snapshot.question,
        snapshot.scope, entry.type === 'created' ? snapshot.context : '']) {
        if (!text) continue;
        const p = document.createElement('p'); p.className = 'summary'; p.textContent = text; wrapper.append(p);
      }
      history.append(wrapper);
    });
    const quote = draft.quote;
    byId('quotePanel').hidden = !quote; byId('acknowledgeQuote').checked = false;
    if (quote) {
      byId('quoteScope').textContent = quote.agreed_scope;
      byId('quoteDelivery').textContent = 'Agreed delivery: ' + new Date(quote.delivery_at).toLocaleString('en-GB');
      const paid = (draft.sandbox_payment_status || '').startsWith('sandbox_paid');
      byId('testCheckout').disabled = !checkoutEnabled || paid;
      byId('paymentStatus').textContent = paid ? 'Test payment confirmed. No real money taken. Human review is still required.' :
        checkoutEnabled ? 'Test payments only. Use Stripe test details, never a real card.' : 'Sandbox checkout has not been connected. No payment can be taken.';
    }
  };
  const refresh = async () => { draft = await api(orderPath()); render(); };
  const busy = async (button, action) => {
    button.disabled = true;
    try { await action(); } catch (error) { message(error.message); }
    finally { button.disabled = false; }
  };
  byId('requestForm').addEventListener('submit', event => {
    event.preventDefault();
    busy(event.submitter, async () => {
      const question = byId('question').value.trim();
      if (!question) throw Error('Please enter a research question.');
      const values = {question, scope:byId('scope').value.trim(), context:byId('context').value.trim()};
      if (savedMode) { remember(await api('/api/order-preview',values)); await refresh(); }
      else { draft = {...values,id:'DRAFT-' + crypto.randomUUID(),payments_enabled:false,history:[
        {type:'created',at:new Date().toISOString(),request:values}]}; render(); }
      message(savedMode ? 'Draft saved on this local preview server. This tab can reopen it after refreshing. No payment taken.' :
        'Draft created for this page only. Download before refreshing. No payment taken.');
      byId('openChange').focus();
    });
  });
  byId('openChange').addEventListener('click', () => {
    byId('changeForm').hidden = false; const current = draft.request || draft;
    byId('correctedQuestion').value = current.question; byId('correctedScope').value = current.scope; byId('changeType').focus();
  });
  byId('changeType').addEventListener('change', () => {
    const type = byId('changeType').value; byId('changeGuidance').textContent = guidance[type];
    byId('correctionFields').hidden = type !== 'correction'; byId('correctedQuestion').required = type === 'correction';
  });
  byId('cancelChange').addEventListener('click', () => { byId('changeForm').hidden = true; byId('openChange').focus(); });
  byId('changeForm').addEventListener('submit', event => {
    event.preventDefault();
    busy(event.submitter, async () => {
      const kind = byId('changeType').value, details = byId('changeText').value.trim();
      if (!details) throw Error('Please describe your change.');
      const body = {version:draft.version,kind,details};
      if (kind === 'correction') {
        body.question = byId('correctedQuestion').value.trim(); body.scope = byId('correctedScope').value.trim();
        if (!body.question) throw Error('Please enter the corrected research question.');
      }
      if (savedMode) draft = await api(orderPath() + '/changes',body);
      else {
        if (kind === 'correction') { draft.question = body.question; draft.scope = body.scope; }
        draft.history.push({type:kind,details,at:new Date().toISOString(),request:{question:draft.question,scope:draft.scope}});
      }
      render(); byId('changeForm').hidden = true; byId('changeText').value = '';
      message(kind === 'new_topic' ? 'New investigation noted separately for a quote. Your existing request is unchanged. No payment taken.' :
        'Change saved to this draft. No extra charge. Any earlier offer needs to be reviewed again.');
      byId('openChange').focus();
    });
  });
  byId('downloadDraft').addEventListener('click', () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(draft,null,2)],{type:'application/json'}));
    const link = document.createElement('a'); link.href = url; link.download = 'john-smythe-draft.json';
    link.click(); setTimeout(() => URL.revokeObjectURL(url),1000);
  });
  byId('refreshDraft').addEventListener('click', () => busy(byId('refreshDraft'),refresh));
  byId('startAnother').addEventListener('click', () => {
    remember(null); draft = null; byId('workspace').hidden = true; byId('requestPanel').hidden = false;
    byId('requestForm').reset(); message('Ready for another draft. Any saved request remains on the local preview server.'); byId('question').focus();
  });
  byId('checkoutForm').addEventListener('submit', event => {
    event.preventDefault();
    busy(event.submitter, async () => {
      const result = await api(orderPath() + '/checkout',{version:draft.version,quote_id:draft.quote.id,acknowledged:byId('acknowledgeQuote').checked});
      const target = new URL(result.url);
      if (result.sandbox !== true || target.protocol !== 'https:' || target.hostname !== 'checkout.stripe.com') throw Error('Test checkout link could not be verified.');
      location.assign(target.href);
    });
  });
  const initialise = async () => {
    const submit = byId('requestForm').querySelector('button'); submit.disabled = true;
    try {
      const response = await fetch('/api/order-preview/status',{cache:'no-store'});
      if (response.ok) { const status = await response.json(); savedMode = status.saved_drafts === true; checkoutEnabled = status.sandbox_checkout === true; }
    } catch { /* Static preview keeps page-only mode. */ }
    byId('storageNotice').textContent = savedMode ?
      'Drafts save to this local preview server. Access is remembered in this browser tab. No real orders or payments are taken.' :
      'This draft stays in this open page only. Download a copy before refreshing. Nothing here is sent for research.';
    if (savedMode) {
      try { const previous = JSON.parse(sessionStorage.getItem(accessKey) || 'null');
        if (previous?.order_id && previous?.access_token) { credentials = previous; await refresh(); }
      } catch { remember(null); message('Saved draft could not be reopened. You can create a new draft.'); }
    }
    submit.disabled = false;
  };
  initialise();
})();
