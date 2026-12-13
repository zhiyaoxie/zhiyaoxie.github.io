# Zhiyao Xie academic website

个人学术主页 V3.4，使用 Jekyll + Markdown + CSS + JavaScript。

- 网站：https://zhiyaoxie.com/
- 仓库：https://github.com/zhiyaoxie/zhiyaoxie.github.io
- 本地目录：`~/Documents/Codex/zhiyaoxie-website`
- GitHub Pages 从 `master` 发布；Push 到该分支会触发上线。

## 多电脑同步

每台电脑独立克隆，通过 GitHub 同步，不用 Dropbox 同步仓库。修改前运行：

```bash
bash sync-down.sh
```

修改完成、准备上线时运行（会提交所有未忽略的修改并推送）：

```bash
bash sync-up.sh "说明本次修改"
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
| 完整论文 | `_includes/publications-records.md` |
| 六个研究方向与精选论文 | `_data/research_directions.json` |
| 首页统计 | `_includes/home-statistics.html` |
| 新闻 / 媒体报道 | `_pages/news.md` / `_includes/media-coverage.md` |
| 学生 / Biography / 招聘 | `_pages/students.md` / `_pages/profile.md` / `_pages/recruitment.md` |
| 样式 / 交互 | `assets/css/violet.css` / `assets/js/violet-publications.js` |

修改精选论文标题时，同步研究方向数据中的 `match`。首页新闻摘要与完整 News 需按需同步修改。
AI 协作请先阅读 `AGENTS.md`。保留真实照片、论文资源及原始链接；不提交 `_site/`、`vendor/`、预览 ZIP 等生成文件。

基于 academicpages / Minimal Mistakes 模板；保留原始 `LICENSE`。
