-- Operator-created companies: category, support inbox, onboarding state,
-- a Gmail connection per company, and Gmail ids unique per company.
-- Safe to re-run.

alter table companies add column if not exists category text not null default 'other';
alter table companies drop constraint if exists companies_category_check;
alter table companies add constraint companies_category_check
    check (category in ('online-store', 'software', 'services', 'hospitality', 'other'));

alter table companies add column if not exists support_email text;

-- Companies that exist when this column first appears were set up before onboarding existed:
-- mark them onboarded so their users never see it.
do $$
begin
    if not exists (
        select 1 from information_schema.columns
        where table_schema = current_schema() and table_name = 'companies' and column_name = 'onboarded_at'
    ) then
        alter table companies add column onboarded_at timestamptz;
        update companies set onboarded_at = created_at;
    end if;
end $$;

alter table users add column if not exists must_change_password boolean not null default false;

create table if not exists gmail_connections (
    company_id bigint primary key references companies(id) on delete cascade,
    email text not null,
    -- Fernet-encrypted with TOKEN_ENCRYPTION_KEY; never stored in plain text.
    refresh_token_encrypted text not null,
    status text not null default 'connected' check (status in ('connected', 'needs_reconnect')),
    last_error text,
    connected_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
alter table gmail_connections enable row level security;

-- Gmail ids are only unique within one mailbox.
alter table events drop constraint if exists events_gmail_message_id_key;
alter table events drop constraint if exists events_company_gmail_key;
alter table events add constraint events_company_gmail_key unique (company_id, gmail_message_id);

alter table tickets drop constraint if exists tickets_gmail_thread_id_key;
alter table tickets drop constraint if exists tickets_company_gmail_key;
alter table tickets add constraint tickets_company_gmail_key unique (company_id, gmail_thread_id);

alter table messages drop constraint if exists messages_gmail_message_id_key;
alter table messages drop constraint if exists messages_company_gmail_key;
alter table messages add constraint messages_company_gmail_key unique (company_id, gmail_message_id);
