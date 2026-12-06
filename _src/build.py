#!/usr/bin/env python3
"""Builds bengaliadda.in: a small static site (GitHub Pages), no framework.

    python3 _src/build.py

Pages are plain HTML written into the repo root. Every bit of interface text exists in English and
Bengali (see `t()` below); English shows first, and the English / বাংলা button in the header switches.
Stories live in _src/stories/*.md: a few "key: value" lines, a blank line, then the story
(blank line = new paragraph, **bold** works). Stories are shown in the language their writer used.
To publish an approved contest entry, add one .md file there and build again.

The story form talks to Supabase (the Mon Mela project). Give it the URL and the public key, either as
environment variables or in _src/config.json (a copy of the app's env.json works). Both values are public
by design: the key only lets visitors call submit_adda_entry().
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
    "month": ("January 2027", "জানুয়ারি ২০২৭"),
    "theme": ("That one friendship", "সেই বন্ধুত্বটা"),
    "theme_line": ("A friendship you'll never forget.", "এমন এক বন্ধুত্ব, যা কোনোদিন ভুলবে না।"),
    "prompt": ("Tell us about a friend you'll never forget. A school bench, a hostel room, an office canteen "
               "or a new city: wherever it happened.",
               "এমন একজন বন্ধুর গল্প, যাকে তুমি কোনোদিন ভুলবে না। স্কুলের বেঞ্চ, হস্টেলের ঘর, অফিসের ক্যান্টিন, "
               "বা এক অচেনা শহর, যেখানেই হোক।"),
    "closes_iso": "2027-01-20T23:59:59+05:30",
    "closes": ("20 January", "২০ জানুয়ারি"),
    "closes_long": "20 January 2027, 11:59 pm IST",
    "results": ("31 January", "৩১ জানুয়ারি"),
    "prize": ("₹500", "₹৫০০"),
}

CATEGORIES = {"moner-kotha": ("Stories", "মনের কথা")}

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট",
             "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]


# ---------------------------------------------------------------- small helpers
def esc(s):
    return html.escape(str(s), quote=True)


def t(en, bn):
    """The same text in both languages; CSS shows the one that matches <html data-lang>."""
    return f'<span class="l" lang="en">{en}</span><span class="l" lang="bn">{bn}</span>'


def tp(pair):
    return t(pair[0], pair[1])


def bn_num(n):
    return str(n).translate(BN_DIGITS)


def asset(path):
    """Link to a file with a short content hash, so browsers fetch it again after every change."""
    digest = hashlib.sha1((ROOT / path).read_bytes()).hexdigest()[:8]
    return f"{path}?v={digest}"


def dates(d):
    return t(d.strftime("%-d %B %Y"), f"{bn_num(d.day)} {BN_MONTHS[d.month - 1]} {bn_num(d.year)}")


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


def json_ld(data):
    """Structured data for Google (who we are, what a page is)."""
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"


ORGANIZATION = {"@type": "Organization", "name": "Bengali Adda", "url": SITE + "/",
                "logo": SITE + "/apple-touch-icon.png", "email": EMAIL}


# ---------------------------------------------------------------- page frame
LOGO = '<span class="logo" aria-hidden="true">ব</span>'


def lang_button():
    """Shows the language you can switch TO."""
    return ('<button class="lang" type="button" data-lang-toggle aria-label="Switch language / ভাষা বদলাও">'
            '<span class="l" lang="en">বাংলা</span><span class="l" lang="bn">English</span></button>')


def header(depth):
    up = "../" * depth
    links = [("golper-mela.html", ("Story contest", "গল্পের মেলা")), ("stories.html", ("Stories", "মনের কথা")),
             ("about.html", ("About", "আমাদের কথা"))]
    nav = "".join(f'<a href="{up}{href}">{tp(label)}</a>' for href, label in links)
    return f"""<header class="top">
  <div class="top-in">
    <a class="brand" href="{up or './'}">{LOGO}<span>Bengali Adda</span></a>
    <nav class="nav" aria-label="Main">{nav}</nav>
    {lang_button()}
    <a class="btn btn-ink btn-sm write" href="{up}golper-mela.html#send">{t("Write", "গল্প পাঠাও")}</a>
  </div>
