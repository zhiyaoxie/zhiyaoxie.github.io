# Zhiyao Xie academic website

个人学术主页 V3.4，使用 Jekyll + Markdown + CSS + JavaScript。

- 网站：https://zhiyaoxie.com/
- 仓库：https://github.com/zhiyaoxie/zhiyaoxie.github.io
- 本地目录：`~/Sites/zhiyaoxie-website`
- GitHub Pages 从 `master` 发布；Push 到该分支会触发上线。

## 多电脑同步

每台电脑独立克隆，通过 GitHub 同步，不用 Dropbox 同步仓库。可随时在项目根目录检查当前分支是否包含 GitHub master 的最新提交：

```bash
bash sync-check.sh
```

脚本通过 `git fetch` 刷新远端信息，分别报告提交差异和未提交文件。不会合并、切换分支、修改工作区或推送。退出码 0 表示已包含远端最新提交，1 表示落后或分叉，2 表示获取失败或历史不完整。

修改前运行：

```bash
bash sync-down.sh
```

修改完成、准备上线时运行（会提交所有未忽略的修改并推送）：

```bash
bash sync-up.sh  # 省略或留空提交说明时默认使用 Update website
# 也可以自定义说明：bash sync-up.sh "说明本次修改"
```

命令均在项目根目录执行。遇到冲突先解决，不使用强制推送；未推送的修改不会同步到其他电脑。

## 本地预览与检查

需要 Git、Ruby/Bundler 和 Python 3；安装 Node 后可额外检查 JavaScript 语法。

```bash
bash _tools/site setup     # 首次安装依赖
bash _tools/site check     # 内容检查
bash _tools/site build     # 模板或样式修改后的构建检查
bash _tools/site preview   # http://127.0.0.1:4000/，Ctrl+C 停止
```

## 内容入口

| 内容 | 文件 |
|---|---|
| 首页简介、荣誉、新闻摘要 | `_pages/about.md` |
| 完整论文与 Preprints | `_includes/publications-records.md` / `_pages/publications.md` |
| 论文基金致谢缓存与检索 | `_funding/acknowledgements.json` / `_funding/grants.json` / `_tools/funding.py` |
| 六个研究方向与精选论文 | `_data/research_directions.json` |
| 首页统计 | `_includes/home-statistics.html` |
| 首页访客地图与导出 | `_includes/visitors.html` / `_data/visitor_stats.json` / `_tools/export-visitor-stats.py` |
| 新闻 / 媒体报道 | `_pages/news.md` / `_includes/media-coverage.md` |
| 学生 / Biography / 招聘 | `_pages/students.md` / `_pages/profile.md` / `_pages/recruitment.md` |
| 样式 / 交互 | `assets/css/violet.css` / `assets/js/violet-publications.js` |

修改精选论文标题时，同步研究方向数据中的 `match`。首页新闻摘要与完整 News 需按需同步修改。
AI 协作请先阅读 `AGENTS.md`。保留真实照片、论文资源及原始链接；不提交 `_site/`、`vendor/`、预览 ZIP 等生成文件。

## 首页照片

新增或替换首页照片时，维护助手会按 `AGENTS.md` 的要求同步生成或更新 WebP 副本。仅将文件放入目录不会触发转换。手动维护时可在项目根目录使用 libwebp 提供的 `cwebp`，例如：

```bash
mkdir -p images/webp
cwebp -q 86 -m 6 -resize 0 800 images/CityU_award.png -o images/webp/CityU_award.webp
```

- 高清原图保存在 `images/`，同名副本放在 `images/webp/`。保留已有图片链接。相册页 `_pages/photos.html` 使用高清原图。
- 保持原始比例，图库照片高度上限为 800 像素，头像为 680 像素。原图较小时省略 `-resize 0 800`，避免放大。
- 首页 `_pages/about.md` 引用 `/images/webp/文件名.webp`。轮播图使用 `loading="lazy" decoding="async"`，首屏头像直接加载。
- 本地预览时检查头像和轮播图能否正常显示。提交时一并包含新增或更新的原图、WebP 副本和页面引用。

基于 academicpages / Minimal Mistakes 模板；保留原始 `LICENSE`。

## 论文基金致谢缓存与检索

`_funding/` 与 `_tools/funding.py` 用于增量缓存每篇论文 PDF 中的 Funding / Acknowledgement 段落，方便快速查询哪些论文致谢了某个基金项目（已通过 `_config.yml` 的 `exclude` 排除，不会发布到网站页面；仓库本身为公开仓库，仅保存论文中已公开的致谢文本和项目编号）。按约定**仅追踪并检索含本地 PDF 或官方出版商链接（ACM/IEEE/Springer 等）的论文**，不抓取仅 arXiv 预印本。

```bash
python3 _tools/funding.py status                    # 检查缓存是否与最新论文/PDF 同步
python3 _tools/funding.py scan                      # 增量扫描新增或更新的本地 PDF（未改动文件直接跳过）
python3 _tools/funding.py scan --fetch-arxiv        # 可选：按需临时抓取仅 arXiv 论文提取致谢（不保存 PDF）
python3 _tools/funding.py query "C6003-24Y"         # 秒查某基金致谢论文（自动检测更新并提示 preprint/缺 PDF 缺口）
python3 _tools/funding.py query "26208723" --refresh --peer-reviewed --format md
python3 _tools/funding.py list-grants               # 汇总所有已识别的项目号与论文数
python3 _tools/funding.py missing                   # 列出缺 PDF、未检出致谢或仅来自 preprint/arXiv 的论文
python3 _tools/funding.py set <paper_id> --ack "..." --grants "C6003-24Y" --camera-ready
```

