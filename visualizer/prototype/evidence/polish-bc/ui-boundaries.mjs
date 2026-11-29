// Final browser coverage for the existing public controls and saved-observation reader.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from '../../qa/polish-a-review-browser.mjs';

const output = process.argv[2];
if (!output) throw new Error('Usage: node evidence/polish-bc/ui-boundaries.mjs OUTPUT');
const repo = fileURLToPath(new URL('../../../../', import.meta.url));
const productionCommit = 'e1e17ee0df071a55c2392aa8092db85de3897df5';
const harnessFiles = [new URL(import.meta.url),new URL('../../qa/polish-a-review-browser.mjs', import.meta.url)];
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const git = (...args) => execFileSync('git',args,{cwd:repo,maxBuffer:16*1024*1024});
const pinHarness = async () => Object.fromEntries(await Promise.all(harnessFiles.map(async url =>
  [path.relative(repo,fileURLToPath(url)),hash(await readFile(url))]
)));
const harness = await pinHarness();
const head = git('rev-parse','HEAD').toString().trim();
const fixture = {
  version:2,scope:{source:'polish-bc-authored-fixture',run:'ui-boundaries',worker:'fixture-worker',queue:'fixture-review'},
  packets:[{kind:'snapshot',seq:1,facts:{
    received:Array.from({length:111},(_,i) => 'item-' + String(i).padStart(3,'0')),
    completed:[],dispatched:[],delivered:[],reviews:[],activity:{phase:'idle'},director:false,continuity:false
  }}]
};
const fixtureBytes = Buffer.from(JSON.stringify(fixture));
const checks = {};
let browser,context,completed=false,failure=null,runtime={};