</header>"""


def mon_mela_box():
    return f"""<aside class="mm" aria-label="Mon Mela">
  <p class="mm-name"><span lang="bn">মনমেলা</span> · Mon Mela</p>
  <p>{t("Read a story and wished you could meet someone like that? Mon Mela finds photo-verified Bengali friends near you. Friendship, not dating.",
        "গল্প পড়ে মনে হলো, এমন মানুষের সঙ্গে আলাপ হলে ভালো হতো? মনমেলা খুঁজে দেয় কাছের ছবি-যাচাই করা বাঙালি বন্ধু। ডেটিং নয়, বন্ধুত্ব।")}</p>
  <a class="btn btn-gold" href="{MON_MELA}" rel="noopener">{t("Discover Mon Mela", "মনমেলা দেখো")}</a>
</aside>"""


def footer(depth):
    up = "../" * depth
    links = [("about.html", ("About", "আমাদের কথা")), ("community-rules.html", ("Community rules", "আড্ডার নিয়ম")),
             ("contest-terms.html", ("Contest terms", "প্রতিযোগিতার শর্ত")), ("privacy-policy.html", ("Privacy", "প্রাইভেসি"))]
    nav = "".join(f'<a href="{up}{href}">{tp(label)}</a>' for href, label in links)
    return f"""<footer class="foot">
  <div class="foot-in">
    <a class="brand" href="{up or './'}">{LOGO}<span>Bengali Adda</span></a>
    <p class="foot-tag" lang="bn">গল্পে, আড্ডায়, বাঙালিয়ানায়।</p>
    <nav class="foot-links" aria-label="Footer">{nav}</nav>
    <p class="foot-mail">{t("Write to us", "আমাদের লেখো")}: <a href="mailto:{EMAIL}">{EMAIL}</a><br>{t("Grievance Officer", "অভিযোগ আধিকারিক")}: {GRIEVANCE_OFFICER}</p>
    <p class="foot-small">{t("From the team behind", "যাঁরা বানিয়েছেন")} <a href="{MON_MELA}">Mon Mela</a> · {t("Made in West Bengal", "পশ্চিমবঙ্গে তৈরি")} · © 2026</p>
    <a class="foot-up" href="#">↑ {t("Back to top", "ওপরে যাও")}</a>
  </div>
</footer>"""


# Runs before the page paints, so a reader who chose বাংলা never sees English flash first.
LANG_BOOT = ("<script>try{var l=localStorage.getItem('ba-lang');if(l==='bn'||l==='en')"
             "document.documentElement.dataset.lang=l}catch(e){}</script>")


def page(path, title, desc, body, *, depth=0, api=("", ""), og_type="website", ld=None):
    """Write one complete HTML page to `path` (relative to the site root)."""
    up = "../" * depth
    url = f"{SITE}/{'' if path == 'index.html' else path}"
    full_title = title if title.startswith("Bengali Adda") else f"{title} · Bengali Adda"
    api_meta = (f'<meta name="adda-api" content="{esc(api[0])}" data-key="{esc(api[1])}">\n' if api[0] and api[1] else "")
    structured = json_ld(ld) + "\n" if ld else ""
    doc = f"""<!doctype html>
<html lang="en" data-lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{LANG_BOOT}
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Bengali Adda">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/og.png">
<meta property="og:locale" content="en_IN">
<meta property="og:locale:alternate" content="bn_IN">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#176B45">
<link rel="icon" href="{up}{asset('favicon.png')}" type="image/png">
<link rel="apple-touch-icon" href="{up}apple-touch-icon.png">
<link rel="preload" href="{up}fonts/anek-bangla-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}{asset('style.css')}">
{api_meta}{structured}</head>
<body>
<a class="skip" href="#main">{t("Skip to content", "মূল লেখায় যাও")}</a>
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
def contest_card(depth=0, big=False, href=None):
    e, up = EDITION, "../" * depth
    link = href or f"{up}golper-mela.html#send"
    return f"""<section class="contest{' contest-big' if big else ''}" aria-labelledby="contest-h">
  <p class="eyebrow">{t("Story contest", "গল্পের মেলা")} · {tp(e['month'])}</p>
  <h2 id="contest-h">{tp(e['theme'])}</h2>
  <p class="contest-en">{tp(e['theme_line'])}</p>
  <dl class="facts">
    <div><dt>{t("Prize", "পুরস্কার")}</dt><dd>{tp(e['prize'])}</dd></div>
    <div><dt>{t("Last date", "শেষ তারিখ")}</dt><dd>{tp(e['closes'])}</dd></div>
    <div><dt>{t("Result", "ফলাফল")}</dt><dd>{tp(e['results'])}</dd></div>
  </dl>
  <a class="btn btn-green" href="{link}">{t("Send your story", "গল্প পাঠাও")}</a>
</section>"""


