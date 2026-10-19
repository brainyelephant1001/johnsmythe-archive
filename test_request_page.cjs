const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
(async () => {
  const browser = await chromium.launch({headless:true, ...(process.platform === 'win32' ? {channel:'msedge'} : {})});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:1000}});
    // Serve the actual page files through browser interception; the sandbox's
    // loopback server is not reachable from this browser process.
    await page.route('http://127.0.0.1:5071/**', async route => {
      const pathname = new URL(route.request().url()).pathname;
      const file = pathname === '/request-report' ? 'request-report.html' : pathname === '/report-request.js' ? 'report-request.js' : null;
      if (!file) return route.fulfill({status:404,body:'Not found'});
      return route.fulfill({status:200, contentType:file.endsWith('.js') ? 'application/javascript' : 'text/html', body:await fs.readFile(path.join(__dirname,file))});
    });
    const errors=[]; page.on('pageerror', e=>errors.push(e.message));
    assert.equal((await page.goto('http://127.0.0.1:5071/request-report')).status(),200);
    await page.locator('#question').fill('Housing suprot');
    await page.getByRole('button',{name:'Create my draft'}).click();
    await page.locator('#openChange').click();
    await page.locator('#correctedQuestion').fill('Housing support');
    await page.locator('#changeText').fill('Corrected spelling');
    await page.getByRole('button',{name:'Save change to draft'}).click();
    assert.equal(await page.locator('#currentQuestion').textContent(),'Housing support');
    assert((await page.locator('#history').textContent()).includes('Housing suprot'));
    for (const [type, details] of [['addition','Include council publications'], ['our_error','Report contains the wrong date'], ['new_topic','Separate employment investigation']]) {
      await page.locator('#openChange').click();
      await page.locator('#changeType').selectOption(type);
      await page.locator('#changeText').fill(details);
      await page.getByRole('button',{name:'Save change to draft'}).click();
      assert((await page.locator('#history').textContent()).includes(details));
      assert.equal(await page.locator('#currentQuestion').textContent(),'Housing support');
    }
    assert((await page.locator('#message').textContent()).includes('unchanged'));
    const pending=page.waitForEvent('download');
    await page.locator('#downloadDraft').click();
    assert.equal((await pending).suggestedFilename(),'john-smythe-draft.json');
    assert(await page.getByRole('button',{name:'Payments not open yet'}).isDisabled());
    await page.screenshot({path:'request-report-desktop.png',fullPage:true});
    await page.setViewportSize({width:390,height:844});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.screenshot({path:'request-report-mobile.png',fullPage:true});
    await page.reload();
    assert(await page.locator('#requestPanel').isVisible());
    assert.deepEqual(errors,[]);
    console.log('PASS: draft, corrections, history, additions, own errors, separate quote, download, payment block, mobile layout, memory-only state');
  } finally { await browser.close(); }
})().catch(error=>{ console.error(error);process.exit(1); });
