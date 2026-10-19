(() => {
  'use strict';
  const form = document.getElementById('enquiryForm');
  if (!form) return;
  form.addEventListener('submit', event => {
    event.preventDefault();
    const question = document.getElementById('question').value.trim();
    if (!question) return;
    const scope = document.getElementById('scope').value.trim();
    const body = 'Research question: ' + question + '\n\nDates, places or organisations: ' + scope +
      '\n\nPlease confirm the proposed scope, delivery date and report reference before I pay £9.99.';
    location.href = 'mailto:' + encodeURIComponent(form.dataset.email) + '?subject=' +
      encodeURIComponent('Research report enquiry') + '&body=' + encodeURIComponent(body);
    document.getElementById('requestStatus').textContent = 'Your email app should open. Send the email there to submit your enquiry. If it does not open, use the email address below.';
  });
})();