def story_row(s, depth=0):
    up = "../" * depth
    return f"""<li class="row">
  <a href="{up}story/{s['slug']}.html">
    <span class="row-cat">{tp(CATEGORIES[s['category']])}</span>
    <span class="row-title">{esc(s['title'])}</span>
    <span class="row-sub">{esc(s['subtitle'])}</span>
    <span class="row-meta">{esc(s['author'])} · {t(f"{s['minutes']} min read", f"{bn_num(s['minutes'])} মিনিট")}</span>
  </a>
</li>"""


# ---------------------------------------------------------------- pages
def build_home(stories):
    rows = "".join(story_row(s) for s in stories[:4])
    e = EDITION
    body = f"""<section class="hero">
  <h1>{t("There are stories here, there's adda here, and there's you.", "এখানে গল্প আছে, আড্ডা আছে, তুমিও আছো।")}</h1>
  <p class="lede">{t("Real stories from Bengali lives, told by the people who lived them. Write in English, বাংলা or Banglish, however you like.",
                     "বাঙালি জীবনের সত্যি গল্প, যাঁরা বেঁচেছেন তাঁদের কলমে। বাংলা, English বা Banglish, যেভাবে খুশি লেখো।")}</p>
  <div class="hero-btns">
    <a class="btn btn-green" href="golper-mela.html#send">{t("Write for the contest", "গল্পের মেলায় লেখো")}</a>
    <a class="btn btn-line" href="stories.html">{t("Read stories", "গল্প পড়ো")}</a>
  </div>
</section>
{contest_card()}
<section class="pillars" aria-labelledby="pillars-h">
  <h2 id="pillars-h" class="sec">{t("Three corners of the adda", "বাংলা আড্ডার তিনটে কোণ")}</h2>
  <ul>
    <li><span class="pi">✍</span><b>{t("Story contest", "গল্পের মেলা")}</b><span>{t(f"One theme a month, one best story, a {e['prize'][0]} prize.", f"প্রতি মাসে একটা বিষয়, একটা সেরা গল্প, {e['prize'][1]} পুরস্কার।")}</span></li>
    <li><span class="pi">💬</span><b>{t("Stories", "মনের কথা")}</b><span>{t("Personal stories and memories from across Bengal.", "সারা বাংলার মানুষের গল্প আর স্মৃতি।")}</span></li>
    <li><span class="pi">☕</span><b>{t("Daily question", "চায়ের আড্ডা")}</b><span>{t("One question a day, everyone's opinion.", "রোজ একটা প্রশ্ন, সবার মত।")} <em>{t("Coming soon.", "শিগগিরই আসছে।")}</em></span></li>
  </ul>
</section>
<section aria-labelledby="latest-h">
  <h2 id="latest-h" class="sec">{t("Stories", "মনের কথা")}</h2>
  <ul class="rows">{rows}</ul>
  <a class="more" href="stories.html">{t("See all stories", "সব গল্প দেখো")}</a>
</section>
{mon_mela_box()}"""
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "Bengali Adda", "alternateName": "বাংলা আড্ডা", "url": SITE + "/",
         "inLanguage": ["en-IN", "bn-IN"], "publisher": {"@id": SITE + "/#org"}},
        dict(ORGANIZATION, **{"@id": SITE + "/#org"})]}
    page("index.html", "Bengali Adda · Real Bengali stories and a monthly story contest",
         "Real stories from Bengali lives, in English, Bengali or Banglish. Write for our monthly story contest "
         "(গল্পের মেলা) and read stories from across Bengal.", body, ld=ld)


