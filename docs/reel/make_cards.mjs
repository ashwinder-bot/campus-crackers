// Renders the intro/end cards to PNG. env: PW_DIR, CHROME, OUT_DIR
import { createRequire } from "node:module";
import { writeFileSync } from "node:fs";
const { chromium } = createRequire(`${process.env.PW_DIR}/`)("playwright-core");
const base = `<style>*{box-sizing:border-box}body{margin:0;width:1280px;height:720px;font-family:system-ui,sans-serif;color:#0f1b3d;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.logo{width:72px;height:72px;border-radius:18px;background:linear-gradient(135deg,#3b5bdb,#7048e8);color:#fff;font:700 28px system-ui;display:grid;place-items:center;margin-bottom:22px}
h1{font-size:60px;margin:0 0 10px;letter-spacing:-1px}h2{font-size:26px;font-weight:500;color:#5b6585;margin:0}
.note{margin-top:46px;max-width:900px;background:#fff7e6;color:#8a4b08;border:1px solid #f0c987;border-radius:14px;padding:14px 22px;font-size:19px;line-height:1.45}
.cols{display:flex;gap:28px;margin-top:30px;text-align:left}.col{width:520px;border-radius:16px;padding:22px 26px;font-size:20px;line-height:1.55}
.ok{background:#ebfbee;border:1px solid #b2e2bd}.no{background:#fff0f0;border:1px solid #f0b4b4}.col b{display:block;font-size:22px;margin-bottom:6px}</style>`;
const cards = {
  card1: `${base}<div class="logo">CC</div><h1>Campus Crackers</h1><h2>AI-powered Bennett University Helpdesk</h2>
    <div class="note">Demo recording. Answers in this demo are picked by an offline stand-in (no OpenAI key was available).<br>Narration is AI-generated (text-to-speech).</div>`,
  card2: `${base}<h1 style="font-size:46px">Where the project stands</h1><div class="cols">
    <div class="col ok"><b>Built and tested</b>Ingestion, retrieval, refusal gates, citation and number checks, chat UI, feedback, analytics, admin, evaluation harness.<br>Automated backend and frontend tests pass.</div>
    <div class="col no"><b>Not yet done</b>No call to the OpenAI API yet.<br>Three-prompt comparison built but not run.<br>No OCR for scanned PDFs. Threshold uncalibrated.</div></div>`,
};
const b = await chromium.launch({ executablePath: process.env.CHROME, args: ["--no-sandbox"] });
const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
for (const [name, html] of Object.entries(cards)) {
  await p.setContent(`<!doctype html><meta charset=utf-8>${html}`);
  await p.screenshot({ path: `${process.env.OUT_DIR}/${name}.png` });
}
await b.close();
console.log("cards ok");
