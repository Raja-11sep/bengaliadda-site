#!/usr/bin/env python3
"""Builds bengaliadda.in: a small static site (GitHub Pages), no framework.

    python3 _src/build.py

Pages are plain HTML written into the repo root. Stories live in _src/stories/*.md:
a few "key: value" lines, a blank line, then the story (blank line = new paragraph, **bold** works).
To publish an approved contest entry, add one .md file there and build again.

The story form talks to Supabase (the Mon Mela project). Give it the URL and the public anon key,
either as environment variables (SUPABASE_URL, SUPABASE_ANON_KEY) or in _src/config.json.
Both values are public by design: the key only lets visitors call submit_adda_entry().
"""
import hashlib
import html
import json
import os
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_src"
SITE = "https://bengaliadda.in"
EMAIL = "bengaliadda.team@gmail.com"
MON_MELA = "https://monmela.in/"
GRIEVANCE_OFFICER = "Dhritisha Palmal"

# This month's গল্পের মেলা. Keep `id` the same as the row in private.adda_editions.
EDITION = {
    "id": "2027-01",
    "month_bn": "জানুয়ারি ২০২৭",
    "month_en": "January 2027",
    "theme_bn": "সেই বন্ধুত্বটা",
    "theme_en": "A friendship you'll never forget",
    "prompt": "এমন একজন বন্ধুর গল্প, যাকে তুমি কোনোদিন ভুলবে না। স্কুলের বেঞ্চ, হস্টেলের ঘর, অফিসের ক্যান্টিন, "
              "বা এক অচেনা শহর, যেখানেই হোক।",
    "closes_iso": "2027-01-20T23:59:59+05:30",
    "closes_bn": "২০ জানুয়ারি",
    "closes_en": "20 January, 11:59 pm",
    "results_bn": "৩১ জানুয়ারি",
    "results_en": "31 January",
    "prize": "₹৫০০",
    "prize_en": "₹500",
}

CATEGORIES = {"moner-kotha": ("মনের কথা", "Stories")}

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট",
             "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]


# ---------------------------------------------------------------- small helpers
def esc(s):
    return html.escape(str(s), quote=True)


def asset(path):
    """Link to a file with a short content hash, so browsers fetch it again after every change."""
    digest = hashlib.sha1((ROOT / path).read_bytes()).hexdigest()[:8]
    return f"{path}?v={digest}"


def bn_date(d):
    return f"{str(d.day).translate(BN_DIGITS)} {BN_MONTHS[d.month - 1]} {str(d.year).translate(BN_DIGITS)}"