def build_contest(api):
    e = EDITION
    criteria = [(("Original and true", "সত্যি আর নিজের"), 30), (("Touches the heart", "মন ছুঁয়ে যাওয়া"), 25),
                (("Storytelling", "বলার ধরন"), 25), (("Stays with you", "যা মনে থেকে যায়"), 20)]
    bars = "".join(f'<li><span>{tp(label)}</span><b>{t(str(pts), bn_num(pts))}</b><i style="--w:{pts * 3}%"></i></li>'
                   for label, pts in criteria)
    ticks = "".join(f"<li>{t(en, bn)}</li>" for en, bn in [
        ("300 to 1,000 words", "৩০০ থেকে ১,০০০ শব্দ"),
        ("A true story from your own life; change other people's names if you like", "নিজের জীবনের সত্যি ঘটনা; অন্যদের নাম চাইলে বদলে দাও"),
        ("A pen name is fine", "ছদ্মনামে লেখা যাবে"),
        ("One story per person each month", "এক মাসে একজন একটাই গল্প পাঠাতে পারবে"),
        ("Free to enter; the story stays yours", "পাঠানো বিনামূল্যে; গল্প লেখকেরই থাকবে")])
    form_off = "" if api[0] and api[1] else " data-off"
    body = f"""<section class="page-hero">
  <p class="eyebrow">{t("Golper Mela · Story of the Month", "গল্পের মেলা · মাসের সেরা গল্প")}</p>
  <h1>{t("Tell us the story of your life.", "তোমার জীবনের গল্পটা শোনাও।")}</h1>
  <p class="lede">{t(f"Every month, one theme. Write a true story from your own life in English, বাংলা or Banglish. The best one is published here and wins {e['prize'][0]}.",
                     f"প্রতি মাসে একটা বিষয়। নিজের জীবনের সত্যি গল্প লেখো, বাংলা, English বা Banglish-এ। সেরা গল্পটা এখানে প্রকাশ হবে, আর লেখক পাবেন {e['prize'][1]}।")}</p>
</section>
{contest_card(big=True, href="#send")}
<section class="prose" aria-labelledby="what-h">
  <h2 id="what-h" class="sec">{t("What to write", "কী লিখবে?")}</h2>
  <p>{tp(e['prompt'])}</p>
  <p>{t("It can be about the friend who stayed, the one you lost touch with, or someone who became a friend when you least expected it. Simple and honest beats dramatic.",
        "যে বন্ধু থেকে গেছে, যার সঙ্গে আর যোগাযোগ নেই, বা যে হঠাৎ করে বন্ধু হয়ে গেছে, যে কারও গল্প হতে পারে। নাটকীয় নয়, সত্যি আর সহজ গল্পই জেতে।")}</p>
  <ul class="ticks">{ticks}</ul>
</section>
<section aria-labelledby="judge-h">
  <h2 id="judge-h" class="sec">{t("How we judge", "কীভাবে বিচার হবে")}</h2>
  <p class="sec-sub">{t("A small jury reads every entry. Likes and followers don't count.", "ছোট একটা বিচারকমণ্ডলী প্রতিটা গল্প পড়বে। লাইক বা ফলোয়ারের কোনো ভূমিকা নেই।")}</p>
  <ol class="bars">{bars}</ol>
</section>
<section aria-labelledby="when-h">
  <h2 id="when-h" class="sec">{t("Dates", "কবে কী")}</h2>
  <ol class="steps">
    <li><b>{t(f"Now to {e['closes'][0]}", f"এখন থেকে {e['closes'][1]}")}</b><span>{t(f"Send your story (last entries: {e['closes_long']})", "গল্প পাঠাও (শেষ সময় রাত ১১:৫৯)")}</span></li>
    <li><b>{t("Judging", "বিচার")}</b><span>{t("The jury reads and shortlists", "বিচারকরা পড়বেন, বাছাই করবেন")}</span></li>
    <li><b>{tp(e['results'])}</b><span>{t("Best story announced, here and on our Instagram", "সেরা গল্প ঘোষণা, এখানে আর আমাদের Instagram-এ")}</span></li>
  </ol>
</section>
<section class="send" id="send" aria-labelledby="send-h">
  <h2 id="send-h">{t("Send your story", "গল্প পাঠাও")}</h2>
  <p class="sec-sub">{t("Theme", "বিষয়")}: <b>{tp(e['theme'])}</b> · {t("last date", "শেষ তারিখ")} {tp(e['closes'])}</p>
  <form class="form" id="entry" data-edition="{e['id']}" data-closes="{e['closes_iso']}" novalidate{form_off}>
    <label>{t("Name or pen name", "ছদ্মনাম বা নাম")} <small>{t("Shown with your story", "গল্পের সঙ্গে দেখানো হবে")}</small>
      <input name="pen_name" required minlength="2" maxlength="40" autocomplete="nickname"></label>
    <label>{t("Email", "ইমেল")} <small>{t("Only to contact you. Never shown.", "শুধু তোমার সঙ্গে যোগাযোগের জন্য। কোথাও দেখানো হবে না।")}</small>
      <input name="email" type="email" required maxlength="254" autocomplete="email"></label>
    <label>{t("City", "শহর")} <small>{t("Optional", "না দিলেও চলবে")}</small>
      <input name="city" maxlength="40" autocomplete="address-level2"></label>
    <label>{t("Story title", "গল্পের নাম")}
      <input name="title" required minlength="3" maxlength="120"></label>
    <label>{t("Your story", "গল্প")} <small class="count" aria-live="polite"></small>
      <textarea name="story" required rows="14" maxlength="12000"></textarea></label>
    <label class="hp" aria-hidden="true">Website <input name="website" tabindex="-1" autocomplete="off"></label>
    <label class="check"><input type="checkbox" name="is_adult" required> <span>{t("I am 18 or older.", "আমার বয়স ১৮ বা তার বেশি।")}</span></label>
    <label class="check"><input type="checkbox" name="is_original" required> <span>{t("I wrote this myself, and it happened in my life.", "গল্পটা আমার নিজের লেখা, আমার জীবনের সত্যি ঘটনা।")}</span></label>
    <label class="check"><input type="checkbox" name="may_publish" required> <span>{t('Bengali Adda may publish this story (I keep my copyright), and I agree to the <a href="contest-terms.html">contest terms</a>.',
        'Bengali Adda এই গল্প প্রকাশ করতে পারে (কপিরাইট আমারই থাকবে), আর আমি <a href="contest-terms.html">প্রতিযোগিতার শর্ত</a> মানছি।')}</span></label>
    <button class="btn btn-green btn-wide" type="submit">{t("Send my story", "গল্প পাঠাও")}</button>
    <p class="form-msg" role="status" aria-live="polite"></p>
  </form>
  <div class="thanks" hidden>
    <h3>{t("We got your story. Thank you!", "গল্পটা পেয়েছি। ধন্যবাদ!")}</h3>
    <p>{t(f"We'll read it carefully. Results on {e['results'][0]}, here and on Instagram. If your story is chosen, we'll write to you before publishing anything.",
          f"আমরা যত্ন করে পড়ব। ফলাফল {e['results'][1]}, এখানে আর Instagram-এ। তোমার গল্প বাছাই হলে, প্রকাশ করার আগে তোমাকে ইমেল করব।")}</p>
    {mon_mela_box()}
  </div>
</section>"""
    page("golper-mela.html", f"Story contest: {e['theme'][0]} ({e['theme'][1]})",
         f"Bengali Adda's monthly story contest. This month: {e['theme_line'][0]} Free to enter, {e['prize'][0]} prize, "
         f"last date {e['closes_long']}.", body, api=api)


