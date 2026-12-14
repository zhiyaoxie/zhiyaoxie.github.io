"""Query private GoatCounter aggregates without modifying the site."""
import argparse
import datetime as dt
import getpass
import json
import os
import re
import sys
import subprocess
from urllib import error, parse, request

# The first tracking script was configured in December 2026.
FIRST_MONTH = dt.date(2026, 12, 1)
HK = dt.timezone(dt.timedelta(hours=8))
API = "https://zhiyaoxie.goatcounter.com/api/v0/stats/"


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("统计接口发生重定向，已停止请求。")


def client(token, start):
    opener = request.build_opener(NoRedirect)
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json",
               "Accept": "application/json", "User-Agent": "ZhiyaoSiteStats/1.0"}

    def query(endpoint, **params):
        params["start"] = start
        req = request.Request(API + endpoint + "?" + parse.urlencode(params), headers=headers)
        with opener.open(req, timeout=20) as response:
            result = json.load(response)
        if not isinstance(result, dict):
            raise RuntimeError("统计接口返回格式异常。")
        return result

    return query


def report(query, top):
    totals = query("total")
    locations = []
    while True:
        page = query("locations", limit=100, offset=len(locations))
        rows = page["stats"] or []
        locations.extend(rows)
        if not page.get("more"):
            break
        if not rows or len(locations) > 1000:
            raise RuntimeError("地区分页异常，未能获取完整数据。")
    hits = query("hits", limit=100)["hits"] or []
    refs = query("toprefs", limit=top)["stats"] or []
    return {
        "total": totals["total"],
        "total_events": totals["total_events"],
        "locations": [{"name": r["name"], "count": r["count"]} for r in locations],
        "top_pages": [{"name": r["path"], "count": r["count"]}
                      for r in hits if not r.get("event")][:top],
        "top_sources": [{"name": r["name"] or "直接访问 / 未知", "count": r["count"]}
                        for r in refs[:top]],
    }


def keychain(save=False):
    action = "add" if save else "find"
    cmd = ["/usr/bin/security", action + "-generic-password",
           "-s", "zhiyaoxie.goatcounter.com", "-a", "visitor-stats"]
    if save:
        # A trailing -w prompts directly in Terminal, keeping the token out of argv.
        return subprocess.run(cmd + ["-U", "-w"], check=True)
    result = subprocess.run(cmd + ["-w"], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""


def main():
    parser = argparse.ArgumentParser(description="查询 zhiyaoxie.goatcounter.com 的统计数据（只读）")
    parser.add_argument("period", nargs="?", default="all", choices=["all", "7", "30"],
                        help="累计或最近 7 / 30 个自然日，含今天，按香港时间")
    parser.add_argument("--top", type=int, default=10, help="显示前 N 项（1–100）")
    parser.add_argument("--json", action="store_true", help="输出 JSON 到标准输出")
    parser.add_argument("--save-token", action="store_true", help="保存或更新本机 macOS 钥匙串中的 Token")
    args = parser.parse_args()
    if args.save_token:
        if sys.platform != "darwin" or not sys.stdin.isatty():
            parser.error("请在 Mac 的交互式终端中保存 Token。")
        try:
            keychain(save=True)
        except (OSError, subprocess.CalledProcessError):
            sys.exit("未能保存 Token，请检查钥匙串是否已解锁。")
        print("已保存到 macOS 钥匙串。")
        return
    if not 1 <= args.top <= 100:
        parser.error("--top 范围为 1–100")
    token = os.environ.get("GOATCOUNTER_API_TOKEN", "").strip()
    if not token and sys.platform == "darwin":
        token = keychain()
    if not token:
        if not sys.stdin.isatty():
            parser.error("请在交互式终端运行，或设置 GOATCOUNTER_API_TOKEN。")
        token = getpass.getpass("GoatCounter API Token（输入不显示）: ").strip()
    if not token or not token.isascii() or not token.isprintable():
        parser.error("请输入有效的 API Token。")
    now = dt.datetime.now(HK)
    day = FIRST_MONTH if args.period == "all" else now.date() - dt.timedelta(days=int(args.period)-1)
    start = dt.datetime.combine(day, dt.time(), tzinfo=HK).astimezone(dt.timezone.utc)
    data = report(client(token, start.strftime("%Y-%m-%dT%H:%M:%SZ")), args.top)
    data.update(start_hkt=day.isoformat(), queried_at=now.isoformat(timespec="seconds"))
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    print(f"zhiyaoxie.com  |  {day} 至 {now:%Y-%m-%d %H:%M}（香港时间）")
    print(f"GoatCounter 总计（含事件） {data['total']:,}    其中事件 {data['total_events']:,}")
    print(f"地区记录 {len(data['locations'])} 项  ·  跨日统计不代表去重人数")
    for key, title in [("locations", "国家和地区"), ("top_pages", "热门页面"),
                       ("top_sources", "访问来源")]:
        print("\n" + title)
        if not data[key]:
            print("  暂无数据")
        for row in data[key][:args.top]:
            name = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', row["name"])
            print(f"  {row['count']:>8,}  {name}")


if __name__ == "__main__":
    try:
        main()
    except error.HTTPError as exc:
        reason = {401: "Token 无效或已撤销", 403: "请检查 Token 的 Stats 权限",
                  429: "请求过于频繁，请稍后重试"}.get(exc.code, "统计请求失败")
        sys.exit(f"HTTP {exc.code} · {parse.urlsplit(exc.url).path} · {reason}")
    except (error.URLError, OSError):
        sys.exit("无法连接 GoatCounter，请检查网络后重试。")
    except (KeyError, ValueError, TypeError, RuntimeError):
        sys.exit("无法解析 GoatCounter 的统计数据，请检查接口或稍后重试。")
    except (KeyboardInterrupt, EOFError):
        sys.exit("查询已取消。")