每次 `query` 都会自动对比 `_includes/publications-records.md` 和本地 `files/*.pdf` 的 SHA-256 哈希；如检测到新论文、新 PDF 或 PDF 被替换（例如 preprint 换为 camera-ready），会立即提示更新（加 `--refresh` 可自动增量刷新后再输出）。

## 查询访客统计

在 GoatCounter 后台点击用户名 → API，创建仅含 Stats 权限的密钥。在 Mac 上运行 `bash visitor-stats.sh --save-token`，按终端提示粘贴密钥并回车，可保存或更新钥匙串中的凭据（服务 `zhiyaoxie.goatcounter.com`，账户 `visitor-stats`）。查询时优先读取环境变量 `GOATCOUNTER_API_TOKEN`，其次读取 Mac 钥匙串，最后提示手动输入。不要把密钥放入代码、配置文件或命令行参数。

```bash
bash visitor-stats.sh             # 累计，自 2026-12-01（接入月份）起
bash visitor-stats.sh 7           # 最近 7 天，含今天
bash visitor-stats.sh 30 --top 5  # 最近 30 天，各类别前 5 项
bash visitor-stats.sh --json      # 输出汇总 JSON，不写入网站
```

查询按香港时间从首日零点开始。总计和事件使用 GoatCounter API 原值，跨日累计并非全时段去重人数。地区数据受平台的地理统计口径影响。脚本不修改网站，也不会开启公开地图。

### 首页访客地图与自动更新

首页底部 `Global visitors` 面板（`_includes/visitors.html`、`assets/css/visitors.css`、`assets/js/visitors.js`）通过 `_config.yml` 中的 `show_visitor_stats` 控制开关，展示 `Cities + regions` 与 `Countries` 两种视图以及 `7 days` / `30 days` / `All time` 的 Page views 统计（含 `China Mainland` 与多城市国家 `city unrecorded` 聚合）。

- **每 6 小时自动更新**：[`.github/workflows/update-visitor-stats.yml`](.github/workflows/update-visitor-stats.yml) 通过 GitHub Actions Secret `POSTHOG_PERSONAL_API_KEY` 运行 `_tools/export-visitor-stats.py`，仅将最新汇总写入独立分支 `visitor-data` 的 `visitor-stats.json`，不改动 `master`。线上页面会先尝试在短超时内拉取 `visitor-data` 分支（配合 5 分钟本地缓存）再渲染数字与圆点，超时或离线时使用内嵌的 `_data/visitor_stats.json` 兜底。
- **随 Push 自动刷新本地基准数据**：运行 `bash sync-up.sh` 推送 `master` 时会自动先尝试执行一次 `python3 _tools/export-visitor-stats.py`（读取环境变量 `POSTHOG_PERSONAL_API_KEY` 或 Mac 钥匙串），顺带更新 `_data/visitor_stats.json` 并一并提交（若当前电脑未配置密钥或离线则跳过并提示）。手动刷新也可直接运行 `python3 _tools/export-visitor-stats.py`。
- **历史备份**：早期未启用版本的独立补丁保留在 `_tools/visitor-panel.patch`。修改 `.github/workflows/` 下文件并推送时，使用的 GitHub PAT 需包含 `workflow` 权限。

### PostHog 城市统计（可选）

在 `_config.yml` 中设置公开的 `posthog_token` 和项目所在的 `posthog_region`（us 或 eu）。令牌留空时关闭。仅正式域名发送页面浏览事件，不发送查询参数，不启用录屏。PostHog 根据请求 IP 推断大致城市。正式启用前检查隐私说明及同意设置。

运行 `python3 _tools/posthog-stats.py --days 30`，默认读取配置中的项目编号和区域，按提示输入有查询权限的个人密钥。个人密钥不要写进仓库。仅输出最多 10000 行城市汇总，不发布地图。tab_visits 按标签页临时标识去重，间隔 30 分钟重新计数，禁用存储时只计算浏览量。它不代表独立人数，也不要与 GoatCounter 相加。

在 [PostHog Events](https://us.posthog.com/project/824262/activity/events) 展开 Pageview，在 Properties 查看 City name、Country name、Host 和 Path name。网站自动上报，无需本地脚本常驻。

在 Settings → Personal API keys 创建仅限该项目的 Query Read 密钥，在项目根目录运行以下命令。只有主动执行安装命令才会启用定时归档。

```bash
bash visitor-stats.sh cities --save-token   # 按提示保存到本机钥匙串
bash visitor-stats.sh cities                # 近 30 天含今天，按浏览量显示前 10
bash visitor-stats.sh cities --days 7 --top 20
bash visitor-stats.sh cities --json
bash visitor-stats.sh cities --archive      # 立即回查过去 7 个完整香港日期
bash visitor-stats.sh cities --install      # 安装或更新 LaunchAgent
bash visitor-stats.sh cities --uninstall    # 停止自动归档
```

安装会复制脚本到本机，加载时及每天本机时间 09:15 运行，需要登录 Mac 且钥匙串可用。数据和日志在 `~/Library/Application Support/ZhiyaoVisitors/824262/`，不进入网站。按香港日期覆盖有数据的 YYYY-MM-DD.json，空结果不覆盖旧文件。超过一周未运行可用 `--archive --days 30` 补查。跨日或跨城市访问数不能直接相加当作独立人数。脚本更新后重新运行安装命令。
