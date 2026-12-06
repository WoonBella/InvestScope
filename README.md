# InvestScope｜个人投资研究中心

InvestScope 是个人使用的投资研究看板，当前部署为 GitHub Pages 静态网站，并通过 Supabase 实现登录与私有数据访问。

## 当前模块

- 全球市场：纳指100（NDX）、标普500（SPX）、QQQ、SPY
- 红利投资：国内高股息股票、红利低波ETF/基金观察池（待添加具体代码）
- 重点观察：深南电A（000037）
- 政策与行业：电力公用事业、AI算力、储能、电网设备、红利策略研究主题
- 登录门禁：Supabase Email/Password + 单账号授权名单
- 行情采集：AKShare Python采集器、Supabase PostgreSQL、GitHub Actions每日调度
- 手动刷新：登录后通过 Supabase Edge Function 安全触发 GitHub Actions

## 数据采集覆盖

| 标的 | 数据接口 | 数据类型 |
|---|---|---|
| 纳斯达克100（NDX） | AKShare / 新浪财经 | 历史日线 |
| 标普500（SPX） | AKShare / 新浪财经 | 历史日线 |
| QQQ、SPY | AKShare / 新浪财经 | 历史日线，需验证上游代码覆盖 |
| 深南电A（000037） | AKShare / 新浪财经 | A股历史日线 |
| 国内场内ETF | AKShare / 东方财富 | 添加代码后启用 |
| 国内开放式基金 | AKShare / 天天基金 | 添加代码后启用 |

行情为每日历史/收盘数据，不是逐笔实时行情。场外基金单位净值与场内ETF交易价格分开保存。


## 标的历史日线详情

在关注列表或全球市场列表中，点击标的名称或“历史日线”，即可打开该标的的历史详情：
- 收盘价历史走势，支持近1个月、近3个月、近1年和全部历史区间。
- 完整日线明细：交易日期、开盘、最高、最低、收盘、涨跌幅、成交量、成交额。
- 全部历史通过 Supabase 分页读取（每批最多1,000条），表格每页显示50条，可继续翻页。
- 当前已回填的五个标的历史数据从2016-01-04起，更新至最近一次成功采集的交易日；具体行数可在数据库中核验。
- 场外基金净值将显示其可用的单位净值日序列；不适用的OHLC/成交量字段显示为空。

## 首次配置

完整操作步骤见 [数据采集与私有登录配置](docs/DATA_COLLECTOR_SETUP.md)。

1. 创建 Supabase 项目并运行 `supabase/migrations/202612060001_market_data.sql`。
2. 在 Supabase Auth 创建自己的邮箱密码用户，并将该用户加入 `app_access` 授权表。
3. 在根目录 `config.js` 填入 Supabase Project URL 和 publishable/anon key。
4. 在 GitHub Actions Secrets 配置 `SUPABASE_URL` 与 `SUPABASE_SERVICE_ROLE_KEY`。
5. 部署 Supabase Edge Function `request-market-refresh`，并配置 GitHub Fine-grained token。
6. 等待 GitHub Actions 首次回填，或在 Actions 中手动运行。

## 自动调度

`.github/workflows/collect-market-data.yml` 每天 UTC 23:30 运行（北京时间次日约07:30），并提供手动运行入口。首次运行默认回填2016年以来的历史日线；后续每日增量采集并重叠最近10天。

## 安全说明

- `config.js` 中的 Supabase publishable/anon key 是浏览器公开配置，必须配合 RLS；它不是服务端密钥。
- Supabase service_role key 和 GitHub Actions token 只能放在服务端 Secrets，绝不能提交到仓库或网页。
- GitHub Pages 是静态托管，登录门禁保护数据库数据，但网页 HTML/JS 本身仍可被访问；数据库通过 RLS 仅允许授权账号读取。
- 不开放公开注册；只有 `app_access` 授权名单中的用户可以读取数据。
- 采集器仅低频获取公开日线/净值，不绕过验证码、登录限制或反爬措施。

## 数据来源与合规

AKShare 是开源财经数据接口库，但代码开源不代表上游网站数据可以无限制转载或再分发。当前系统按个人私有研究用途设计；请遵守各上游网站的使用条款、访问频率及展示授权。数据源可能变化、限流或中断，系统会记录来源与采集时间，不保证每天都有新的交易日数据。

本项目用于个人研究和信息整理，不构成投资建议。
