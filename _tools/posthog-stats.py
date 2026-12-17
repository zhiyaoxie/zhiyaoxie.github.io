"""查询 PostHog 城市汇总，可选在 Mac 上定时归档。"""
import argparse
from datetime import datetime, timedelta, timezone
import getpass
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

os.umask(0o077)
source = Path(__file__).resolve()
config_path = source.parents[1] / "_config.yml"
config = config_path.read_text() if config_path.exists() else ""
project = re.search(r"(?m)^posthog_project_id: +(\d+)$", config)
region = re.search(r'(?m)^posthog_region: +"(us|eu)"$', config)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("project", type=int, nargs="?", default=int(project[1]) if project else None)
parser.add_argument("--region", choices=["us", "eu"], default=region[1] if region else None)
parser.add_argument("--days", type=int, metavar="1-365", help="查询天数，默认 30，归档默认 7")
parser.add_argument("--top", type=int, default=10, help="终端显示的城市数量")
parser.add_argument("--table", action="store_true", help=argparse.SUPPRESS)
parser.add_argument("--json", action="store_true", help="输出全部城市 JSON")
mode = parser.add_mutually_exclusive_group()
for flag, desc in [('save-token','保存到 Mac 钥匙串'), ('archive','按日归档，不含今天'),
                   ('install','安装每日归档任务'), ('uninstall','停止定时任务，保留数据')]:
    mode.add_argument('--'+flag, action='store_true', help=desc)
args = parser.parse_args()
if not args.project or not args.region:
    parser.error("Set posthog_project_id and posthog_region or specify project and --region.")
days = args.days if args.days is not None else (7 if args.archive else 30)
if not 1 <= days <= 365 or args.top < 1:
    parser.error("days must be 1–365 and top must be positive")
host = f"{args.region}.posthog.com"
label = f"com.zhiyaoxie.visitors.{args.region}.{args.project}"
folder = Path.home() / "Library/Application Support/ZhiyaoVisitors" / str(args.project)
plist = Path.home() / "Library/LaunchAgents" / (label + ".plist")
domain = f"gui/{os.getuid()}"
account = f"visitor-stats-{args.project}"


def keychain(save=False):
    base = ['/usr/bin/security', 'add-generic-password' if save else 'find-generic-password',
            '-s', host, '-a', account]
    if save:
        subprocess.run(base + ['-U', '-w'], check=True)
        return
    result = subprocess.run(base + ['-w'], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ''


def schedule():
    if args.install:
        if not keychain():
            sys.exit("请先运行 bash visitor-stats.sh cities --save-token")
        folder.mkdir(parents=True, exist_ok=True)
        plist.parent.mkdir(parents=True, exist_ok=True)
        worker = folder / source.name
        shutil.copyfile(source, worker)
        job = dict(Label=label, ProgramArguments=[sys.executable, str(worker), str(args.project),
                   '--region', args.region, '--archive'], RunAtLoad=True,
                   StartCalendarInterval=dict(Hour=9, Minute=15),
                   StandardErrorPath=str(folder / 'errors.log'),
                   StandardOutPath=str(folder / 'archive.log'))
        plist.write_bytes(plistlib.dumps(job))
    target = domain + '/' + label
    if subprocess.run(['launchctl','print',target], capture_output=True).returncode == 0:
        subprocess.run(['launchctl','bootout',target], check=True)
    if args.install:
        subprocess.run(['launchctl','bootstrap',domain,str(plist)], check=True)
        print('已安装，每天本机时间 09:15 归档到', folder)
    else:
        plist.unlink(missing_ok=True)
        print('已停止，保留历史数据和钥匙串凭据')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def query(key, start, end):
    day = "toString(toDate(timestamp, 'Asia/Hong_Kong')) AS visit_day," if args.archive else ""
    group = "visit_day," if args.archive else ""
    sql = f"""
SELECT {day} properties.$geoip_country_name AS country,
       properties.$geoip_subdivision_1_name AS region_name,
       properties.$geoip_city_name AS city,
       uniqExactIf(distinct_id, properties.tab_visit = true) AS tab_visits,
       count() AS pageviews
FROM events
WHERE event = '$pageview' AND timestamp >= toDateTime({int(start.timestamp())})
  AND timestamp < toDateTime({int(end.timestamp())})
  AND properties.$host IN ('zhiyaoxie.com', 'www.zhiyaoxie.com')
GROUP BY {group} country, region_name, city
ORDER BY pageviews DESC LIMIT 10000
"""
    request = urllib.request.Request(
        f"https://{host}/api/projects/{args.project}/query/",
        data=json.dumps({"query": {"kind": "HogQLQuery", "query": sql}}).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=45) as response:
            result = json.load(response)
    except urllib.error.URLError as error:
        sys.exit(f"PostHog 查询失败 {error}，请检查网络和 Query Read 权限")
    if result.get("error") or not isinstance(result.get("results"), list):
        sys.exit("PostHog 未返回完整结果")
    if result.get("hasMore") or len(result["results"]) >= 10000:
        sys.exit("结果可能被截断，请缩短 --days")
    return [dict(zip(result["columns"], row)) for row in result["results"]]


def main():
    if args.save_token:
        keychain(True)
        return
    if args.install or args.uninstall:
        schedule()
        return
    key = os.getenv("POSTHOG_PERSONAL_API_KEY", "").strip()
    if not key and sys.platform == 'darwin':
        key = keychain()
    if not key and sys.stdin.isatty():
        key = getpass.getpass('PostHog personal API key: ').strip()
    if not key or key.startswith('phc_'):
        sys.exit("需要 PostHog Personal API Key，请运行 bash visitor-stats.sh cities --save-token")
    now = datetime.now(timezone(timedelta(hours=8)))
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = midnight - timedelta(days=days if args.archive else days - 1)
    rows = query(key, start, midnight if args.archive else now)
    if args.archive:
        folder.mkdir(parents=True, exist_ok=True)
        daily = {}
        for row in rows:
            daily.setdefault(row['visit_day'], []).append(row)
        for date, records in daily.items():
            datetime.strptime(date, '%Y-%m-%d')
            path = folder / (date + '.json')
            tmp = path.with_suffix(f'.{os.getpid()}.tmp')
            tmp.write_text(json.dumps(records, ensure_ascii=False, indent=2))
            tmp.replace(path)
        print(now.isoformat(), '已更新', len(daily), '个有访问的日期', folder)
    elif args.json or not args.table:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        print(f"香港时间 {start.date()} 至今，共 {sum(r['pageviews'] for r in rows)} 次浏览")
        print("访问  浏览  城市 / 地区 / 国家")
        for row in rows[:args.top]:
            place = ' / '.join(row[k] or '未知' for k in ('city','region_name','country'))
            print(f"{row['tab_visits']:4} {row['pageviews']:5}  {place}")


if __name__ == '__main__':
    main()
