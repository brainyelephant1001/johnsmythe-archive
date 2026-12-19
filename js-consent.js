/* John Smythe: optional website measurement, never required for access. */
(() => {
  'use strict';
  const ID = 'G-Q9K5HRNVYR';
  const KEY = 'js_analytics_consent_v1';
  const MAX_AGE = 180 * 24 * 60 * 60 * 1000;
  const DISABLE = 'ga-disable-' + ID;
  let started = false;
  let choice = readChoice();
  window[DISABLE] = true;

  function readChoice() {
    try {
      const value = JSON.parse(localStorage.getItem(KEY));
      if (value && ['allow', 'reject'].includes(value.choice) && Number.isFinite(value.time) && Date.now() - value.time >= 0 && Date.now() - value.time < MAX_AGE) return value.choice;
    } catch (_) { /* Storage may be blocked. Default to no tracking. */ }
    return null;
  }

  function remember(value) {
    choice = value;
    try { localStorage.setItem(KEY, JSON.stringify({choice: value, time: Date.now()})); } catch (_) {}
  }

  function clearAnalyticsCookies() {
    // Clear only the first-party Google Analytics cookies, not authentication or course storage.
    document.cookie.split(';').forEach(part => {
      const name = part.split('=')[0].trim();
      if (!/^_ga(?:_|$)|^_gid$|^_gat(?:_|$)/.test(name)) return;
      const expire = name + '=; Max-Age=0; Path=/; SameSite=Lax';
      document.cookie = expire;
      document.cookie = expire + '; Domain=' + location.hostname;
      if (/(^|\.)johnsmythe\.com$/.test(location.hostname)) document.cookie = expire + '; Domain=johnsmythe.com';
    });
  }

  const path = location.pathname.replace(/\/index\.html$/, '/');
  if (!["/","/housing-rights/","/parliament-government/","/employment-consumer-rights/","/request-report/"].includes(path) || location.hostname !== 'www.johnsmythe.com') return;
  let frame;
  function begin() {
    if (started || choice !== 'allow' || location.search || location.hash) return;
    started = true;
    frame = document.createElement('iframe');
    frame.hidden = true;
    frame.title = 'Optional website analytics';
    frame.referrerPolicy = 'no-referrer';
    frame.src = '/js-measure.html';
    frame.onload = () => {
      if (!started || choice !== 'allow' || !frame.contentWindow) return;
      frame.contentWindow.postMessage({page:path, title:document.title},location.origin);
    };
    document.body.append(frame);
  }
  function stop(){
    started = false;
    if(frame) frame.remove();
    clearAnalyticsCookies();
  }
  // An inline, non-blocking banner with equal prominence for both choices.
  const panel = document.createElement('aside');
  panel.className = 'be-analytics-panel';
  panel.setAttribute('aria-label', 'Optional website analytics');
  panel.innerHTML = '<div class="be-analytics-copy"><strong>Optional analytics cookies</strong><p>May we use Google Analytics cookies to count visits and page views? Google receives page and device information. Your choice is saved for 180 days. You can change it below in Cookie settings. <a href="https://policies.google.com/privacy" target="_blank" rel="noopener noreferrer">Google privacy policy</a></p></div><div class="be-analytics-actions"><button type="button" data-choice="allow">Accept analytics</button><button type="button" data-choice="reject">Reject analytics</button></div>';
  const settings = document.createElement('button');
  settings.type = 'button';
  settings.className = 'be-analytics-settings';
  settings.textContent = 'Cookie settings';
  settings.setAttribute('aria-expanded', 'false');
  panel.id = 'be-analytics-panel';
  settings.setAttribute('aria-controls', panel.id);
  const holder = document.createElement('div');
  holder.className = 'be-analytics-footer';
  holder.append(settings);
  document.body.prepend(panel);
  document.body.append(holder);

  function setPanel(open) {
    panel.hidden = !open;
    settings.setAttribute('aria-expanded', String(open));
  }
  panel.addEventListener('click', event => {
    const button = event.target.closest?.('button[data-choice]');
    if (!button) return;
    remember(button.dataset.choice);
    setPanel(false);
    settings.focus({preventScroll: true});
    if (choice === 'allow') begin(); else stop();
  });
  settings.addEventListener('click', () => {
    const open = panel.hidden;
    setPanel(open);
    if (open) { panel.scrollIntoView({block: 'start'}); panel.querySelector('button').focus({preventScroll: true}); }
  });
  window.addEventListener('storage', event => {
    if (event.key !== KEY && event.key !== null) return;
    const next = readChoice();
    if (next === choice) return;
    choice = next;
    setPanel(!choice);
    if (choice === 'allow') begin(); else stop();
  });
  setPanel(!choice);
  if (choice === 'allow') begin(); else clearAnalyticsCookies();
})();
