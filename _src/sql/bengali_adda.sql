-- Bengali Adda · গল্পের মেলা (monthly story contest), Dec 2026.
-- Run once in the Supabase SQL Editor of the Mon Mela project.
--
-- The website (bengaliadda.in) is a static page. Visitors send a story through ONE public
-- function, public.submit_adda_entry(). Entries land in the private schema, which the website
-- and the app can never read. Only you read them, here in the SQL Editor.
--
-- Read new entries:
--   select id, created_at, pen_name, email, city, title, word_count, status
--     from private.adda_entries order by created_at desc;
-- Read one story:
--   select title, pen_name, story from private.adda_entries where id = 1;
-- Mark a story (new / shortlisted / published / rejected / winner):
--   update private.adda_entries set status = 'shortlisted' where id = 1;

-- ---------------------------------------------------------------
-- 1. Editions: one row per month. The form only accepts entries while an edition is open.
-- ---------------------------------------------------------------
create table if not exists private.adda_editions (
  id text primary key,                      -- e.g. '2027-01'
  theme text not null,
  opens_at timestamptz not null,
  closes_at timestamptz not null,
  constraint adda_editions_dates check (closes_at > opens_at)
);
alter table private.adda_editions enable row level security;   -- no policies: nobody reads it via the API

-- January 2027: "সেই বন্ধুত্বটা". Open from today until 20 Jan, 11:59 pm IST.
insert into private.adda_editions (id, theme, opens_at, closes_at)
values ('2027-01', 'সেই বন্ধুত্বটা', now(), '2027-01-20 23:59:59+05:30')
on conflict (id) do nothing;

-- ---------------------------------------------------------------
-- 2. Entries. One per email per edition. Kept private; never shown until you publish them by hand.
-- ---------------------------------------------------------------
create table if not exists private.adda_entries (
  id bigint generated always as identity primary key,
  edition_id text not null references private.adda_editions (id),
  pen_name text not null,
  email text not null,
  city text,
  title text not null,
  story text not null,
  word_count int not null,
  status text not null default 'new',
  note text,                                -- your own note (why shortlisted, etc.)
  created_at timestamptz not null default now(),
  constraint adda_entries_status check (status in ('new', 'shortlisted', 'published', 'rejected', 'winner')),
  constraint adda_entries_lengths check (
    char_length(pen_name) between 2 and 40
    and char_length(email) <= 254
    and char_length(coalesce(city, '')) <= 40
    and char_length(title) between 3 and 120
    and char_length(story) <= 12000)
);
alter table private.adda_entries enable row level security;
create unique index if not exists adda_entries_one_per_email
  on private.adda_entries (edition_id, lower(email));

-- ---------------------------------------------------------------
-- 3. The only door in: submit_adda_entry(). Returns a short status the website turns into a message:
--    'ok' · 'closed' · 'invalid' · 'too_short' · 'too_long' · 'duplicate' · 'busy'
-- ---------------------------------------------------------------
create or replace function public.submit_adda_entry(
  edition text,
  pen_name text,
  email text,
  city text,
  title text,
  story text,
  is_adult boolean,
  is_original boolean,
  may_publish boolean
)
returns text
language plpgsql security definer set search_path = ''
as $$
declare
  v_pen   text := btrim(coalesce(submit_adda_entry.pen_name, ''));
  v_email text := lower(btrim(coalesce(submit_adda_entry.email, '')));
  v_city  text := nullif(btrim(coalesce(submit_adda_entry.city, '')), '');
  v_title text := btrim(coalesce(submit_adda_entry.title, ''));
  v_story text := btrim(coalesce(submit_adda_entry.story, ''));
  v_words int;
begin
  -- the edition must exist and be open right now
  if not exists (select 1 from private.adda_editions e
                  where e.id = submit_adda_entry.edition and now() between e.opens_at and e.closes_at) then
    return 'closed';
  end if;

  -- all three promises ticked, fields in range, email looks like an email
  if not (coalesce(is_adult, false) and coalesce(is_original, false) and coalesce(may_publish, false))
     or char_length(v_pen) not between 2 and 40
     or char_length(v_email) > 254 or v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'
     or char_length(coalesce(v_city, '')) > 40
     or char_length(v_title) not between 3 and 120 then
    return 'invalid';
  end if;

  -- 300 to 1,000 words (split on spaces, so it works for বাংলা, English and Banglish alike)
  v_words := coalesce(array_length(regexp_split_to_array(v_story, '\s+'), 1), 0);
  if v_story = '' or v_words < 300 then
    return 'too_short';
  end if;
  if v_words > 1000 or char_length(v_story) > 12000 then
    return 'too_long';
  end if;

  -- a simple brake against floods: at most 300 entries a day across the whole site
  if (select count(*) from private.adda_entries where created_at > now() - interval '1 day') >= 300 then
    return 'busy';
  end if;

  insert into private.adda_entries (edition_id, pen_name, email, city, title, story, word_count)
  values (submit_adda_entry.edition, v_pen, v_email, v_city, v_title, v_story, v_words);
  return 'ok';
exception
  when unique_violation then
    return 'duplicate';   -- this email already sent a story this month
end;
$$;

revoke execute on function public.submit_adda_entry(text, text, text, text, text, text, boolean, boolean, boolean) from public;
grant execute on function public.submit_adda_entry(text, text, text, text, text, text, boolean, boolean, boolean) to anon, authenticated;

-- ---------------------------------------------------------------
-- 4. Housekeeping (run by hand ~90 days after each result): delete entries that were not published.
--   delete from private.adda_entries
--    where status in ('new', 'shortlisted', 'rejected') and created_at < now() - interval '120 days';
-- ---------------------------------------------------------------
