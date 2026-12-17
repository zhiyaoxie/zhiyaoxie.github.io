"""Read city aggregates without publishing data or saving credentials."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request

config = (Path(__file__).resolve().parents[1] / "_config.yml").read_text()
project = re.search(r"(?m)^posthog_project_id: +(\d+)$", config)
region = re.search(r'(?m)^posthog_region: +"(us|eu)"$', config)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("project", type=int, nargs="?", default=int(project[1]) if project else None, help="numeric PostHog project ID")
parser.add_argument("--region", choices=["us", "eu"], default=region[1] if region else None)
parser.add_argument("--days", type=int, default=30, choices=range(1, 366), metavar="1-365")
args = parser.parse_args()
if not args.project or not args.region:
    parser.error("Set posthog_project_id and posthog_region in _config.yml or specify project and --region.")
query = f"""
SELECT properties.$geoip_country_name AS country,
       properties.$geoip_subdivision_1_name AS region_name,
       properties.$geoip_city_name AS city,
       uniqExactIf(distinct_id, properties.tab_visit = true) AS tab_visits,
       count() AS pageviews
FROM events
WHERE event = '$pageview' AND timestamp >= now() - INTERVAL {args.days} DAY
  AND properties.$host IN ('zhiyaoxie.com', 'www.zhiyaoxie.com')
GROUP BY country, region_name, city
ORDER BY pageviews DESC
LIMIT 10000
"""
key = os.getenv("POSTHOG_PERSONAL_API_KEY") or getpass.getpass("PostHog personal API key: ")
request = urllib.request.Request(
    f"https://{args.region}.posthog.com/api/projects/{args.project}/query/",
    data=json.dumps({"query": {"kind": "HogQLQuery", "query": query}}).encode(),
    headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
)
try:
    with urllib.request.urlopen(request, timeout=45) as response:
        result = json.load(response)
except urllib.error.URLError as error:
    raise SystemExit(f"PostHog request failed: {error}")
if result.get("error") or "results" not in result:
    raise SystemExit("PostHog did not return a completed report.")
print(json.dumps([dict(zip(result["columns"], row)) for row in result["results"]],
                 ensure_ascii=False, indent=2))
