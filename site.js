// Bengali Adda: the story form and the "copy link" button. No libraries.
(() => {
  const BN = '০১২৩৪৫৬৭৮৯';
  const bn = (n) => n.toLocaleString('en-IN').replace(/\d/g, (d) => BN[d]);   // 1234 -> ১,২৩৪
  const words = (s) => (s.trim() ? s.trim().split(/\s+/).length : 0);          // same rule as the database

  // ---------------------------------------------------------------- English / বাংলা
  // The page starts in English (or the saved choice, set before paint in <head>). The button flips it
  // and remembers the choice in this browser only.
  const root = document.documentElement;
  const lang = () => root.dataset.lang || 'en';
  document.querySelectorAll('[data-lang-toggle]').forEach((btn) => {
    btn.addEventListener('click', () => {
      root.dataset.lang = lang() === 'en' ? 'bn' : 'en';
      root.lang = lang();
      try { localStorage.setItem('ba-lang', lang()); } catch { /* private mode: just don't remember */ }
      document.dispatchEvent(new Event('ba-lang'));
    });
  });
  root.lang = lang();

  // ---------------------------------------------------------------- copy a story link
  document.querySelectorAll('[data-copy]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(btn.dataset.copy);
        btn.textContent = lang() === 'bn' ? 'কপি হয়েছে ✓' : 'Copied ✓';
      } catch {
        prompt('Copy this link:', btn.dataset.copy);
      }
    });
  });

  // ---------------------------------------------------------------- the গল্পের মেলা form
  const form = document.getElementById('entry');
  if (!form) return;
  const msg = form.querySelector('.form-msg');
  const count = form.querySelector('.count');
  const story = form.elements.story;
  const api = document.querySelector('meta[name="adda-api"]');

  // Everything the form says, in both languages. Keys match the answers of submit_adda_entry().
  const TEXT = {
    en: {
      soon: 'Entries open soon.',
      notyet: 'Sending opens on Monday, 8 December. Start writing in your notes and send it from Monday!',
      ended: 'Entries are closed. Thank you to everyone who wrote! The result comes on 15 February.',
      count: (n) => `${n.toLocaleString('en-IN')} words · 200–1,000`,
      sending: 'Sending…',
      send: 'Send my story',
      closed: 'Entries are not open right now.',
      invalid: 'Please fill in your name and story title, and tick the box.',
      bad_contact: 'Please give a valid email or a 10-digit mobile number.',
      too_short: 'Your story needs at least 200 words.',
      too_long: 'Please keep your story within 1,000 words.',
      duplicate: 'A story from this email or mobile has already arrived. One story per person.',
      busy: 'Lots of people are sending stories right now. Please try again in a while.',
      error: 'Something went wrong. Please check your connection and try again.',
    },
    bn: {
      soon: 'গল্প পাঠানো শিগগিরই শুরু হবে।',
      notyet: 'গল্প পাঠানো শুরু সোমবার, ৮ ডিসেম্বর। এখন থেকেই নোটে লিখতে শুরু করো, সোমবার থেকে পাঠাও!',
      ended: 'গল্প পাঠানোর সময় শেষ। যাঁরা লিখেছেন, সবাইকে ধন্যবাদ! ফলাফল ১৫ ফেব্রুয়ারি।',
      count: (n) => `${bn(n)} শব্দ · ২০০–১,০০০`,
      sending: 'পাঠানো হচ্ছে…',
      send: 'গল্প পাঠাও',
      closed: 'এখন গল্প পাঠানো বন্ধ আছে।',
      invalid: 'নাম আর গল্পের নাম লেখো, আর বাক্সে টিক দাও।',
      bad_contact: 'ঠিক ইমেল বা ১০ সংখ্যার মোবাইল নম্বর দাও।',
      too_short: 'গল্পটা অন্তত ২০০ শব্দের হতে হবে।',
      too_long: 'গল্পটা ১,০০০ শব্দের মধ্যে রাখো।',
      duplicate: 'এই ইমেল বা মোবাইল থেকে একটা গল্প আগেই এসেছে। একজন একটাই গল্প।',
      busy: 'এখন অনেকে একসঙ্গে পাঠাচ্ছেন। কিছুক্ষণ পরে আবার চেষ্টা করো।',
      error: 'পাঠানো গেল না। ইন্টারনেট দেখে আবার চেষ্টা করো।',
    },
  };
  const say = (key) => TEXT[lang()][key];
  let shown = '';                                          // key of the message on screen, re-said on language change
  const show = (key) => { shown = key; msg.textContent = key ? say(key) : ''; };

  // Not configured, or already closed: hide the fields and say why.
  if (form.hasAttribute('data-off') || !api || Date.now() > Date.parse(form.dataset.closes)) {
    const why = form.hasAttribute('data-off') || !api ? 'soon' : 'ended';
    form.setAttribute('data-off', '');
    show(why);
    document.addEventListener('ba-lang', () => show(why));
    return;
  }
  // Before the opening day the form stays usable (people can start writing) but says when sending opens.
  const notYet = () => Date.now() < Date.parse(form.dataset.opens);
  if (notYet()) show('notyet');

  // Live word count, green between 200 and 1,000.
  const updateCount = () => {
    const n = words(story.value);
    count.textContent = say('count')(n);
    count.classList.toggle('ok', n >= 200 && n <= 1000);
    count.classList.toggle('bad', n > 1000);
  };
  story.addEventListener('input', updateCount);
  updateCount();
  document.addEventListener('ba-lang', () => { updateCount(); if (shown) show(shown); });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    show('');
    if (form.elements.website.value) return;              // a bot filled the hidden field
    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }
    if (notYet()) { show('notyet'); return; }
    const n = words(story.value);
    if (n < 200) { show('too_short'); return; }
    if (n > 1000) { show('too_long'); return; }

    const button = form.querySelector('button[type=submit]');
    button.disabled = true;
    button.textContent = say('sending');
    const f = form.elements;
    try {
      const res = await fetch(`${api.content}/rest/v1/rpc/submit_adda_entry`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', apikey: api.dataset.key },   // the public key alone runs as the anon role
        body: JSON.stringify({
          edition: form.dataset.edition,
          pen_name: f.pen_name.value,
          contact: f.contact.value,
          city: f.city.value,
          title: f.title.value,
          story: story.value,
          agreed: f.agreed.checked,
        }),
      });
      const answer = res.ok ? await res.json() : 'error';
      if (answer === 'ok') {
        form.hidden = true;
        const thanks = form.parentElement.querySelector('.thanks');
        thanks.hidden = false;
        thanks.scrollIntoView({ block: 'start' });
        return;
      }
      show(TEXT.en[answer] ? answer : 'error');
    } catch {
      show('error');
    } finally {
      button.disabled = false;
      button.innerHTML = `<span class="l" lang="en">${TEXT.en.send}</span><span class="l" lang="bn">${TEXT.bn.send}</span>`;
    }
  });
})();