try {
  browser = await setup();
  const session = await browser.pageFor('current',{controlled:true,viewport:{width:1360,height:950}});
  context = session.context;
  const page = session.page;
  const text = async selector => (await page.locator(selector).textContent()).trim();
  const focus = () => page.evaluate(() => document.activeElement.id);
  const cinema = page.getByRole('button',{name:'Cinema',exact:true});
  const isCinema = () => page.locator('main').evaluate(el => el.classList.contains('workshop-cinema'));
  const sandbox = page.getByRole('button',{name:'Start sandbox jobs',exact:true});
  const sandboxStatus = await text('#sandbox-status');
  assert.equal(await sandbox.isDisabled(),true);
  assert.equal(sandboxStatus,'Sandbox controller not connected');

  const viewBox = await page.locator('#workstation').getAttribute('viewBox');
  assert.equal(viewBox,'0 0 1536 865');
  await cinema.press('Enter');
  assert.equal(await isCinema(),true);
  assert.equal(await page.getByRole('button',{name:'Exit cinema',exact:true}).getAttribute('aria-pressed'),'true');
  assert.equal(await page.locator('#work-list').isVisible(),false);
  assert.equal(await page.locator('#workstation').getAttribute('viewBox'),viewBox);
  await page.locator('#workstation').focus();
  assert.equal(await focus(),'workstation');
  await page.keyboard.press('Escape');
  assert.equal(await isCinema(),false);
  assert.equal(await cinema.getAttribute('aria-pressed'),'false');
  assert.equal(await focus(),'cinema-toggle');
  assert.equal(await page.locator('#work-list').isVisible(),true);
  assert.equal(await page.locator('#workstation').getAttribute('viewBox'),viewBox);
  checks.cinema={entered:true,escaped:true,focusRestored:true,viewBox};

  const picker = page.getByRole('button',{name:/^Choose a robot/});
  await picker.press('Enter');
  assert.equal(await picker.getAttribute('aria-expanded'),'true');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.character),'nexus');
  await page.keyboard.press('ArrowRight');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.character),'atlas');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => pixelPreview.getMotion().character==='atlas' && !pixelPreview.getIdle().appearanceLoading,
    null,{polling:40,timeout:10000});
  assert.equal(await picker.getAttribute('aria-expanded'),'false');
  assert.match(await picker.getAttribute('aria-label'),/Current appearance: Atlas/);
  assert.equal(await page.locator('[data-character="atlas"]').getAttribute('aria-pressed'),'true');
  assert.equal(await focus(),'character-toggle');
  checks.picker={initialFocus:'nexus',selected:'atlas',focusRestored:true,expanded:false};

  const initialState = await page.evaluate(() => pixelPreview.getState());
  await page.locator('#animation-lab > summary').press('Enter');
  const life = page.locator('details.office-preview').filter({has:page.locator('#life-kind')});
  await life.locator('summary').press('Enter');
  await page.keyboard.press('Tab');
  const vignette = page.getByRole('combobox',{name:'Vignette',exact:true});
  assert.equal(await focus(),'life-kind');
  for (const [kind,label,settleMs] of [
    ['duck-squeak','A confidential squeak',11264],
    ['cart-double-take','The cart has second thoughts',17216]
  ]) {
    assert.deepEqual(await vignette.selectOption({label}),[kind]);
    assert.equal(await vignette.inputValue(),kind);
    await vignette.press('Tab');
    assert.equal(await focus(),'preview-life');
    await page.keyboard.press('Enter');
    await page.evaluate(() => window.__advance(64));
    const active = await page.evaluate(kind => {
      const task = kind==='duck-squeak' ? pixelPreview.getDesk() : pixelPreview.getLife().backgroundTask;
      return {kind:task?.kind,preview:task?.preview};
    },kind);
    assert.deepEqual(active,{kind,preview:true});
    await page.evaluate(ms => window.__advance(ms),settleMs);
    assert.deepEqual(await page.evaluate(() => pixelPreview.getState()),initialState);
    checks[kind]={label,keyboardActivation:true,preview:true,preservedFacts:true};
  }

  const observations = page.locator('details.observations-panel');
  await observations.locator('summary').press('Enter');
  await page.getByLabel('Observation JSON file',{exact:true}).setInputFiles({
    name:'authored-work-fixture.json',mimeType:'application/json',buffer:fixtureBytes
  });
  await page.waitForFunction(() => pixelPreview.getObservation()?.received===111,null,{polling:40,timeout:10000});
  const position = () => page.evaluate(() => ({
    label:document.querySelector('#work-page').textContent,
    first:document.querySelector('#work-list [data-work-id]')?.dataset.workId,
    scroll:document.querySelector('#work-list').scrollTop
  }));
  const list = page.locator('#work-list');
  const first = list.locator('[data-work-id="work:item-000"]');
  const readStatus = async () => ({
    mode:await text('#source-mode'),source:await text('#source-status'),activity:await text('#activity'),
    counts:await text('#count-summary'),sceneDescription:await text('#scene-description')
  });
  const statusBefore = await readStatus();
  const observation = await page.evaluate(() => pixelPreview.getObservation());
  assert.deepEqual(observation.scope,fixture.scope);
  assert.deepEqual([observation.cursor,observation.received,observation.completed,observation.reviewCount],[1,111,0,0]);
  assert.equal(observation.phase,'idle');
  assert.equal(statusBefore.mode,'Saved observations · Not live');
  assert.match(statusBefore.source,/Imported polish-bc-authored-fixture \/ ui-boundaries.*not a live connection/);
  assert.equal(statusBefore.activity,'Idle · Imported file');
  assert.match(statusBefore.counts,/Received 111 · Completed 0 · Needs review 0/);
  assert.match(statusBefore.sceneDescription,/Imported observation file: Idle. Received 111, completed 0, needs review 0/);
  assert.equal(await page.locator('#activity').getAttribute('role'),'status');
  assert.equal(await page.locator('#activity').getAttribute('aria-live'),'polite');
  assert.equal(await page.locator('#source-status').getAttribute('role'),'status');
  assert.deepEqual(await position(),{label:'1 / 3 · 111 entries',first:'work:item-000',scroll:0});

  await first.locator('summary').press('Enter');
  await page.waitForFunction(() => document.querySelector('[data-work-id="work:item-000"]').open,
    null,{polling:40,timeout:3000});
  const expandedDetails = await first.locator('.work-detail p').allTextContents();
  assert.deepEqual(expandedDetails,['Sender unknown','Observation source · '+fixture.scope.source,'Received']);
  const scrollList = () => list.evaluate(el => {el.scrollTop=el.scrollHeight;return el.scrollTop;});
  const scrolledFirst = await scrollList();
  assert.ok(scrolledFirst>0);
  await page.getByRole('button',{name:'Next',exact:true}).press('Enter');
  const secondPage = await position();
  assert.deepEqual(secondPage,{label:'2 / 3 · 111 entries',first:'work:item-050',scroll:0});
  assert.equal(await first.count(),0);
  const scrolledSecond = await scrollList();
  assert.ok(scrolledSecond>0);
  await page.getByRole('button',{name:'Previous',exact:true}).press('Enter');
  const returnedPage = await position();
  assert.deepEqual(returnedPage,{label:'1 / 3 · 111 entries',first:'work:item-000',scroll:0});
  assert.equal(await first.evaluate(el => el.open),true);
  assert.deepEqual(await readStatus(),statusBefore);
  assert.deepEqual(await page.evaluate(() => pixelPreview.getObservation()),observation);
  assert.deepEqual(await page.evaluate(() => pixelPreview.getState()),initialState);
  assert.equal(await page.evaluate(() => pixelPreview.getMotion().busy),false);
  assert.equal(await sandbox.isDisabled(),true);
  assert.equal(await text('#sandbox-status'),sandboxStatus);
  checks.importedLedger={status:statusBefore,fixtureScope:fixture.scope,received:111,completed:0,reviews:0,
    scrolledFirst,scrolledSecond,secondPage,returnedPage,expandedDetails,expansionRetained:true,preservedFacts:true};
  checks.sandbox={disabled:true,status:sandboxStatus};

  const current = browser.sources.current;
  for (const file of Object.keys(current).filter(file => file.startsWith('visualizer/prototype/')
      && /\.(?:js|mjs|css|html|json)$/.test(file))) {
    const expected = hash(git('show',productionCommit+':'+file));
    assert.equal(current[file],expected,'served runtime differs from frozen source: '+file);
    runtime[file]=expected;
  }
  for (const name of ['app.js','index.html','polish.mjs','work-list.js','observations.js','sandbox-control.mjs']) {
    assert.ok(runtime['visualizer/prototype/'+name],'expected served runtime '+name);
  }
  assert.deepEqual(await pinHarness(),harness);
  assert.deepEqual(browser.errors,[]);
  completed=true;
} catch (error) {
  failure=String(error.stack??error);
} finally {
  await context?.close();
  await browser?.close();
  await mkdir(output,{recursive:true});
  await writeFile(path.join(output,completed?'receipt.json':'failed-receipt.json'),JSON.stringify({
    completed,failure,head,productionCommit,harness,runtime,servedSourceHashes:browser?.sources.current??{},
    browser:browser?.browser.version()??null,errors:browser?.errors??[],fixtureSha256:hash(fixtureBytes),
    method:'Actual Chromium public controls and local authored v2 file import, 32 ms presentation clock. DOM and state assertions only.',
    checks
  },null,2)+'\n',{flag:'wx'});
}
if (!completed) throw new Error(failure);
console.log(JSON.stringify({completed,checks:Object.keys(checks),runtimeFiles:Object.keys(runtime).length}));

