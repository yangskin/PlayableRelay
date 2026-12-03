// Run from any directory: install Playwright and invoke this script with Node.
// Set BRIDGE_BROWSER to an existing Chromium executable, or use Playwright Chromium.
const {
  chromium
} = require('playwright');
const fs = require('fs'),
  path = require('path');
(async () => {
  const root = path.resolve(__dirname, '..');
  const out = path.join(root, 'tests/bridge_prototype-evidence');
  fs.mkdirSync(out, {
    recursive: true
  });
  const browser = await chromium.launch({
    headless: true,
    ...(process.env.BRIDGE_BROWSER ? {
      executablePath: process.env.BRIDGE_BROWSER
    } : {})
  });
  const context = await browser.newContext({
    acceptDownloads: true,
    viewport: {
      width: 1280,
      height: 800
    }
  });
  const page = await context.newPage();
  let errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('file:///' + path.join(root, 'examples/drawbridge/Prototype/index.html').replace(/\\/g, '/'));
  const status = () => page.locator('#status').innerText();
  async function wait(s) {
    await page.waitForFunction(text => document.querySelector('#status').textContent.includes(text), s, {
      timeout: 8000
    })
  }
  await page.keyboard.press('d');
  await page.waitForTimeout(100);
  await page.keyboard.down('d');
  await page.waitForTimeout(900);
  await page.keyboard.up('d');
  await wait('失败');
  await page.screenshot({
    path: path.join(out, 'failure.png')
  });
  await page.keyboard.press('r');
  await page.locator('input[value=A]').check();
  await page.keyboard.press('e');
  await wait('桥已放平');
  await page.keyboard.down('d');
  await wait('失败');
  await page.keyboard.up('d');
  await page.screenshot({
    path: path.join(out, 'A-failure.png')
  });
  const [aDownload] = await Promise.all([page.waitForEvent('download'), page.locator('#export').click()]);
  let af = path.join(out, 'A-choice.json');
  await aDownload.saveAs(af);
  await page.evaluate(() => { document.body.dataset.replay = 'pending'; });
  await page.locator('#import').setInputFiles(af);
  await page.waitForFunction(() => document.body.dataset.replay === 'done', null, {
    timeout: 15000
  });
  console.log('A replay status', await status());
  await wait('失败');
  await page.keyboard.press('r');
  await page.keyboard.down('d');
  await page.waitForTimeout(290);
  await page.keyboard.up('d');
  await page.keyboard.press('e');
  await wait('桥已放平');
  await page.keyboard.down('d');
  await wait('通关');
  await page.keyboard.up('d');
  await page.screenshot({
    path: path.join(out, 'A-success.png')
  });
  const [aSuccessDownload] = await Promise.all([page.waitForEvent('download'), page.locator('#export').click()]);
  let asf = path.join(out, 'A-success-choice.json');
  await aSuccessDownload.saveAs(asf);
  let ad = JSON.parse(fs.readFileSync(asf));
  if (ad.selected !== 'A' || ad.result !== 'success') throw Error('A success export incorrect');
  await page.evaluate(() => { document.body.dataset.replay = 'pending'; });
  await page.locator('#import').setInputFiles(asf);
  await page.waitForFunction(() => document.body.dataset.replay === 'done', null, {
    timeout: 25000
  });
  await wait('通关');
  await page.screenshot({
    path: path.join(out, 'A-success-replay.png')
  });
  await page.locator('input[value=B]').check();
  await page.selectOption('#model', 'v2');
  await page.keyboard.press('e');
  await wait('桥已放平');
  await page.keyboard.down('d');
  await wait('通关');
  await page.keyboard.up('d');
  await page.screenshot({
    path: path.join(out, 'B-success-v2.png')
  });
  const [download] = await Promise.all([page.waitForEvent('download'), page.locator('#export').click()]);
  let f = path.join(out, 'drawbridge-choice.json');
  await download.saveAs(f);
  let data = JSON.parse(fs.readFileSync(f));
  if (data.result !== 'success' || data.selected !== 'B' || data.model !== 'v2' || !data.events.some(e => e.type === 'input' && e.down === false)) throw Error('invalid export');
  await page.evaluate(() => { document.body.dataset.replay = 'pending'; });
  await page.locator('#import').setInputFiles(f);
  await page.waitForFunction(() => document.body.dataset.replay === 'done', null, {
    timeout: 20000
  });
  await wait('通关');
  const replayState = await page.evaluate(() => ({
    result: document.body.dataset.result,
    position: Number(document.body.dataset.position),
    variant: document.body.dataset.variant,
    model: document.body.dataset.model
  }));
  if (replayState.result !== data.result || replayState.variant !== data.selected ||
      replayState.model !== data.model || Math.abs(replayState.position - data.finalPositionMeters) > 0.25) {
    throw Error('Replay state differs from the exported run: ' + JSON.stringify(replayState));
  }
  await page.screenshot({
    path: path.join(out, 'replayed-success.png')
  });
  if (errors.length) throw Error(errors.join('; '));
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({
    method: 'isolated headless Edge via Playwright',
    input: 'keyboard and file import',
    A: 'failure from start; success after approaching edge; successful replay',
    B: 'success while moving immediately on open',
    model: 'v2',
    export: 'drawbridge-choice.json',
    replay: 'success',
    errors
  }, null, 2));
  console.log('PASS A failure, B success, download, replay, model v2');
  await browser.close()
})().catch(e => {
  console.error(e);
  process.exit(1)
});