def build_stories(stories):
    rows = "".join(story_row(s) for s in stories)
    body = f"""<section class="page-hero">
  <p class="eyebrow">{t("Stories", "মনের কথা")}</p>
  <h1>{t("Stories from Bengal", "বাংলার মানুষের গল্প")}</h1>
  <p class="lede">{t("Stories and memories from across Bengal. The best stories from our monthly contest will appear here too.",
                     "সারা বাংলার মানুষের গল্প আর স্মৃতি। গল্পের মেলার সেরা গল্পগুলোও এখানে আসবে।")}</p>
</section>
<ul class="rows">{rows}</ul>
{contest_card()}"""
    page("stories.html", "Stories", "Stories and memories from across Bengal, on Bengali Adda.", body)


def build_story(s):
    share = f"{SITE}/story/{s['slug']}.html"
    wa = "https://wa.me/?text=" + re.sub(r"\s", "%20", f"{s['title']} – {share}")
    body = f"""<article class="story">
  <header class="story-head">
    <p class="eyebrow"><a href="../stories.html">{tp(CATEGORIES[s['category']])}</a></p>
    <h1>{esc(s['title'])}</h1>
    <p class="story-sub">{esc(s['subtitle'])}</p>
    <p class="story-meta">{esc(s['author'])} · {dates(s['date'])} · {t(f"{s['minutes']} min read", f"{bn_num(s['minutes'])} মিনিট")}</p>
  </header>
  <div class="prose story-body">{s['html']}</div>
  <div class="share">
    <a class="btn btn-line btn-sm" href="{esc(wa)}" rel="noopener">{t("Share on WhatsApp", "WhatsApp-এ পাঠাও")}</a>
    <button class="btn btn-line btn-sm" type="button" data-copy="{esc(share)}">{t("Copy link", "লিংক কপি করো")}</button>
  </div>
</article>
<p class="story-end">{t("Sometimes one conversation is where a friendship begins.", "কখনও কখনও একটা আলাপ থেকেই একটা বন্ধুত্ব শুরু হয়।")}</p>
{mon_mela_box()}
{contest_card(depth=1)}"""
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": s["title"],
          "description": s["summary"] or s["subtitle"], "datePublished": s["date"].isoformat(),
          "author": {"@type": "Organization" if "team" in s["author"].lower() else "Person", "name": s["author"]},
          "publisher": ORGANIZATION, "image": SITE + "/og.png", "mainEntityOfPage": share}
    page(f"story/{s['slug']}.html", s["title"], s["summary"] or s["subtitle"], body, depth=1, og_type="article", ld=ld)


