// Bengali Adda: the story form and the "copy link" button. No libraries.
(() => {
  const BN = '০১২৩৪৫৬৭৮৯';
  const bn = (n) => n.toLocaleString('en-IN').replace(/\d/g, (d) => BN[d]);   // 1234 -> ১,২৩৪
  const words = (s) => (s.trim() ? s.trim().split(/\s+/).length : 0);          // same rule as the database

  // ---------------------------------------------------------------- copy a story link
  document.querySelectorAll('[data-copy]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(btn.dataset.copy);
        btn.textContent = 'কপি হয়েছে ✓';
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

  // Closed or not configured yet: hide the fields and say why.
  if (form.hasAttribute('data-off') || !api) {
    form.setAttribute('data-off', '');
    msg.textContent = 'গল্প পাঠানো শিগগিরই শুরু হবে। Entries open soon.';
    return;
  }
  if (Date.now() > Date.parse(form.dataset.closes)) {
    form.setAttribute('data-off', '');
    msg.textContent = 'এই মাসের গল্প পাঠানোর সময় শেষ। Entries for this month are closed; see you next month!';
    return;
  }

  // Live word count, green between 300 and 1,000.
  const updateCount = () => {
    const n = words(story.value);
    count.textContent = `${bn(n)} শব্দ · ৩০০–১,০০০`;
    count.classList.toggle('ok', n >= 300 && n <= 1000);
    count.classList.toggle('bad', n > 1000);
  };
  story.addEventListener('input', updateCount);
  updateCount();

  // What each answer from submit_adda_entry() means for the writer.
  const MESSAGES = {
    closed: 'এই মাসের গল্প পাঠানোর সময় শেষ। Entries for this month are closed.',
    invalid: 'কিছু ঘর ঠিকমতো ভরা হয়নি। Please check every field and tick all three boxes.',
    too_short: 'গল্পটা অন্তত ৩০০ শব্দের হতে হবে। Your story needs at least 300 words.',
    too_long: 'গল্পটা ১,০০০ শব্দের মধ্যে রাখো। Please keep it within 1,000 words.',
    duplicate: 'এই ইমেল থেকে এ মাসে একটা গল্প আগেই এসেছে। One story per person each month.',
    busy: 'এখন অনেকে একসঙ্গে পাঠাচ্ছেন। কিছুক্ষণ পরে আবার চেষ্টা করো। Please try again in a while.',
  };

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    msg.textContent = '';
    if (form.elements.website.value) return;              // a bot filled the hidden field
    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }
    const n = words(story.value);
    if (n < 300) { msg.textContent = MESSAGES.too_short; return; }
    if (n > 1000) { msg.textContent = MESSAGES.too_long; return; }

    const button = form.querySelector('button[type=submit]');
    button.disabled = true;
    button.textContent = 'পাঠানো হচ্ছে…';
    const f = form.elements;
    try {
      const res = await fetch(`${api.content}/rest/v1/rpc/submit_adda_entry`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', apikey: api.dataset.key },   // the public key alone runs as the anon role
        body: JSON.stringify({
          edition: form.dataset.edition,
          pen_name: f.pen_name.value,
          email: f.email.value,
          city: f.city.value,
          title: f.title.value,
          story: story.value,
          is_adult: f.is_adult.checked,
          is_original: f.is_original.checked,
          may_publish: f.may_publish.checked,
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
      msg.textContent = MESSAGES[answer] || 'পাঠানো গেল না। ইন্টারনেট দেখে আবার চেষ্টা করো। Something went wrong, please try again.';
    } catch {
      msg.textContent = 'পাঠানো গেল না। ইন্টারনেট দেখে আবার চেষ্টা করো। Please check your connection and try again.';
    } finally {
      button.disabled = false;
      button.textContent = 'গল্প পাঠাও';
    }
  });
})();