def inline_md(text):
    """Escape, then turn **bold** into <strong>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(text))


def load_config():
    """Supabase URL + public key: environment first, then _src/config.json (a copy of the app's env.json works).
    Accepts the new key name (SUPABASE_PUBLISHABLE_KEY) and the old one (SUPABASE_ANON_KEY)."""
    data = {}
    cfg = SRC / "config.json"
    if cfg.exists():
        data = json.loads(cfg.read_text())

    def pick(*names):
        for name in names:
            value = os.environ.get(name) or data.get(name)
            if value:
                return value
        return ""

    return pick("SUPABASE_URL").rstrip("/"), pick("SUPABASE_PUBLISHABLE_KEY", "SUPABASE_ANON_KEY")


def load_stories():
    """Every _src/stories/*.md, newest first."""
    stories = []
    for f in sorted((SRC / "stories").glob("*.md")):
        head, _, body = f.read_text(encoding="utf-8").partition("\n\n")
        meta = dict(line.split(": ", 1) for line in head.splitlines() if ": " in line)
        paras = [p.strip() for p in body.split("\n\n") if p.strip()]
        words = sum(len(p.split()) for p in paras)
        stories.append({
            "slug": f.stem,
            "title": meta["title"],
            "subtitle": meta.get("subtitle", ""),
            "author": meta.get("author", "Bengali Adda"),
            "category": meta.get("category", "moner-kotha"),
            "date": date.fromisoformat(meta["date"]),
            "summary": meta.get("summary", ""),
            "minutes": max(1, round(words / 180)),
            "html": "".join(f"<p>{inline_md(p)}</p>" for p in paras),
        })
    return sorted(stories, key=lambda s: (s["date"], s["slug"]), reverse=True)


# ---------------------------------------------------------------- page frame
LOGO = '<span class="logo" aria-hidden="true">ব</span>'


def header(depth):
    up = "../" * depth
    links = [("golper-mela.html", "গল্পের মেলা"), ("stories.html", "মনের কথা"), ("about.html", "আমাদের কথা")]
    nav = "".join(f'<a href="{up}{href}">{label}</a>' for href, label in links)
    return f"""<header class="top">
  <div class="top-in">
    <a class="brand" href="{up or './'}">{LOGO}<span>Bengali Adda</span></a>
    <nav class="nav" aria-label="Main">{nav}</nav>
    <a class="btn btn-ink btn-sm" href="{up}golper-mela.html#send">গল্প পাঠাও</a>
  </div>
</header>"""


def mon_mela_box():
    return f"""<aside class="mm" aria-label="Mon Mela">
  <p class="mm-name"><span lang="bn">মনমেলা</span> · Mon Mela</p>
  <p>গল্প পড়ে মনে হলো, এমন মানুষের সঙ্গে আলাপ হলে ভালো হতো? Mon Mela finds photo-verified Bengali friends near you. Friendship, not dating.</p>
  <a class="btn btn-gold" href="{MON_MELA}" rel="noopener">Discover Mon Mela</a>
</aside>"""


def footer(depth):
    up = "../" * depth
    links = [("about.html", "আমাদের কথা"), ("community-rules.html", "Community rules"),
             ("contest-terms.html", "Contest terms"), ("privacy-policy.html", "Privacy")]
    nav = "".join(f'<a href="{up}{href}">{label}</a>' for href, label in links)
    return f"""<footer class="foot">
  <div class="foot-in">
    <a class="brand" href="{up or './'}">{LOGO}<span>Bengali Adda</span></a>
    <p class="foot-tag">গল্পে, আড্ডায়, বাঙালিয়ানায়।</p>
    <nav class="foot-links" aria-label="Footer">{nav}</nav>
    <p class="foot-mail">Write to us: <a href="mailto:{EMAIL}">{EMAIL}</a><br>Grievance Officer: {GRIEVANCE_OFFICER}</p>
    <p class="foot-small">From the team behind <a href="{MON_MELA}">Mon Mela</a> · Made in West Bengal · © 2026</p>
    <a class="foot-up" href="#">↑ ওপরে যাও</a>
  </div>
</footer>"""


def page(path, title, desc, body, *, depth=0, api=("", ""), og_type="website", extra_head=""):
    """Write one complete HTML page to `path` (relative to the site root)."""
    up = "../" * depth
    url = f"{SITE}/{'' if path == 'index.html' else path}"
    full_title = title if title.startswith("Bengali Adda") else f"{title} · Bengali Adda"
    api_meta = (f'<meta name="adda-api" content="{esc(api[0])}" data-key="{esc(api[1])}">' if api[0] and api[1] else "")
    doc = f"""<!doctype html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Bengali Adda">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#176B45">
<link rel="icon" href="{up}{asset('favicon.png')}" type="image/png">
<link rel="apple-touch-icon" href="{up}apple-touch-icon.png">
<link rel="preload" href="{up}fonts/anek-bangla-bengali.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}{asset('style.css')}">
{api_meta}{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{header(depth)}
<main id="main">
{body}
</main>
{footer(depth)}
<script src="{up}{asset('site.js')}" defer></script>
</body>
</html>
"""
    out = ROOT / path
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")


# ---------------------------------------------------------------- pieces used on several pages
def contest_card(depth=0, big=False):
    e, up = EDITION, "../" * depth
    return f"""<section class="contest{' contest-big' if big else ''}" aria-labelledby="contest-h">
  <p class="eyebrow">গল্পের মেলা · {e['month_bn']}</p>
  <h2 id="contest-h">{e['theme_bn']}</h2>
  <p class="contest-en">{e['theme_en']}.</p>
  <dl class="facts">
    <div><dt>পুরস্কার</dt><dd>{e['prize']}</dd></div>
    <div><dt>শেষ তারিখ</dt><dd>{e['closes_bn']}</dd></div>
    <div><dt>ফলাফল</dt><dd>{e['results_bn']}</dd></div>
  </dl>
  <a class="btn btn-green" href="{up}golper-mela.html#send">গল্প পাঠাও</a>
</section>"""


def story_row(s, depth=0):
    up = "../" * depth
    cat = CATEGORIES[s["category"]][0]
    return f"""<li class="row">
  <a href="{up}story/{s['slug']}.html">
    <span class="row-cat">{cat}</span>
    <span class="row-title">{esc(s['title'])}</span>
    <span class="row-sub">{esc(s['subtitle'])}</span>
    <span class="row-meta">{esc(s['author'])} · {str(s['minutes']).translate(BN_DIGITS)} মিনিট</span>
  </a>
</li>"""


# ---------------------------------------------------------------- pages
def build_home(stories):
    rows = "".join(story_row(s) for s in stories[:4])
    body = f"""<section class="hero">
  <h1>এখানে গল্প আছে, আড্ডা আছে, তুমিও আছো।</h1>
  <p class="lede">Real stories from Bengali lives, told by the people who lived them. বাংলা, English বা Banglish, যেভাবে খুশি লেখো।</p>
  <div class="hero-btns">
    <a class="btn btn-green" href="golper-mela.html#send">গল্পের মেলায় লেখো</a>
    <a class="btn btn-line" href="stories.html">গল্প পড়ো</a>
  </div>
</section>
{contest_card()}
<section class="pillars" aria-labelledby="pillars-h">
  <h2 id="pillars-h" class="sec">বাংলা আড্ডার তিনটে কোণ</h2>
  <ul>
    <li><span class="pi">✍</span><b>গল্পের মেলা</b><span>প্রতি মাসে একটা বিষয়, একটা সেরা গল্প, {EDITION['prize']} পুরস্কার।</span></li>
    <li><span class="pi">💬</span><b>মনের কথা</b><span>Personal stories and memories from across Bengal.</span></li>
    <li><span class="pi">☕</span><b>চায়ের আড্ডা</b><span>রোজ একটা প্রশ্ন, সবার মত। <em>শিগগিরই আসছে।</em></span></li>
  </ul>
</section>
<section aria-labelledby="latest-h">
  <h2 id="latest-h" class="sec">মনের কথা</h2>
  <ul class="rows">{rows}</ul>
  <a class="more" href="stories.html">সব গল্প দেখো</a>
</section>
{mon_mela_box()}"""
    page("index.html", "Bengali Adda · গল্পে, আড্ডায়, বাঙালিয়ানায়",
         "Real stories from Bengali lives. Write for গল্পের মেলা, our monthly story contest, and read stories from across Bengal.",
         body)


def build_contest(api):
    e = EDITION
    criteria = [("সত্যি আর নিজের", "Originality", 30), ("মন ছুঁয়ে যাওয়া", "Emotional connection", 25),
                ("বলার ধরন", "Storytelling", 25), ("যা মনে থেকে যায়", "Meaning", 20)]
    bars = "".join(f'<li><span>{bn} <small>{en}</small></span><b>{str(pts).translate(BN_DIGITS)}</b>'
                   f'<i style="--w:{pts * 3}%"></i></li>' for bn, en, pts in criteria)
    form_off = "" if api[0] and api[1] else " data-off"
    body = f"""<section class="page-hero">
  <p class="eyebrow">গল্পের মেলা · Story of the Month</p>
  <h1>তোমার জীবনের গল্পটা শোনাও।</h1>
  <p class="lede">Every month, one theme. Write a true story from your own life, in বাংলা, English or Banglish. The best one is published here and wins {e['prize_en']}.</p>
</section>
{contest_card(big=True).replace('href="golper-mela.html#send"', 'href="#send"')}
<section class="prose" aria-labelledby="what-h">
  <h2 id="what-h" class="sec">কী লিখবে?</h2>
  <p>{e['prompt']}</p>
  <p>It can be about the friend who stayed, the one you lost touch with, or someone who became a friend when you least expected it. Simple and honest beats dramatic.</p>
  <ul class="ticks">
    <li>৩০০ থেকে ১,০০০ শব্দ</li>
    <li>নিজের জীবনের সত্যি ঘটনা; অন্যদের নাম চাইলে বদলে দাও</li>
    <li>ছদ্মনামে লেখা যাবে</li>
    <li>এক মাসে একজন একটাই গল্প পাঠাতে পারবে</li>
    <li>পাঠানো বিনামূল্যে; গল্প লেখকেরই থাকবে</li>
  </ul>
</section>
<section aria-labelledby="judge-h">
  <h2 id="judge-h" class="sec">কীভাবে বিচার হবে</h2>
  <p class="sec-sub">A small jury reads every entry. Likes and followers don't count.</p>
  <ol class="bars">{bars}</ol>
</section>
<section aria-labelledby="when-h">
  <h2 id="when-h" class="sec">কবে কী</h2>
  <ol class="steps">
    <li><b>এখন থেকে {e['closes_bn']}</b><span>গল্প পাঠাও (last entries: {e['closes_en']} IST)</span></li>
    <li><b>বিচার</b><span>The jury reads and shortlists</span></li>
    <li><b>{e['results_bn']}</b><span>সেরা গল্প ঘোষণা, এখানে আর আমাদের Instagram-এ</span></li>
  </ol>
</section>
<section class="send" id="send" aria-labelledby="send-h">
  <h2 id="send-h">গল্প পাঠাও</h2>
  <p class="sec-sub">বিষয়: <b>{e['theme_bn']}</b> · শেষ তারিখ {e['closes_bn']}</p>
  <form class="form" id="entry" data-edition="{e['id']}" data-closes="{e['closes_iso']}" novalidate{form_off}>
    <label>ছদ্মনাম বা নাম <small>Shown with your story</small>
      <input name="pen_name" required minlength="2" maxlength="40" autocomplete="nickname"></label>
    <label>ইমেল <small>Only to contact you. Never shown.</small>
      <input name="email" type="email" required maxlength="254" autocomplete="email"></label>
    <label>শহর <small>Optional</small>
      <input name="city" maxlength="40" autocomplete="address-level2"></label>
    <label>গল্পের নাম
      <input name="title" required minlength="3" maxlength="120"></label>
    <label>গল্প <small class="count" aria-live="polite">০ শব্দ · ৩০০–১,০০০</small>
      <textarea name="story" required rows="14" maxlength="12000"></textarea></label>
    <label class="hp" aria-hidden="true">Website <input name="website" tabindex="-1" autocomplete="off"></label>
    <label class="check"><input type="checkbox" name="is_adult" required> আমার বয়স ১৮ বা তার বেশি।</label>
    <label class="check"><input type="checkbox" name="is_original" required> গল্পটা আমার নিজের লেখা, আমার জীবনের সত্যি ঘটনা।</label>
    <label class="check"><input type="checkbox" name="may_publish" required> Bengali Adda এই গল্প প্রকাশ করতে পারে (I keep my copyright). I agree to the <a href="contest-terms.html">contest terms</a>.</label>
    <button class="btn btn-green btn-wide" type="submit">গল্প পাঠাও</button>
    <p class="form-msg" role="status" aria-live="polite"></p>
  </form>
  <div class="thanks" hidden>
    <h3>গল্পটা পেয়েছি। ধন্যবাদ!</h3>
    <p>We'll read it carefully. Results on {e['results_en']}, here and on Instagram. If your story is chosen, we'll write to you before publishing anything.</p>
    {mon_mela_box()}
  </div>
</section>"""
    page("golper-mela.html", f"গল্পের মেলা: {e['theme_bn']}",
         f"Bengali Adda's monthly story contest. This month: {e['theme_en']}. Free to enter, {e['prize_en']} prize, last date {e['closes_en']}.",
         body, api=api)


def build_stories(stories):
    rows = "".join(story_row(s) for s in stories)
    body = f"""<section class="page-hero">
  <p class="eyebrow">মনের কথা</p>
  <h1>বাংলার মানুষের গল্প</h1>
  <p class="lede">Stories and memories from across Bengal. গল্পের মেলার সেরা গল্পগুলোও এখানে আসবে।</p>
</section>
<ul class="rows">{rows}</ul>
{contest_card()}"""
    page("stories.html", "মনের কথা: গল্প", "Stories and memories from across Bengal, on Bengali Adda.", body)


def build_story(s):
    cat = CATEGORIES[s["category"]][0]
    share = f"{SITE}/story/{s['slug']}.html"
    wa = "https://wa.me/?text=" + re.sub(r"\s", "%20", f"{s['title']} – {share}")
    body = f"""<article class="story">
  <header class="story-head">
    <p class="eyebrow"><a href="../stories.html">{cat}</a></p>
    <h1>{esc(s['title'])}</h1>
    <p class="story-sub">{esc(s['subtitle'])}</p>
    <p class="story-meta">{esc(s['author'])} · {bn_date(s['date'])} · {str(s['minutes']).translate(BN_DIGITS)} মিনিট</p>
  </header>
  <div class="prose story-body">{s['html']}</div>
  <div class="share">
    <a class="btn btn-line btn-sm" href="{esc(wa)}" rel="noopener">WhatsApp-এ পাঠাও</a>
    <button class="btn btn-line btn-sm" type="button" data-copy="{esc(share)}">লিংক কপি করো</button>
  </div>
</article>
<p class="story-end">কখনও কখনও একটা আলাপ থেকেই একটা বন্ধুত্ব শুরু হয়।</p>
{mon_mela_box()}
{contest_card(depth=1)}"""
    page(f"story/{s['slug']}.html", s["title"], s["summary"] or s["subtitle"], body, depth=1, og_type="article")


def build_text_page(path, title, desc, eyebrow, h1, paragraphs):
    body = f"""<section class="page-hero">
  <p class="eyebrow">{eyebrow}</p>
  <h1>{h1}</h1>
</section>
<div class="prose legal">{paragraphs}</div>"""
    page(path, title, desc, body)


def build_about():
    build_text_page("about.html", "আমাদের কথা", "What Bengali Adda is and who runs it.", "আমাদের কথা", "Bengali Adda কী?", f"""
<p>Bengali Adda is a home for Bengali stories and conversations: real experiences, memories and everyday life, written by the people who lived them. বাংলা, English বা Banglish, যেভাবে মন চায়।</p>
<p>Our first feature is <a href="golper-mela.html">গল্পের মেলা</a>, a monthly story contest. Every month we share a theme, read every entry carefully, and publish the best story with a small prize.</p>
<h2>Who runs it</h2>
<p>Bengali Adda is run by the small West Bengal team behind <a href="{MON_MELA}">Mon Mela</a>, a friendship app for Bengalis. Bengali Adda is about stories; Mon Mela is where you can meet people. You never need Mon Mela to read, write or win here.</p>
<h2>What we don't do</h2>
<p>No politics, no copied news, no AI-written filler. Nothing you send is published without your permission.</p>
<h2>Contact</h2>
<p>Write to <a href="mailto:{EMAIL}">{EMAIL}</a>. Grievance Officer: {GRIEVANCE_OFFICER}.</p>""")


def build_rules():
    build_text_page("community-rules.html", "Community rules", "How we keep Bengali Adda kind and safe.", "Community rules", "আড্ডার নিয়ম", f"""
<p>Bengali Adda works because people trust it with real stories. These rules apply to everything sent to us.</p>
<ol>
<li><b>Write your own story.</b> No copying from books, websites or other people. No AI-written stories.</li>
<li><b>Protect other people.</b> Don't name or identify anyone without their consent. Change names, places and details when needed.</li>
<li><b>No hate, harassment or threats</b> against anyone, including on religion, caste, gender, language or region.</li>
<li><b>No sexual content, graphic violence</b> or anything involving minors in a harmful way.</li>
<li><b>No accusations against real, identifiable people.</b> Tell your experience, not a public trial.</li>
<li><b>No politics, ads or promotions.</b></li>
</ol>
<p>We read everything before publishing and may refuse or remove any story. If you see something on Bengali Adda that breaks these rules or concerns you, write to <a href="mailto:{EMAIL}">{EMAIL}</a>. Our Grievance Officer, {GRIEVANCE_OFFICER}, acknowledges complaints within 24 hours and resolves them within 7 days; content that is intimate, impersonates someone or is a deepfake is removed within 2 hours of a complaint.</p>""")


def build_terms():
    e = EDITION
    build_text_page("contest-terms.html", "Contest terms", "Rules for গল্পের মেলা, Bengali Adda's monthly story contest.", "গল্পের মেলা", "Contest terms", f"""
<p>These terms apply to every edition of গল্পের মেলা ("the contest") run by Bengali Adda ("we"). By sending a story you agree to them.</p>
<h2>1. Who can enter</h2>
<p>Anyone aged 18 or over. Entry is free. One story per person (per email address) per edition. Members of the jury and their families cannot win.</p>
<h2>2. Your story</h2>
<p>It must be your own original writing, based on a real experience from your life, written for this contest, 300 to 1,000 words, in Bengali, English or a mix. You may change names and details to protect people. No AI-written text, plagiarism or content that breaks our <a href="community-rules.html">community rules</a>.</p>
<h2>3. Dates</h2>
<p>Each edition shows its theme, last date and result date on the contest page. For the {e['month_en']} edition ("{e['theme_bn']}"): entries close on {e['closes_en']} IST and the result is announced on {e['results_en']}. Late entries are not accepted.</p>
<h2>4. Judging</h2>
<p>A jury of two to three people reads every valid entry and scores it on originality and honesty (30), emotional connection (25), storytelling (25) and meaning (20). Likes, shares and followers play no part. The jury's decision is final. If no entry is good enough, we may decide not to award a prize that month.</p>
<h2>5. Prize</h2>
<p>One winner per edition receives {e['prize_en']}, paid by UPI to an account in the winner's name within 15 days of the result, after the winner confirms their identity and age by email. The prize can't be exchanged or transferred. If a winner doesn't reply within 14 days, or breaks these terms, we may pick another entry.</p>
<h2>6. Copyright and publishing</h2>
<p>You keep the copyright of your story. By entering you give Bengali Adda a free, non-exclusive permission to publish it on bengaliadda.in and to share it, or short parts of it, on our social media pages, with your chosen name or pen name. We may correct obvious typing mistakes but won't change the meaning. We will email you before publishing. You can ask us to take your published story down at any time.</p>
<h2>7. Disqualification</h2>
<p>We may disqualify entries that are not original, not true to the writer's experience, harmful to others, sent with a false identity, or sent more than once by the same person.</p>
<h2>8. Changes</h2>
<p>We may change or cancel an edition for reasons outside our control; we will say so on the contest page. Questions: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>""")


def build_privacy():
    build_text_page("privacy-policy.html", "Privacy", "What Bengali Adda collects and why.", "Privacy", "Privacy policy", f"""
<p>Updated 6 December 2026. This covers bengaliadda.in. It is written to follow India's Digital Personal Data Protection Act, 2023.</p>
<h2>What we collect</h2>
<p><b>When you just read:</b> nothing. No accounts, no ads, no tracking cookies, no analytics.</p>
<p><b>When you send a story:</b> your name or pen name, your email, your city (if you give it), and your story. We use them only to run the contest: to read and judge your story, to contact you if it is chosen, and to publish it with your permission.</p>
<h2>Where it is kept</h2>
<p>Entries are stored in a private database (Supabase, Mumbai region) that only our team can read. Your email is never shown on the site or shared.</p>
<h2>How long</h2>
<p>Stories that are not published are deleted about 90 days after that edition's result. Published stories stay online until you ask us to remove them; we then also delete your email.</p>
<h2>Your rights</h2>
<p>You can ask to see, correct or delete what we hold about you, or withdraw your permission to publish, by writing to <a href="mailto:{EMAIL}">{EMAIL}</a>. We reply within 7 days.</p>
<h2>Grievance Officer</h2>
<p>{GRIEVANCE_OFFICER}, <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>""")


def build_404():
    body = """<section class="page-hero">
  <p class="eyebrow">৪০৪</p>
  <h1>এই পাতাটা খুঁজে পাওয়া গেল না।</h1>
  <p class="lede">The page may have moved. <a href="/">Go to the home page</a> or <a href="/golper-mela.html">send your story</a>.</p>
</section>"""
    page("404.html", "Page not found", "This page doesn't exist on Bengali Adda.", body)


# Old pages from when this domain carried a copy of the Mon Mela site. Anyone (or any store listing)
# still using these links lands on the same page at monmela.in.
OLD_MON_MELA_PAGES = ["adda.html", "ambassador.html", "child-safety.html", "creators.html", "delete-account.html",
                      "download.html", "host.html", "join.html", "partners.html", "privacy.html", "terms.html"]


def build_redirects():
    for name in OLD_MON_MELA_PAGES:
        target = MON_MELA + name
        (ROOT / name).write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Mon Mela</title>
<meta name="robots" content="noindex"><link rel="canonical" href="{target}">
<meta http-equiv="refresh" content="0; url={target}"></head>
<body><p>This page moved to <a href="{target}">{target}</a>.</p></body></html>
""", encoding="utf-8")


def build_sitemap(stories):
    today = date.today().isoformat()
    urls = ["", "golper-mela.html", "stories.html", "about.html", "community-rules.html",
            "contest-terms.html", "privacy-policy.html"] + [f"story/{s['slug']}.html" for s in stories]
    items = "".join(f"<url><loc>{SITE}/{u}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    (ROOT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{items}</urlset>\n')
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")


def main():
    api = load_config()
    stories = load_stories()
    build_home(stories)
    build_contest(api)
    build_stories(stories)
    for s in stories:
        build_story(s)
    build_about()
    build_rules()
    build_terms()
    build_privacy()
    build_404()
    build_redirects()
    build_sitemap(stories)
    print(f"built: {len(stories)} stories" + ("" if api[0] and api[1] else
          "  (no SUPABASE_URL / SUPABASE_ANON_KEY: the story form shows 'opening soon')"))


if __name__ == "__main__":
    main()
