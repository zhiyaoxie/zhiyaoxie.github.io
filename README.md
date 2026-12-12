# Zhiyao Xie academic website

当前为确认过的 V3.4，沿用 Jekyll + Markdown + CSS + JavaScript。工作分支 `v3.4-local`；尚未 Push 或上线。

## 日常修改

1. 在当前电脑运行 `_tools/site status`，确认分支和改动。
2. 已完成远程同步配置后，运行 `_tools/site update` 获取当前分支最新内容；它只允许干净工作区和 fast-forward 更新，不会自动 stash 或处理冲突。
3. AI 或手动修改源码，运行 `_tools/site check`。模板/样式变化再运行 `_tools/site build`。
4. 运行 `_tools/site preview`，在浏览器打开 http://127.0.0.1:4000/；停止时按 Ctrl+C。
5. 查看 `git diff`。按一次完整修改提交，使用有意义的 commit message；不要把缓存和预览 ZIP 加进 Git。
6. 在明确授权后才 Push 工作分支。正式发布前先核对 GitHub Pages/Actions 当前设置。

`fastpush.sh` 是原仓库遗留脚本，会直接提交和 Push；本项目的新流程不使用它。

## 在新电脑准备

安装 Git、Ruby/Bundler、Python 3；Node 用于 JavaScript 语法检查。
从同一 GitHub 仓库克隆到本地非云盘目录。可使用 `--depth 20 --no-tags` 减少旧历史下载；它不会减少当前版本必需的图片/PDF等资源。

本地预览使用 `_tools/Gemfile` 和锁文件，执行：

```sh
_tools/site setup
_tools/site build
_tools/site preview
```

依赖安装到本项目 `vendor/bundle/`，不提交；无需复制上一台电脑的 Ruby gems。根目录原 Gemfile 保留给现有 GitHub Pages 发布流程，后续核对真实发布环境时再决定是否调整。
本轮工具链在 macOS Ruby 2.6.10 上完成验证；其他电脑若 Ruby 或本地编译依赖不兼容，先解决环境差异，不要直接覆盖锁文件。

## 多电脑同步

各电脑有独立本地克隆；通过 GitHub 同步提交，不用 Dropbox 同步整个 `.git`。
第一次工作分支 Push 获得授权并完成后，其他电脑显式 fetch 并切换到同名跟踪分支；若 clone 只抓取 master，需要先添加/获取该分支。
换电脑前保存并提交工作，再在授权后 Push；新电脑 Pull 后继续。仅修改本地文件或 Commit 都不会自动同步到另一台电脑。
当前 `v3.4-local` 只在本机，未 Push，因此其他电脑暂时看不到本次修改。
若两台电脑同时修改，应先比较并解决冲突，不使用强制 Push 或 reset 覆盖对方。

## 内容入口

| 内容 | 文件 |
|---|---|
| 全部论文及作者标记 | `_includes/publications-records.md` |
| 六方向名称、介绍与精选论文 | `_data/research_directions.json` |
| 首页统计及 Google Scholar 链接 | `_includes/home-statistics.html` |
| 首页 Biography、荣誉、新闻摘要 | `_pages/about.md` |
| 完整 News | `_pages/news.md` |
| Media Coverage | `_includes/media-coverage.md` |
| 学生及占位照片 | `_pages/students.md` |
| 完整 Biography 和荣誉 | `_pages/profile.md` |
| 招聘信息 | `_pages/recruitment.md` |
| 共享模板与布局 | `_includes/`、`_layouts/` |
| 样式、筛选、轮播 | `assets/css/violet.css`、`assets/js/violet-publications.js` |
| 科研示意图 | `assets/images/research/*.svg` |

添加或修改论文后：若它在精选列表中，修改首行时同步 JSON 中的 `match`，运行 `_tools/site check` 验证引用。数字 `source_index` 仅为早期审阅辅助信息，不参与渲染；实际以 `match` 为准。
首页三个主数字目前为 90+、70+、3,500+；两组 EDA 数量自动计算。引用数及 stars 由作者提供，需手动更新。
首页 News 摘要与完整 News 目前分开维护；更新新闻时按需要同步摘要。

## 资源与版本管理

原有 PDF、PPT、照片及视频从 GitHub 完整仓库保留，不用 lite 包覆盖/删除它们。保留原路径，避免破坏论文链接。
`_site/`、`vendor/`、`.bundle/`、缓存、`outputs/`、`work/` 和 `.DS_Store` 被忽略；历史已提交的大文件不会因忽略规则而消失。
不要把交付 ZIP、含内嵌图片的单文件预览、截图反复提交到源码仓库。不要为节省空间直接删媒体或重写历史。

## 发布边界

本地 build/preview 不发布。GitHub Pages 的发布分支和 Actions 触发条件尚待部署阶段确认。后续发布采用明确的合并/Push 操作，保留可回滚提交；现阶段不更改 CNAME、DNS 或远程内容。

## Attribution

Based on the academicpages / Minimal Mistakes academic website template. Original license and attribution remain in LICENSE and the original template files.
