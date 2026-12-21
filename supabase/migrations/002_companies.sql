-- Companies, their users, and company_id on every table.
-- Existing rows move to the company with slug 'default', which keeps the Gmail inbox.

create table if not exists companies (
    id bigint generated always as identity primary key,
    slug text not null unique check (slug ~ '^[a-z0-9-]{2,40}$'),
    name text not null,
    business text not null default '',
    tone text not null default '',
    escalation_rules text not null default '',
    -- Topics customers write about: {"shipping": "delivery times, tracking"}
    sections jsonb not null default '{}',
    created_at timestamptz not null default now()
);

insert into companies (slug, name) values ('default', 'My company')
on conflict (slug) do nothing;

create table if not exists users (
    id bigint generated always as identity primary key,
    company_id bigint not null references companies(id) on delete cascade,
    email text not null,
    password_hash text not null,
    failed_logins int not null default 0,
    locked_until timestamptz,
    created_at timestamptz not null default now()
);
create unique index if not exists users_email_idx on users (lower(email));

create table if not exists sessions (
    token_hash text primary key,
    user_id bigint not null references users(id) on delete cascade,
    expires_at timestamptz not null,
    created_at timestamptz not null default now()
);

do $$
declare
    t text;
    default_id bigint := (select id from companies where slug = 'default');
begin
    foreach t in array array['events', 'tickets', 'messages', 'knowledge_base'] loop
        execute format(
            'alter table %I add column if not exists company_id bigint references companies(id) on delete cascade', t);
        execute format('update %I set company_id = %s where company_id is null', t, default_id);
        execute format('alter table %I alter column company_id set not null', t);
        execute format('create index if not exists %I on %I (company_id)', t || '_company_id_idx', t);
    end loop;
end $$;

alter table knowledge_base drop constraint if exists knowledge_base_section_title_key;
alter table knowledge_base drop constraint if exists knowledge_base_company_section_title_key;
alter table knowledge_base
    add constraint knowledge_base_company_section_title_key unique (company_id, section, title);

alter table companies enable row level security;
alter table users enable row level security;
alter table sessions enable row level security;