def build_text_page(path, title, desc, eyebrow, h1, content, english_only=False):
    note = (f'<p class="en-only l" lang="bn">এই পাতাটি শুধু ইংরেজিতে আছে। কোনো প্রশ্ন থাকলে <a href="mailto:{EMAIL}">{EMAIL}</a>-এ লেখো।</p>'
            if english_only else "")
    body = f"""<section class="page-hero">
  <p class="eyebrow">{eyebrow}</p>
  <h1>{h1}</h1>
</section>
<div class="prose legal">{note}{content}</div>"""
    page(path, title, desc, body)


def build_about():
    content = f"""
<p>{t("Bengali Adda is a home for Bengali stories and conversations: real experiences, memories and everyday life, written by the people who lived them, in English, বাংলা or Banglish.",
      "Bengali Adda বাংলা গল্প আর আড্ডার জায়গা: সত্যি অভিজ্ঞতা, স্মৃতি আর রোজকার জীবন, যাঁরা বেঁচেছেন তাঁদেরই লেখায়, বাংলা, English বা Banglish-এ।")}</p>
<p>{t('Our first feature is the <a href="golper-mela.html">story contest (গল্পের মেলা)</a>. Every month we share a theme, read every entry carefully, and publish the best story with a small prize.',
      'আমাদের প্রথম উদ্যোগ <a href="golper-mela.html">গল্পের মেলা</a>। প্রতি মাসে একটা বিষয়, প্রতিটা গল্প যত্ন করে পড়া, আর সেরা গল্পটা প্রকাশ, সঙ্গে ছোট্ট পুরস্কার।')}</p>
<h2>{t("Who runs it", "কারা চালায়")}</h2>
<p>{t(f'Bengali Adda is run by the small West Bengal team behind <a href="{MON_MELA}">Mon Mela</a>, a friendship app for Bengalis. Bengali Adda is about stories; Mon Mela is where you can meet people. You never need Mon Mela to read, write or win here.',
      f'Bengali Adda চালায় পশ্চিমবঙ্গের সেই ছোট দলটা, যারা বানিয়েছে <a href="{MON_MELA}">মনমেলা</a>, বাঙালিদের বন্ধুত্বের অ্যাপ। Bengali Adda গল্পের জায়গা; মনমেলা মানুষের সঙ্গে আলাপের। এখানে পড়তে, লিখতে বা জিততে মনমেলা লাগবে না।')}</p>
<h2>{t("What we don't do", "যা আমরা করি না")}</h2>
<p>{t("No politics, no copied news, no AI-written filler. Nothing you send is published without your permission.",
      "রাজনীতি নয়, কপি করা খবর নয়, AI দিয়ে লেখা ভরাট নয়। তোমার অনুমতি ছাড়া কিছুই প্রকাশ হয় না।")}</p>
<h2>{t("Contact", "যোগাযোগ")}</h2>
<p>{t("Write to", "লেখো")} <a href="mailto:{EMAIL}">{EMAIL}</a>. {t("Grievance Officer", "অভিযোগ আধিকারিক")}: {GRIEVANCE_OFFICER}.</p>"""
    build_text_page("about.html", "About", "What Bengali Adda is and who runs it.",
                    t("About", "আমাদের কথা"), t("What is Bengali Adda?", "Bengali Adda কী?"), content)


