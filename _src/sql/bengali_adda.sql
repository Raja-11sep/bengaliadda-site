-- Bengali Adda · গল্পের মেলা (story contest). Updated 6 Dec 2026 for Season 1:
--   open theme, ₹5,000 to one winner, 8 Dec 2026 – 31 Jan 2027, email OR mobile, one consent tick.
-- Safe to run more than once, and safe whether or not the first version was run before.
-- Run in the Supabase SQL Editor of the Mon Mela project.
--
-- The website (bengaliadda.in) is a static page. Visitors send a story through ONE public function,
-- public.submit_adda_entry(). Entries land in the private schema, which the website and the app can
-- never read. Only you read them, here in the SQL Editor.
--
-- Read new entries:
--   select id, created_at, pen_name, email, phone, city, title, word_count, status
--     from private.adda_entries order by created_at desc;
-- Read one story:
--   select title, pen_name, story from private.adda_entries where id = 1;
-- Mark a story (new / shortlisted / published / rejected / winner):
--   update private.adda_entries set status = 'shortlisted' where id = 1;

-- ---------------------------------------------------------------
-- 1. Editions. The form only accepts entries while an edition is open.
-- ---------------------------------------------------------------
create table if not exists private.adda_editions (
  id text primary key,
  theme text not null,
  opens_at timestamptz not null,
  closes_at timestamptz not null,
  constraint adda_editions_dates check (closes_at > opens_at)
);
alter table private.adda_editions enable row level security;   -- no policies: nobody reads it via the API

-- Season 1: "আমার জীবনের একটা গল্প" (a story from your life), Monday 8 Dec 2026 to 31 Jan 2027, 11:59 pm IST.
insert into private.adda_editions (id, theme, opens_at, closes_at)
values ('2026-s1', 'আমার জীবনের একটা গল্প', '2026-12-08 00:00:00+05:30', '2027-01-31 23:59:59+05:30')
on conflict (id) do update set theme = excluded.theme, opens_at = excluded.opens_at, closes_at = excluded.closes_at;

-- ---------------------------------------------------------------
-- 2. Entries. One per email / mobile per edition. Private; nothing is shown until you publish it by hand.
-- ---------------------------------------------------------------
create table if not exists private.adda_entries (
  id bigint generated always as identity primary key,
  edition_id text not null references private.adda_editions (id),
  pen_name text not null,
  email text,
  phone text,                               -- 10-digit Indian mobile, no +91
  city text,
  title text not null,
  story text not null,
  word_count int not null,
  status text not null default 'new',
  note text,                                -- your own note (why shortlisted, etc.)
  created_at timestamptz not null default now(),
  constraint adda_entries_status check (status in ('new', 'shortlisted', 'published', 'rejected', 'winner'))
);
-- If the first version already ran: add the mobile column, let email be empty.
alter table private.adda_entries add column if not exists phone text;
alter table private.adda_entries alter column email drop not null;
alter table private.adda_entries enable row level security;

alter table private.adda_entries drop constraint if exists adda_entries_lengths;
alter table private.adda_entries add constraint adda_entries_lengths check (
  char_length(pen_name) between 2 and 40
  and char_length(coalesce(email, '')) <= 254
  and char_length(coalesce(city, '')) <= 40
  and char_length(title) between 3 and 120
  and char_length(story) <= 12000);
alter table private.adda_entries drop constraint if exists adda_entries_contact;
alter table private.adda_entries add constraint adda_entries_contact check (
  email is not null or phone ~ '^[6-9][0-9]{9}$');

drop index if exists private.adda_entries_one_per_email;
create unique index if not exists adda_entries_one_per_contact
  on private.adda_entries (edition_id, coalesce(lower(email), phone));

-- The first draft edition ('2027-01', never announced): move any test entries over, then remove it.
update private.adda_entries set edition_id = '2026-s1' where edition_id = '2027-01';
delete from private.adda_editions where id = '2027-01';

-- ---------------------------------------------------------------
-- 3. The only door in: submit_adda_entry(). `contact` is an email or a mobile number.
--    Returns: 'ok' · 'closed' · 'invalid' · 'bad_contact' · 'too_short' · 'too_long' · 'duplicate' · 'busy'
-- ---------------------------------------------------------------
drop function if exists public.submit_adda_entry(text, text, text, text, text, text, boolean, boolean, boolean);

create or replace function public.submit_adda_entry(
  edition text,
  pen_name text,
  contact text,
  city text,
  title text,
  story text,
  agreed boolean
)
returns text
language plpgsql security definer set search_path = ''
as $$
declare
  v_pen     text := btrim(coalesce(submit_adda_entry.pen_name, ''));
  v_contact text := btrim(coalesce(submit_adda_entry.contact, ''));
  v_city    text := nullif(btrim(coalesce(submit_adda_entry.city, '')), '');
  v_title   text := btrim(coalesce(submit_adda_entry.title, ''));
  v_story   text := btrim(coalesce(submit_adda_entry.story, ''));
  v_email   text;
  v_phone   text;
  v_words   int;
begin
  -- the edition must exist and be open right now
  if not exists (select 1 from private.adda_editions e
                  where e.id = submit_adda_entry.edition and now() between e.opens_at and e.closes_at) then
    return 'closed';
  end if;

  -- the one tick (18+, my own true story, may be published, contest terms) and the fields
  if not coalesce(agreed, false)
     or char_length(v_pen) not between 2 and 40
     or char_length(coalesce(v_city, '')) > 40
     or char_length(v_title) not between 3 and 120 then
    return 'invalid';
  end if;

  -- email or Indian mobile (spaces, dashes, +91 or a leading 0 are fine)
  if position('@' in v_contact) > 0 then
    v_email := lower(v_contact);
    if char_length(v_email) > 254 or v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then
      return 'bad_contact';
    end if;
  else
    v_phone := regexp_replace(v_contact, '[^0-9]', '', 'g');
    v_phone := regexp_replace(v_phone, '^(91|0)(?=[6-9][0-9]{9}$)', '');
    if v_phone !~ '^[6-9][0-9]{9}$' then
      return 'bad_contact';
    end if;
  end if;

  -- 200 to 1,000 words (split on spaces, so it works for বাংলা, English and Banglish alike)
  v_words := coalesce(array_length(regexp_split_to_array(v_story, '\s+'), 1), 0);
  if v_story = '' or v_words < 200 then
    return 'too_short';
  end if;
  if v_words > 1000 or char_length(v_story) > 12000 then
    return 'too_long';
  end if;

  -- a simple brake against floods: at most 1,000 entries a day across the whole site
  if (select count(*) from private.adda_entries where created_at > now() - interval '1 day') >= 1000 then
    return 'busy';
  end if;

  insert into private.adda_entries (edition_id, pen_name, email, phone, city, title, story, word_count)
  values (submit_adda_entry.edition, v_pen, v_email, v_phone, v_city, v_title, v_story, v_words);
  return 'ok';
exception
  when unique_violation then
    return 'duplicate';   -- this email / mobile already sent a story in this edition
end;
$$;

revoke execute on function public.submit_adda_entry(text, text, text, text, text, text, boolean) from public;
grant execute on function public.submit_adda_entry(text, text, text, text, text, text, boolean) to anon, authenticated;

-- ---------------------------------------------------------------
-- 4. Housekeeping (by hand, ~90 days after the result): delete entries that were not published.
--   delete from private.adda_entries
--    where status in ('new', 'shortlisted', 'rejected') and created_at < now() - interval '150 days';
-- ---------------------------------------------------------------
