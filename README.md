# InvestScope｜个人投资研究中心

InvestScope 是一个响应式个人投资研究看板，首版以纯静态网页方式运行，适合部署到 GitHub Pages。

## 当前仓库版本

根目录 `index.html` 是自包含交互式演示版，无需构建工具。支持全球市场关注列表（NDX、SPX、QQQ、SPY）、红利资产观察池、深南电A（000037.SZ）重点观察、政策与行业研究主题、研究笔记、自定义标的、手动价格记录和价格提醒规则。用户数据当前保存在浏览器 localStorage。

**当前限制：** 尚未接入真实行情API、云端登录/跨设备同步、后台推送或自动每日简报。未配置真实数据源时显示“待接入”；手动录入价格会标注为“手动记录”。请勿将演示内容当作实时行情。

## 发布到 GitHub Pages

1. 打开仓库 Settings → Pages。
2. Build and deployment 的 Source 选择 **GitHub Actions**。
3. 保存后，仓库的 Pages workflow 会发布根目录静态网页。
4. 在 Actions 中查看部署状态。成功后网址通常为 `https://woonbella.github.io/InvestScope/`。

## 下一阶段完整架构

后续可扩展为 Supabase Auth + PostgreSQL/RLS 跨设备同步；Supabase Edge Functions 安全调用行情服务；官方政策新闻源与服务端AI任务生成每日简报。所有API密钥必须放在服务端 Secrets，不能放进浏览器代码或提交到GitHub。

行情数据有延迟、额度、覆盖和许可限制；国内场外基金正式净值与盘中估值必须区分。价格提醒是信息提示，不是自动止损或交易委托。

本项目仅用于个人研究与信息整理，不构成投资建议。