def build_rules():
    rules = [
        ("<b>Write your own story.</b> No copying from books, websites or other people. No AI-written stories.",
         "<b>নিজের গল্প লেখো।</b> বই, ওয়েবসাইট বা অন্যের লেখা থেকে কপি নয়। AI দিয়ে লেখা গল্প নয়।"),
        ("<b>Protect other people.</b> Don't name or identify anyone without their consent. Change names, places and details when needed.",
         "<b>অন্যদের সম্মান রাখো।</b> কারও অনুমতি ছাড়া তাঁর নাম বা পরিচয় দিও না। দরকারে নাম, জায়গা, খুঁটিনাটি বদলে দাও।"),
        ("<b>No hate, harassment or threats</b> against anyone, including on religion, caste, gender, language or region.",
         "<b>ঘৃণা, হয়রানি বা হুমকি নয়</b>, কারও বিরুদ্ধে নয়, ধর্ম, জাত, লিঙ্গ, ভাষা বা অঞ্চল নিয়েও নয়।"),
        ("<b>No sexual content or graphic violence</b>, and nothing that harms minors.",
         "<b>যৌন বিষয়বস্তু বা নৃশংস হিংসা নয়</b>, আর শিশুদের ক্ষতি করে এমন কিছুই নয়।"),
        ("<b>No accusations against real, identifiable people.</b> Tell your experience, not a public trial.",
         "<b>চেনা যায় এমন কারও বিরুদ্ধে অভিযোগ নয়।</b> নিজের অভিজ্ঞতা বলো, বিচারসভা নয়।"),
        ("<b>No politics, ads or promotions.</b>", "<b>রাজনীতি, বিজ্ঞাপন বা প্রচার নয়।</b>"),
    ]
    items = "".join(f"<li>{t(en, bn)}</li>" for en, bn in rules)
    content = f"""
<p>{t("Bengali Adda works because people trust it with real stories. These rules apply to everything sent to us.",
      "মানুষ নিজের সত্যি গল্প আমাদের ভরসা করে পাঠান। আমাদের কাছে আসা সব লেখায় এই নিয়মগুলো খাটে।")}</p>
<ol>{items}</ol>
<p>{t(f'We read everything before publishing and may refuse or remove any story. If something on Bengali Adda breaks these rules or worries you, write to <a href="mailto:{EMAIL}">{EMAIL}</a>. Our Grievance Officer, {GRIEVANCE_OFFICER}, acknowledges complaints within 24 hours and resolves them within 7 days; intimate content, impersonation or deepfakes are removed within 2 hours of a complaint.',
      f'প্রকাশের আগে আমরা সব পড়ি, আর যে কোনো লেখা বাদ দিতে বা সরাতে পারি। এখানে কিছু নিয়ম ভাঙলে বা তোমার চিন্তা হলে লেখো <a href="mailto:{EMAIL}">{EMAIL}</a>-এ। আমাদের অভিযোগ আধিকারিক {GRIEVANCE_OFFICER} ২৪ ঘণ্টার মধ্যে অভিযোগ গ্রহণ করেন, ৭ দিনের মধ্যে সমাধান করেন; অন্তরঙ্গ ছবি, ছদ্মবেশ বা ডিপফেক অভিযোগের ২ ঘণ্টার মধ্যে সরানো হয়।')}</p>"""
    build_text_page("community-rules.html", "Community rules", "How we keep Bengali Adda kind and safe.",
                    t("Community rules", "আড্ডার নিয়ম"), t("Rules of the adda", "আড্ডার নিয়ম"), content)


