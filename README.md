# InvestScope｜个人投资研究中心

个人投资研究网站 MVP。当前仓库包含可运行前端、Supabase 数据库迁移与 Edge Functions。

## 快速开始

1. 下载仓库中的 `InvestScope-MVP.zip` 并解压。
2. 进入 `investscope/`，按 `README.md` 和 `DEPLOYMENT_CHECKLIST.md` 配置 Supabase 与行情数据源。
3. 本地预览：在项目目录运行 `python -m http.server 8080`，访问 `http://localhost:8080`。

## 模块

- 全球市场：纳指100、标普500、美股股票和 ETF
- 红利投资：国内高股息股票、红利低波 ETF/基金
- 重点观察：深南电A（000037.SZ）
- 政策与行业：政策新闻、行业主题、每日研究简报
- 自选标的、价格提醒、研究笔记和数据导出

## 数据与安全

未配置数据源时，界面显示“待接入”，不会伪造报价。未配置 Supabase 时数据仅保存在当前浏览器；配置并登录后才支持跨设备同步。所有行情和模型密钥必须放在服务端 Secrets，不能提交到仓库。

本项目仅用于个人研究和信息整理，不构成投资建议。
