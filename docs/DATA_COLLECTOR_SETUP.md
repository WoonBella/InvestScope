# InvestScope 数据采集与私有登录配置

## 当前实现

- Python + AKShare 低频日线采集器。
- 国内A股：新浪财经历史日线，默认配置深南电A（000037）。
- 美股指数：新浪财经纳指100（.NDX）和标普500（.INX）历史日线。
- 美股ETF：新浪财经 QQQ、SPY 历史日线；上游若不提供某个代码，单个标的会记录失败，不影响其他标的。
- 扩展支持：国内场内ETF历史行情、开放式基金单位净值历史。
- Supabase PostgreSQL 保存每日价格、来源、采集时间和采集任务记录。
- GitHub Actions 每日北京时间约07:30运行，并支持手动运行。
- 网站手动刷新通过 Supabase Edge Function 安全触发 GitHub Actions。

## 1. 创建 Supabase 项目

1. 在 https://supabase.com/dashboard 创建项目。
2. 打开 SQL Editor，运行 `supabase/migrations/202612060001_market_data.sql` 全部内容。
3. 在 Authentication → Settings 中关闭公开注册（Allow new users to sign up），然后在 Authentication → Users 创建你自己的 Email/Password 用户。不要把注册入口开放给其他人。
4. 在 SQL Editor 运行下面语句，把刚创建的用户加入唯一授权名单：

```sql
insert into public.app_access (user_id)
select id from auth.users where email = 'YOUR_LOGIN_EMAIL'
on conflict (user_id) do nothing;
```

5. 在 Project Settings → API 获取 Project URL 和 publishable/anon key。把它们填入根目录 `config.js`。publishable/anon key 是浏览器公开配置，必须配合 RLS；**绝不能把 service_role key 放进 config.js**。

## 2. 配置 GitHub Actions Secrets

打开 GitHub 仓库 Settings → Secrets and variables → Actions → New repository secret，添加：

- `SUPABASE_URL`：Supabase Project URL
- `SUPABASE_SERVICE_ROLE_KEY`：Supabase service_role/secret key（只放在 GitHub Secrets，绝不提交到代码）

配置后，GitHub Actions 才能把采集到的行情写入数据库。

## 3. 配置网站手动刷新

1. 创建一个 GitHub Fine-grained Personal Access Token，仅授权此仓库。
2. 仓库权限至少设置 Actions: Read and write，Metadata: Read-only。
3. 在 Supabase → Edge Functions → Secrets 添加：
   - `GITHUB_ACTIONS_TOKEN`：上一步生成的 token
   - `GITHUB_REPOSITORY`：`WoonBella/InvestScope`
4. 使用 Supabase CLI 在仓库根目录部署函数：

```bash
supabase login
supabase link --project-ref YOUR_PROJECT_REF
supabase functions deploy request-market-refresh
```

函数会验证 Supabase 登录会话，并检查 `app_access` 授权记录后才触发 GitHub Actions。

## 4. 网站登录配置

根目录 `config.js` 中填写：

```js
window.INVESTSCOPE_CONFIG = {
  supabaseUrl: "https://YOUR_PROJECT_REF.supabase.co",
  supabaseAnonKey: "YOUR_SUPABASE_PUBLISHABLE_OR_ANON_KEY"
};
```

只创建你自己的 Auth 用户，并关闭公开注册。前端只显示登录表单；数据库 RLS 进一步限制只有 `app_access` 中的用户可以读取行情和研究数据。

GitHub Pages 是静态托管，登录门禁保护数据库数据，但 HTML/JS 文件本身仍可被访问。不要把私密信息或服务端密钥写进前端。

## 5. 自动采集与手动运行

- 自动计划：GitHub Actions cron `30 23 * * *`，即北京时间次日约07:30。
- 手动运行：GitHub → Actions → InvestScope daily market data → Run workflow。若尚未配置 Supabase Secrets，手动运行会执行公开数据源 dry-run，只检查能否取数，不写入数据库。
- 某标的首次采集时默认回填2016年以来历史日线；后续每天从该标的最新已存日期向前重叠10天。
- 网站“刷新行情”按钮会调用 `request-market-refresh`，触发一次 GitHub Actions 工作流。

## 6. 添加红利股票、ETF或场外基金

在 Supabase SQL Editor 向 `public.instruments` 添加记录。支持的 fetcher：

- `cn_stock_sina`：A股，provider_symbol 使用新浪代码格式，例如 `sz000037`。
- `cn_etf_em`：场内ETF，provider_symbol 使用6位ETF代码。
- `cn_fund_nav_em`：开放式基金净值，provider_symbol 使用基金代码。
- `us_index_sina`：美股指数，支持 `.NDX`、`.INX`。
- `us_stock_sina`：新浪美股历史行情，provider_symbol 使用新浪识别的代码。

示例（将代码替换成你确认要关注的真实基金代码）：

```sql
insert into public.instruments
(symbol, name, market, asset_type, provider, fetcher, provider_symbol, currency, price_kind, source, enabled)
values
('159XXX', '你的红利低波ETF', 'CN', 'cn_etf', 'akshare', 'cn_etf_em',
 '159XXX', 'CNY', 'close', '东方财富（经 AKShare 获取）', true);
```

场外基金净值示例使用 `fetcher='cn_fund_nav_em'`、`price_kind='unit_nav'`。不要把场外基金单位净值和场内ETF交易价格混为一谈。

## 数据质量与合规

- 这是每日历史/收盘数据采集，不是逐笔实时行情。
- 美股和A股节假日不同；休市日没有新行是正常情况。
- 每条记录保存来源、原始来源链接、交易日期及采集时间。
- 采集器有低频请求间隔、空数据检查、正价格检查和数据陈旧检查；单个来源失败不会覆盖旧数据。
- AKShare 是开源接口库，开源许可不代表上游网站数据可无限制转载。当前设计仅用于个人私有研究；遵守各上游网站条款、访问频率和展示授权，不绕过验证码、登录限制或反爬措施。
- 公开数据接口可能变化或中断；每日任务不保证每天都有新的交易日数据。
