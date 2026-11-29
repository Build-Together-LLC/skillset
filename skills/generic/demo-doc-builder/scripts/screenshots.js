#!/usr/bin/env node
// Take screenshots from a JSON plan with Playwright (system Chrome, headless).
//   node screenshots.js plan.json [--only name,name] [--jobs N]
//
// --only retakes just those shots (box records of the others are kept). A shot that needs an earlier shot's state must be
// retaken together with it. Give every shot outside lane "main" its own url. Each context signs in once and the session
// (cookies and local storage) is shared with the other lanes. --jobs N takes up to N lanes at the same time: shots in one lane run in plan order; a shot is in
// lane "main" unless it sets "lane": "name" or "parallel": true. Values like ${DEMO_PASSWORD} in login and fill steps come from
// the environment, so no password is written into the plan.
//
// Optional plan keys: "scale": 2 (device pixel ratio, use 2 for slides and print), per-shot "dismiss": true
// (press Escape and remove stray modals/backdrops before the shot, e.g. Frappe "Session Defaults").
// plan.json
// { "base": "http://localhost:9100" (or "file://{{PLAN_DIR}}" for a local html file), "outDir": "shots", "viewport": {"width":1360,"height":780},
//   "contexts": { "default": {"login": {"url":"/login","fill":{"#login_email":"Administrator","#login_password":"admin"},"submit":"#login_password"}},
//                 "agent":   {"login": {...}} },
//   "shots": [ { "name":"01_settings", "url":"/app/settings", "wait":3000, "context":"default",
//                "steps":[ {"click":"text=Save"}, {"fill":["#name","Sales"]}, {"hover":".icon"}, {"press":"Escape"},
//                          {"wait":800}, {"scroll":".section"}, {"select":["#mode","Online"]}, {"eval":"document.title"} ],
//                "fullPage":false, "element":".card", "clip":[0,0,800,600],
//                "targets":[ {"n":1,"sel":"[data-fieldname=email]"} ] } ] }
//   steps: select takes [selector, value or label]. element shoots one element only. clip is [x, y, width, height] in CSS px.
//   targets records the CSS-pixel box of each selector to <outDir>/boxes.json, so annotate.py can draw rectangles and badges
//   on the right fields without guessing coordinates: {"box": ["01_settings", 1]} in an annotate plan (see annotate.py).
//
// Use throwaway/demo data. Never screenshot real customers, tokens or personal numbers.
const fs = require('fs');
const path = require('path');
const home = process.env.DEMO_DOC_HOME || path.join(process.env.HOME, '.cache', 'demo-doc-builder');
const { chromium } = require(path.join(home, 'node_modules', 'playwright-core'));
const { browserPath } = require('./browser');

const envFill = (v) => String(v).replace(/\$\{(\w+)\}/g, (_, n) => {
  if (process.env[n] === undefined) throw new Error(`The plan uses \${${n}} but that environment variable is not set.`);
  return process.env[n];
});

async function login(page, base, spec) {
  if (!spec) return;
  await page.goto(base + spec.url, { waitUntil: 'domcontentloaded' });
  for (const [sel, val] of Object.entries(spec.fill || {})) await page.fill(sel, envFill(val));
  if (spec.submit) await page.press(spec.submit, 'Enter');
  await page.waitForTimeout(spec.wait || 3500);
}

