-- InvestScope private, single-owner market-data schema.
-- Run this file in Supabase SQL Editor before enabling the collector.

create extension if not exists pgcrypto;

create table if not exists public.app_access (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);

create or replace function public.is_investscope_owner()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (select 1 from public.app_access where user_id = auth.uid());
$$;

revoke all on function public.is_investscope_owner() from public;
grant execute on function public.is_investscope_owner() to authenticated;

create table if not exists public.instruments (
  symbol text primary key,
  name text not null,
  market text not null check (market in ('US', 'CN')),
  asset_type text not null,
  provider text not null default 'akshare',
  fetcher text not null,
  provider_symbol text not null,
  currency text not null default 'CNY',
  price_kind text not null default 'close',
  source text not null,
  source_url text,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.market_prices (
  id bigint generated always as identity primary key,
  symbol text not null references public.instruments(symbol) on delete cascade,
  trade_date date not null,
  price_kind text not null default 'close',
  open numeric,
  high numeric,
  low numeric,
  close numeric not null check (close > 0),
  volume numeric,
  amount numeric,
  change_pct numeric,
  currency text not null,
  source text not null,
  source_url text,
  fetched_at timestamptz not null default now(),
  unique (symbol, trade_date, price_kind)
);
create index if not exists market_prices_symbol_date_idx
  on public.market_prices (symbol, trade_date desc);

create table if not exists public.collector_runs (
  id uuid primary key default gen_random_uuid(),
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  status text not null check (status in ('running', 'success', 'partial', 'failed')),
  records_count integer not null default 0,
  details jsonb not null default '{}'::jsonb
);

create table if not exists public.research_notes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text,
  body text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.price_alerts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  symbol text not null references public.instruments(symbol) on delete cascade,
  direction text not null check (direction in ('above', 'below')),
  target_price numeric not null check (target_price > 0),
  enabled boolean not null default true,
  triggered_at timestamptz,
  created_at timestamptz not null default now()
);

alter table public.app_access enable row level security;
alter table public.instruments enable row level security;
alter table public.market_prices enable row level security;
alter table public.collector_runs enable row level security;
alter table public.research_notes enable row level security;
alter table public.price_alerts enable row level security;

drop policy if exists "owner can read own access row" on public.app_access;
create policy "owner can read own access row"
  on public.app_access for select to authenticated
  using (user_id = auth.uid());

drop policy if exists "authorized owner can read instruments" on public.instruments;
create policy "authorized owner can read instruments"
  on public.instruments for select to authenticated
  using (public.is_investscope_owner());

drop policy if exists "authorized owner can read market prices" on public.market_prices;
create policy "authorized owner can read market prices"
  on public.market_prices for select to authenticated
  using (public.is_investscope_owner());

drop policy if exists "authorized owner can read collector runs" on public.collector_runs;
create policy "authorized owner can read collector runs"
  on public.collector_runs for select to authenticated
  using (public.is_investscope_owner());

drop policy if exists "owner manages own research notes" on public.research_notes;
create policy "owner manages own research notes"
  on public.research_notes for all to authenticated
  using (user_id = auth.uid() and public.is_investscope_owner())
  with check (user_id = auth.uid() and public.is_investscope_owner());

drop policy if exists "owner manages own price alerts" on public.price_alerts;
create policy "owner manages own price alerts"
  on public.price_alerts for all to authenticated
  using (user_id = auth.uid() and public.is_investscope_owner())
  with check (user_id = auth.uid() and public.is_investscope_owner());

revoke all on public.app_access, public.instruments, public.market_prices, public.collector_runs,
  public.research_notes, public.price_alerts from anon;
grant select on public.app_access, public.instruments, public.market_prices, public.collector_runs to authenticated;
grant select, insert, update, delete on public.research_notes, public.price_alerts to authenticated;
grant usage, select on all sequences in schema public to authenticated;

insert into public.instruments
  (symbol, name, market, asset_type, provider, fetcher, provider_symbol, currency, price_kind, source, source_url, enabled)
values
  ('NDX', '纳斯达克100指数', 'US', 'us_index', 'akshare', 'us_index_sina', '.NDX', 'USD', 'close', '新浪财经（经 AKShare 获取）', 'https://stock.finance.sina.com.cn/usstock/quotes/.NDX.html', true),
  ('SPX', '标普500指数', 'US', 'us_index', 'akshare', 'us_index_sina', '.INX', 'USD', 'close', '新浪财经（经 AKShare 获取）', 'https://stock.finance.sina.com.cn/usstock/quotes/.INX.html', true),
  ('QQQ', 'Invesco QQQ ETF', 'US', 'us_etf', 'akshare', 'us_stock_sina', 'QQQ', 'USD', 'close', '新浪财经（经 AKShare 获取）', 'https://finance.sina.com.cn/stock/usstock/sector.shtml', true),
  ('SPY', 'SPDR S&P 500 ETF', 'US', 'us_etf', 'akshare', 'us_stock_sina', 'SPY', 'USD', 'close', '新浪财经（经 AKShare 获取）', 'https://finance.sina.com.cn/stock/usstock/sector.shtml', true),
  ('000037', '深南电A', 'CN', 'cn_stock', 'akshare', 'cn_stock_sina', 'sz000037', 'CNY', 'close', '新浪财经（经 AKShare 获取）', 'https://finance.sina.com.cn/realstock/company/sz000037/nc.shtml', true)
on conflict (symbol) do update set
  name = excluded.name, market = excluded.market, asset_type = excluded.asset_type,
  provider = excluded.provider, fetcher = excluded.fetcher, provider_symbol = excluded.provider_symbol,
  currency = excluded.currency, price_kind = excluded.price_kind, source = excluded.source,
  source_url = excluded.source_url, enabled = excluded.enabled;

-- After creating your Auth user in Supabase Dashboard, authorize only that account:
-- insert into public.app_access(user_id)
-- select id from auth.users where email = 'YOUR_LOGIN_EMAIL'
-- on conflict (user_id) do nothing;