def build_terms():
    e = EDITION
    content = f"""
<p>These terms apply to every edition of Golper Mela (গল্পের মেলা), "the contest", run by Bengali Adda ("we"). By sending a story you agree to them.</p>
<h2>1. Who can enter</h2>
<p>Anyone aged 18 or over. Entry is free. One story per person (per email address) per edition. Members of the jury and their families cannot win.</p>
<h2>2. Your story</h2>
<p>It must be your own original writing, based on a real experience from your life, written for this contest, 300 to 1,000 words, in Bengali, English or a mix. You may change names and details to protect people. No AI-written text, plagiarism or content that breaks our <a href="community-rules.html">community rules</a>.</p>
<h2>3. Dates</h2>
<p>Each edition shows its theme, last date and result date on the contest page. For the {e['month'][0]} edition ("{e['theme'][0]}", {e['theme'][1]}): entries close on {e['closes_long']} and the result is announced on {e['results'][0]}. Late entries are not accepted.</p>
<h2>4. Judging</h2>
<p>A jury of two to three people reads every valid entry and scores it on originality and honesty (30), emotional connection (25), storytelling (25) and meaning (20). Likes, shares and followers play no part. The jury's decision is final. If no entry is good enough, we may decide not to award a prize that month.</p>
<h2>5. Prize</h2>
<p>One winner per edition receives {e['prize'][0]}, paid by UPI to an account in the winner's name within 15 days of the result, after the winner confirms their identity and age by email. The prize can't be exchanged or transferred. If a winner doesn't reply within 14 days, or breaks these terms, we may pick another entry.</p>
<h2>6. Copyright and publishing</h2>
<p>You keep the copyright of your story. By entering you give Bengali Adda a free, non-exclusive permission to publish it on bengaliadda.in and to share it, or short parts of it, on our social media pages, with your chosen name or pen name. We may correct obvious typing mistakes but won't change the meaning. We will email you before publishing. You can ask us to take your published story down at any time.</p>
<h2>7. Disqualification</h2>
<p>We may disqualify entries that are not original, not true to the writer's experience, harmful to others, sent with a false identity, or sent more than once by the same person.</p>
<h2>8. Changes</h2>
<p>We may change or cancel an edition for reasons outside our control; we will say so on the contest page. Questions: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>"""
    build_text_page("contest-terms.html", "Contest terms", "Rules for Golper Mela, Bengali Adda's monthly story contest.",
                    t("Story contest", "গল্পের মেলা"), "Contest terms", content, english_only=True)


def build_privacy():
    content = f"""
<p>Updated 6 December 2026. This covers bengaliadda.in. It is written to follow India's Digital Personal Data Protection Act, 2023.</p>
<h2>What we collect</h2>
<p><b>When you just read:</b> nothing. No accounts, no ads, no tracking cookies, no analytics. Your language choice (English or Bengali) is saved only in your own browser.</p>
<p><b>When you send a story:</b> your name or pen name, your email, your city (if you give it), and your story. We use them only to run the contest: to read and judge your story, to contact you if it is chosen, and to publish it with your permission.</p>
<h2>Where it is kept</h2>
<p>Entries are stored in a private database (Supabase, Mumbai region) that only our team can read. Your email is never shown on the site or shared.</p>
<h2>How long</h2>
<p>Stories that are not published are deleted about 90 days after that edition's result. Published stories stay online until you ask us to remove them; we then also delete your email.</p>
<h2>Your rights</h2>
<p>You can ask to see, correct or delete what we hold about you, or withdraw your permission to publish, by writing to <a href="mailto:{EMAIL}">{EMAIL}</a>. We reply within 7 days.</p>
<h2>Grievance Officer</h2>
<p>{GRIEVANCE_OFFICER}, <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>"""
    build_text_page("privacy-policy.html", "Privacy", "What Bengali Adda collects and why.",
                    t("Privacy", "প্রাইভেসি"), "Privacy policy", content, english_only=True)


def build_404():
    body = f"""<section class="page-hero">
  <p class="eyebrow">404</p>
  <h1>{t("We couldn't find this page.", "এই পাতাটা খুঁজে পাওয়া গেল না।")}</h1>
  <p class="lede">{t('It may have moved. <a href="/">Go to the home page</a> or <a href="/golper-mela.html">send your story</a>.',
                     'পাতাটা হয়তো সরে গেছে। <a href="/">হোম পেজে যাও</a> বা <a href="/golper-mela.html">গল্প পাঠাও</a>।')}</p>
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