(async () => {
  const argv = process.argv.slice(2);
  let planFile, only = null, jobs = 1;
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--only') only = String(argv[++i]).split(',');
    else if (argv[i] === '--jobs') jobs = Number(argv[++i]);
    else if (argv[i].startsWith('--') || planFile) throw new Error('unknown argument ' + argv[i]);
    else planFile = argv[i];
  }
  if (!planFile) throw new Error('usage: node screenshots.js plan.json [--only name,name] [--jobs N]');
  if (!Number.isInteger(jobs) || jobs < 1) throw new Error('--jobs needs a whole number, 1 or more');
  const plan = JSON.parse(fs.readFileSync(planFile, 'utf8'));
  const unknown = (only || []).filter((n) => !plan.shots.some((x) => x.name === n));
  if (unknown.length) throw new Error('No such shot: ' + unknown.join(', '));
  plan.base = plan.base.replace('{{PLAN_DIR}}', path.dirname(path.resolve(planFile)));
  const outDir = path.resolve(path.dirname(planFile), plan.outDir || 'shots');
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ executablePath: browserPath(), args: ['--no-sandbox'] });
  const problems = [];
  const boxesFile = path.join(outDir, 'boxes.json');
  const boxes = fs.existsSync(boxesFile) ? JSON.parse(fs.readFileSync(boxesFile, 'utf8')) : {};
  const lanes = new Map();
  for (const shot of plan.shots.filter((x) => !only || only.includes(x.name))) {
    const lane = shot.parallel ? `solo:${shot.name}` : shot.lane || 'main';
    lanes.set(lane, [...(lanes.get(lane) || []), shot]);
  }
  const queue = [...lanes.values()];
  const takeShot = async (page, shot) => {
    if (shot.url) await page.goto(plan.base + shot.url, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(shot.wait ?? 3000);
    if (shot.dismiss) {
      await page.keyboard.press('Escape');
      await page.evaluate(() => {
        document.querySelectorAll('.modal.show .btn-modal-close, .modal.show .modal-header .close').forEach((b) => b.click());
        document.querySelectorAll('.modal-backdrop').forEach((e) => e.remove());
      });
      await page.waitForTimeout(600);
    }
    for (const step of shot.steps || []) {
      if (step.click) await page.locator(step.click).first().click();
      else if (step.fill) await page.fill(step.fill[0], envFill(step.fill[1]));
      else if (step.select) await page.selectOption(step.select[0], step.select[1]);
      else if (step.hover) await page.locator(step.hover).first().hover();
      else if (step.press) await page.keyboard.press(step.press);
      else if (step.scroll) await page.locator(step.scroll).first().scrollIntoViewIfNeeded();
      else if (step.eval) await page.evaluate(step.eval);
      else if (step.mouse) await page.mouse.click(step.mouse[0], step.mouse[1]);
      await page.waitForTimeout(step.wait ?? 600);
    }
    const file = path.join(outDir, shot.name + '.png');
    if (shot.targets) {
      boxes[shot.name] = await page.evaluate((targets) => {
        const out = {};
        for (const t of targets) {
          const el = document.querySelector(t.sel);
          const r = el && el.getBoundingClientRect();
          if (r && r.width && r.height) out[t.n] = [Math.round(r.left + scrollX), Math.round(r.top + scrollY), Math.round(r.right + scrollX), Math.round(r.bottom + scrollY)];
        }
        return out;
      }, shot.targets);
      const missing = shot.targets.filter((t) => !boxes[shot.name][t.n]).map((t) => t.n);
      if (missing.length) problems.push(`[${shot.name}] targets not found: ${missing.join(', ')}`);
    }
    if (shot.element) await page.locator(shot.element).first().screenshot({ path: file });
    else {
      const clip = shot.clip ? { x: shot.clip[0], y: shot.clip[1], width: shot.clip[2], height: shot.clip[3] } : undefined;
      await page.screenshot({ path: file, fullPage: !!shot.fullPage && !clip, clip });
    }
    console.log('shot', file);
  };
  const sessions = new Map();                 // context name -> the signed-in state, so each user signs in once per run
  const openPage = async (name) => {
    const spec = (plan.contexts || {})[name] && plan.contexts[name].login;
    const first = !sessions.has(name);
    let share, giveUp;
    if (first) {
      sessions.set(name, new Promise((resolve, reject) => { share = resolve; giveUp = reject; }));
      sessions.get(name).catch(() => {});     // lanes that wait for it get the error; nobody else has to
    }
    try {
      const state = first ? undefined : await sessions.get(name);
      const ctx = await browser.newContext({ viewport: plan.viewport || { width: 1360, height: 780 }, deviceScaleFactor: plan.scale || 1, storageState: state });
      const page = await ctx.newPage();
      page.on('pageerror', (e) => problems.push(`[${name}] pageerror ${e.message}`));
      page.on('response', (r) => { if (r.status() >= 400 && !/socket\.io|favicon/.test(r.url())) problems.push(`[${name}] ${r.status()} ${r.url().slice(0, 120)}`); });
      if (first) {
        await login(page, plan.base, spec);
        share(await ctx.storageState());
      }
      return page;
    } catch (e) {
      if (first) giveUp(e);
      throw e;
    }
  };
  const failed = [];
  const worker = async () => {
    for (let lane = queue.shift(); lane; lane = queue.shift()) {
      const pages = {};                       // pages are never shared between lanes
      const contextFor = async (name) => pages[name] || (pages[name] = await openPage(name));
      for (const shot of lane) {
        try { await takeShot(await contextFor(shot.context || 'default'), shot); } catch (e) {
          failed.push(`${shot.name}: ${String(e.message).split('\n')[0]}`);
          break;                              // later shots of a lane usually depend on this one
        }
      }
      for (const page of Object.values(pages)) await page.context().close();
    }
  };
  await Promise.all(Array.from({ length: Math.min(jobs, queue.length) }, worker));
  if (Object.keys(boxes).length) fs.writeFileSync(boxesFile, JSON.stringify(boxes, null, 1));
  console.log(problems.length ? 'problems seen while shooting:\n' + problems.join('\n') : 'no console or network problems');
  if (failed.length) console.log('shots that failed (the rest of their lane was skipped):\n' + failed.join('\n'));
  await browser.close();
  if (failed.length) process.exit(1);
})().catch((e) => { console.error(e.message || e); process.exit(1); });
