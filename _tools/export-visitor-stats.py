#!/usr/bin/env python3
"""Export PostHog 7d / 30d / All-time visitor aggregates for the homepage map."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.request

HK = timezone(timedelta(hours=8))
ROOT = Path(__file__).resolve().parents[1]

CITY_STATES = {"Hong Kong", "Singapore", "Macao", "Monaco", "Vatican City"}

# Country/territory representative coordinates (lon, lat)
COUNTRY_COORDS = {
    "Afghanistan": (67.71, 33.94),
    "Albania": (20.17, 41.15),
    "Algeria": (1.66, 28.03),
    "Andorra": (1.52, 42.51),
    "Angola": (17.87, -11.20),
    "Argentina": (-63.62, -38.42),
    "Armenia": (45.04, 40.07),
    "Australia": (133.78, -25.27),
    "Austria": (14.55, 47.52),
    "Azerbaijan": (47.58, 40.14),
    "Bahamas": (-77.40, 25.03),
    "Bahrain": (50.56, 26.07),
    "Bangladesh": (90.36, 23.68),
    "Belarus": (27.95, 53.71),
    "Belgium": (4.47, 50.50),
    "Belize": (-88.50, 17.19),
    "Benin": (2.32, 9.31),
    "Bhutan": (90.43, 27.51),
    "Bolivia": (-63.59, -16.29),
    "Bosnia and Herzegovina": (17.68, 43.92),
    "Botswana": (24.68, -22.33),
    "Brazil": (-51.93, -14.24),
    "Brunei": (114.73, 4.54),
    "Bulgaria": (25.49, 42.73),
    "Cambodia": (104.99, 12.57),
    "Cameroon": (12.35, 7.37),
    "Canada": (-106.35, 56.13),
    "Chile": (-71.54, -35.68),
    "China": (104.20, 35.86),
    "China Mainland": (104.20, 35.86),
    "Colombia": (-74.30, 4.57),
    "Costa Rica": (-83.75, 9.75),
    "Croatia": (15.20, 45.10),
    "Cuba": (-77.78, 21.52),
    "Cyprus": (33.43, 35.13),
    "Czechia": (15.47, 49.82),
    "Czech Republic": (15.47, 49.82),
    "Denmark": (9.50, 56.26),
    "Dominican Republic": (-70.16, 18.74),
    "Ecuador": (-78.18, -1.83),
    "Egypt": (30.80, 26.82),
    "El Salvador": (-88.90, 13.79),
    "Estonia": (25.01, 58.60),
    "Ethiopia": (40.49, 9.15),
    "Finland": (25.75, 61.92),
    "France": (2.21, 46.23),
    "Georgia": (43.36, 42.32),
    "Germany": (10.45, 51.17),
    "Ghana": (-1.02, 7.95),
    "Greece": (21.82, 39.07),
    "Guatemala": (-90.23, 15.78),
    "Honduras": (-86.24, 15.20),
    "Hong Kong": (114.17, 22.32),
    "Hungary": (19.50, 47.16),
    "Iceland": (-19.02, 64.96),
    "India": (78.96, 20.59),
    "Indonesia": (113.92, -0.79),
    "Iran": (53.69, 32.43),
    "Iraq": (43.68, 33.22),
    "Ireland": (-8.24, 53.41),
    "Israel": (34.85, 31.05),
    "Italy": (12.57, 41.87),
    "Jamaica": (-77.30, 18.11),
    "Japan": (138.25, 36.20),
    "Jordan": (36.24, 30.59),
    "Kazakhstan": (66.92, 48.02),
    "Kenya": (37.91, -0.02),
    "Kuwait": (47.48, 29.31),
    "Kyrgyzstan": (74.77, 41.20),
    "Laos": (102.50, 19.86),
    "Latvia": (24.60, 56.88),
    "Lebanon": (35.86, 33.85),
    "Lithuania": (23.88, 55.17),
    "Luxembourg": (6.13, 49.82),
    "Macao": (113.54, 22.20),
    "Malaysia": (101.98, 4.21),
    "Malta": (14.38, 35.94),
    "Mexico": (-102.55, 23.63),
    "Moldova": (28.37, 47.41),
    "Mongolia": (103.85, 46.86),
    "Morocco": (-7.09, 31.79),
    "Myanmar": (95.96, 21.92),
    "Nepal": (84.12, 28.39),
    "Netherlands": (5.29, 52.13),
    "New Zealand": (174.89, -40.90),
    "Nicaragua": (-85.21, 12.87),
    "Nigeria": (8.68, 9.08),
    "North Macedonia": (21.75, 41.61),
    "Norway": (8.47, 60.47),
    "Oman": (55.92, 21.51),
    "Pakistan": (69.35, 30.38),
    "Panama": (-80.78, 8.54),
    "Paraguay": (-58.44, -23.44),
    "Peru": (-75.02, -9.19),
    "Philippines": (121.77, 12.88),
    "Poland": (19.15, 51.92),
    "Portugal": (-8.22, 39.40),
    "Puerto Rico": (-66.59, 18.22),
    "Qatar": (51.18, 25.35),
    "Romania": (24.97, 45.94),
    "Russia": (105.32, 61.52),
    "Saudi Arabia": (45.08, 23.89),
    "Senegal": (-14.45, 14.50),
    "Serbia": (21.01, 44.02),
    "Singapore": (103.82, 1.35),
    "Slovakia": (19.70, 48.67),
    "Slovenia": (15.00, 46.15),
    "South Africa": (22.94, -30.56),
    "South Korea": (127.77, 35.91),
    "Spain": (-3.75, 40.46),
    "Sri Lanka": (80.77, 7.87),
    "Sweden": (18.64, 60.13),
    "Switzerland": (8.23, 46.82),
    "Taiwan": (121.00, 23.70),
    "Tanzania": (34.89, -6.37),
    "Thailand": (100.99, 15.87),
    "Tunisia": (9.54, 33.89),
    "Türkiye": (35.24, 38.96),
    "Turkey": (35.24, 38.96),
    "Ukraine": (31.17, 48.38),
    "United Arab Emirates": (53.85, 23.42),
    "United Kingdom": (-3.44, 55.38),
    "United States": (-98.00, 39.00),
    "Uruguay": (-55.77, -32.52),
    "Uzbekistan": (64.59, 41.38),
    "Venezuela": (-66.59, 6.42),
    "Vietnam": (108.28, 14.06),
}

# Major cities + observed cities (country_name, city_name) -> (lon, lat)
CITY_COORDS = {
    # United States
    ("United States", "Los Angeles"): (-118.24, 34.05),
    ("United States", "San Jose"): (-121.89, 37.34),
    ("United States", "San Francisco"): (-122.42, 37.77),
    ("United States", "Oakland"): (-122.27, 37.80),
    ("United States", "Santa Clara"): (-121.96, 37.35),
    ("United States", "Mountain View"): (-122.08, 37.39),
    ("United States", "Palo Alto"): (-122.14, 37.44),
    ("United States", "Berkeley"): (-122.27, 37.87),
    ("United States", "Seattle"): (-122.33, 47.61),
    ("United States", "Portland"): (-122.68, 45.52),
    ("United States", "The Dalles"): (-121.18, 45.59),
    ("United States", "San Diego"): (-117.16, 32.72),
    ("United States", "Las Vegas"): (-115.14, 36.17),
    ("United States", "Phoenix"): (-112.07, 33.45),
    ("United States", "Salt Lake City"): (-111.89, 40.76),
    ("United States", "Draper"): (-111.86, 40.52),
    ("United States", "Denver"): (-104.99, 39.74),
    ("United States", "Austin"): (-97.74, 30.27),
    ("United States", "Dallas"): (-96.80, 32.78),
    ("United States", "Houston"): (-95.37, 29.76),
    ("United States", "Minneapolis"): (-93.27, 44.98),
    ("United States", "Chicago"): (-87.63, 41.88),
    ("United States", "Ann Arbor"): (-83.74, 42.28),
    ("United States", "Atlanta"): (-84.39, 33.75),
    ("United States", "Miami"): (-80.19, 25.76),
    ("United States", "Boca Raton"): (-80.08, 26.36),
    ("United States", "Durham"): (-78.90, 35.99),
    ("United States", "Raleigh"): (-78.64, 35.78),
    ("United States", "Winston-Salem"): (-80.24, 36.10),
    ("United States", "Washington"): (-77.04, 38.91),
    ("United States", "Manassas"): (-77.48, 38.75),
    ("United States", "Ashburn"): (-77.49, 39.04),
    ("United States", "Philadelphia"): (-75.17, 39.95),
    ("United States", "Pittsburgh"): (-80.00, 40.44),
    ("United States", "New Brunswick"): (-74.45, 40.49),
    ("United States", "New York"): (-74.01, 40.71),
    ("United States", "Boston"): (-71.06, 42.36),
    ("United States", "Cambridge"): (-71.11, 42.37),
    # China Mainland
    ("China Mainland", "Beijing"): (116.41, 39.90),
    ("China Mainland", "Shanghai"): (121.47, 31.23),
    ("China Mainland", "Shenzhen"): (114.06, 22.54),
    ("China Mainland", "Guangzhou"): (113.26, 23.13),
    ("China Mainland", "Hangzhou"): (120.16, 30.27),
    ("China Mainland", "Nanjing"): (118.80, 32.06),
    ("China Mainland", "Suzhou"): (120.59, 31.30),
    ("China Mainland", "Hefei"): (117.23, 31.82),
    ("China Mainland", "Wuhan"): (114.31, 30.59),
    ("China Mainland", "Chengdu"): (104.07, 30.57),
    ("China Mainland", "Xi'an"): (108.94, 34.34),
    ("China Mainland", "Tianjin"): (117.20, 39.08),
    ("China Mainland", "Changsha"): (112.94, 28.23),
    ("China Mainland", "Harbin"): (126.54, 45.80),
    ("China Mainland", "Xiamen"): (118.09, 24.48),
    ("China Mainland", "Fuzhou"): (119.30, 26.08),
    ("China Mainland", "Zhuhai"): (113.58, 22.27),
    # Taiwan
    ("Taiwan", "New Taipei City"): (121.46, 25.01),
    ("Taiwan", "Taipei"): (121.56, 25.03),
    ("Taiwan", "Hsinchu"): (120.97, 24.81),
    ("Taiwan", "Taichung"): (120.67, 24.15),
    ("Taiwan", "Kaohsiung"): (120.30, 22.63),
    # Asia-Pacific
    ("Japan", "Tokyo"): (139.69, 35.69),
    ("Japan", "Osaka"): (135.50, 34.69),
    ("Japan", "Kyoto"): (135.77, 35.01),
    ("South Korea", "Seoul"): (126.98, 37.57),
    ("South Korea", "Daejeon"): (127.38, 36.35),
    ("India", "Hyderabad"): (78.49, 17.39),
    ("India", "Bengaluru"): (77.59, 12.97),
    ("India", "Mumbai"): (72.88, 19.08),
    ("India", "New Delhi"): (77.21, 28.61),
    ("Indonesia", "Palembang"): (104.78, -2.98),
    ("Indonesia", "Jakarta"): (106.85, -6.21),
    ("Malaysia", "Kuala Lumpur"): (101.69, 3.14),
    ("Thailand", "Bangkok"): (100.50, 13.76),
    ("Vietnam", "Hanoi"): (105.83, 21.03),
    ("Australia", "Sydney"): (151.21, -33.87),
    ("Australia", "Melbourne"): (144.96, -37.81),
    # Europe & Middle East
    ("United Kingdom", "London"): (-0.13, 51.51),
    ("United Kingdom", "Cambridge"): (0.12, 52.21),
    ("United Kingdom", "Oxford"): (-1.26, 51.75),
    ("United Kingdom", "Edinburgh"): (-3.19, 55.95),
    ("France", "Paris"): (2.35, 48.86),
    ("France", "Puteaux"): (2.24, 48.88),
    ("France", "Grenoble"): (5.72, 45.19),
    ("Germany", "Tübingen"): (9.06, 48.52),
    ("Germany", "Munich"): (11.58, 48.14),
    ("Germany", "Berlin"): (13.40, 52.52),
    ("Germany", "Dresden"): (13.74, 51.05),
    ("Switzerland", "Zurich"): (8.54, 47.37),
    ("Switzerland", "Lausanne"): (6.63, 46.52),
    ("Netherlands", "Amsterdam"): (4.90, 52.37),
    ("Netherlands", "Eindhoven"): (5.47, 51.44),
    ("Italy", "Milan"): (9.19, 45.46),
    ("Italy", "Rome"): (12.50, 41.90),
    ("Italy", "Turin"): (7.69, 45.07),
    ("Italy", "Catania"): (15.09, 37.50),
    ("Spain", "Madrid"): (-3.70, 40.42),
    ("Spain", "Barcelona"): (2.17, 41.39),
    ("Sweden", "Stockholm"): (18.07, 59.33),
    ("Finland", "Helsinki"): (24.94, 60.17),
    ("Türkiye", "Ankara"): (32.86, 39.93),
    ("Türkiye", "Istanbul"): (28.98, 41.01),
    ("Saudi Arabia", "Jeddah"): (39.19, 21.49),
    ("Saudi Arabia", "Riyadh"): (46.68, 24.71),
    ("United Arab Emirates", "Dubai"): (55.27, 25.20),
    ("Azerbaijan", "Baku"): (49.87, 40.41),
    # Americas
    ("Canada", "Toronto"): (-79.38, 43.65),
    ("Canada", "Waterloo"): (-80.52, 43.46),
    ("Canada", "Vancouver"): (-123.12, 49.28),
    ("Canada", "Montreal"): (-73.57, 45.50),
    ("Mexico", "Mexico City"): (-99.13, 19.43),
    ("Mexico", "Comalcalco"): (-93.22, 18.26),
    ("Mexico", "Tuxtla Gutiérrez"): (-93.12, 16.75),
    ("Brazil", "São Paulo"): (-46.63, -23.55),
    ("Brazil", "Gramado"): (-50.87, -29.38),
    ("Argentina", "Buenos Aires"): (-58.38, -34.60),
    ("Argentina", "Hurlingham"): (-58.64, -34.59),
    ("Argentina", "La Rioja"): (-66.86, -29.41),
    ("Chile", "Santiago"): (-70.67, -33.45),
    ("Colombia", "Bogotá"): (-74.07, 4.71),
    ("Colombia", "Barranquilla"): (-74.80, 10.96),
    ("Colombia", "Jamundí"): (-76.54, 3.26),
    ("Ecuador", "Quito"): (-78.47, -0.18),
    ("Ecuador", "General Villamil"): (-80.45, -2.63),
    ("Peru", "Lima"): (-77.04, -12.05),
    ("Venezuela", "Caracas"): (-66.90, 10.48),
    ("Venezuela", "Ciudad Ojeda"): (-71.31, 10.20),
    ("Venezuela", "Quíbor"): (-69.62, 9.93),
    ("Dominican Republic", "Santo Domingo Province"): (-69.93, 18.49),
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_config():
    cfg_path = ROOT / "_config.yml"
    cfg = cfg_path.read_text() if cfg_path.exists() else ""
    project = re.search(r"(?m)^posthog_project_id: +(\d+)$", cfg)
    region = re.search(r'(?m)^posthog_region: +"(us|eu)"$', cfg)
    return (int(project[1]) if project else None, region[1] if region else None)


def read_key(host, project):
    key = os.getenv("POSTHOG_PERSONAL_API_KEY", "").strip()
    if not key and sys.platform == "darwin":
        res = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", host, "-a", f"visitor-stats-{project}", "-w"],
            capture_output=True, text=True,
        )
        if res.returncode == 0:
            key = res.stdout.strip()
    return key


def query_posthog(host, project, key, days):
    now = datetime.now(HK)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = midnight - timedelta(days=days - 1)
    sql = f"""
SELECT properties.$geoip_country_name AS country,
       properties.$geoip_subdivision_1_name AS region_name,
       properties.$geoip_city_name AS city,
       avg(toFloat(properties.$geoip_longitude)) AS lon,
       avg(toFloat(properties.$geoip_latitude)) AS lat,
       count() AS pageviews
FROM events
WHERE event = '$pageview' AND timestamp >= toDateTime({int(start.timestamp())})
  AND timestamp < toDateTime({int(now.timestamp())})
  AND properties.$host IN ('zhiyaoxie.com', 'www.zhiyaoxie.com')
GROUP BY country, region_name, city
ORDER BY pageviews DESC LIMIT 10000
"""
    req = urllib.request.Request(
        f"https://{host}/api/projects/{project}/query/",
        data=json.dumps({"query": {"kind": "HogQLQuery", "query": sql}}).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urllib.request.build_opener(NoRedirect).open(req, timeout=45) as resp:
        res = json.load(resp)
    if res.get("error") or not isinstance(res.get("results"), list):
        raise RuntimeError(f"PostHog query failed: {res.get('error')}")
    return [dict(zip(res["columns"], row)) for row in res["results"]]


def normalize_country(raw_country):
    if not raw_country:
        return None
    return "China Mainland" if raw_country == "China" else raw_country


def valid_coords(lon, lat):
    return isinstance(lon, (int, float)) and isinstance(lat, (int, float)) and -180 <= lon <= 180 and -90 <= lat <= 90


def aggregate(rows):
    regions = {}
    for row in rows:
        c = normalize_country(row["country"])
        if not c:
            continue
        pv = int(row["pageviews"])
        lon, lat = row.get("lon"), row.get("lat")
        reg = regions.setdefault(c, {"pv": 0, "unknown_pv": 0, "cities": {}, "coords": None, "city_coords": {}})
        reg["pv"] += pv
        if reg["coords"] is None and valid_coords(lon, lat):
            reg["coords"] = (round(lon, 2), round(lat, 2))
        if c in CITY_STATES:
            if row["city"] is None:
                reg["unknown_pv"] += pv
            continue
        city = row["city"]
        if not city:
            if row["region_name"] == "Tokyo":
                city = "Tokyo"
            elif row["region_name"] == "Taipei City":
                city = "Taipei"
            elif row["region_name"] == "Santo Domingo Province":
                city = "Santo Domingo Province"
        coords = CITY_COORDS.get((c, city)) if city else None
        if coords is None and city and valid_coords(lon, lat):
            coords = (round(lon, 2), round(lat, 2))
        if city and coords is not None:
            reg["cities"][city] = reg["cities"].get(city, 0) + pv
            reg["city_coords"].setdefault(city, coords)
        else:
            reg["unknown_pv"] += pv
    return regions


def build_payload(rows_7, rows_30, rows_all):
    m7, m30, mall = aggregate(rows_7), aggregate(rows_30), aggregate(rows_all)
    countries = sorted(mall.keys(), key=lambda c: (-mall[c]["pv"], c))

    regions_out = []
    places_out = []
    for c in countries:
        coords_c = COUNTRY_COORDS.get(c) or mall[c]["coords"]
        if coords_c is None:
            continue
        lon_c, lat_c = coords_c
        city_names = sorted(mall[c]["cities"].keys(), key=lambda cn: (-mall[c]["cities"][cn], cn))
        city_summary = [
            {
                "name": cn,
                "views": [
                    m7.get(c, {}).get("cities", {}).get(cn, 0),
                    m30.get(c, {}).get("cities", {}).get(cn, 0),
                    mall[c]["cities"][cn],
                ],
            }
            for cn in city_names
        ]
        regions_out.append({
            "name": c,
            "lon": lon_c,
            "lat": lat_c,
            "views": [m7.get(c, {}).get("pv", 0), m30.get(c, {}).get("pv", 0), mall[c]["pv"]],
            "unknown_views": [m7.get(c, {}).get("unknown_pv", 0), m30.get(c, {}).get("unknown_pv", 0), mall[c]["unknown_pv"]],
            "city_state": c in CITY_STATES,
            "cities": city_summary,
        })

        if c in CITY_STATES:
            places_out.append({
                "name": c,
                "country": c,
                "lon": lon_c,
                "lat": lat_c,
                "kind": "city",
                "views": [m7.get(c, {}).get("pv", 0), m30.get(c, {}).get("pv", 0), mall[c]["pv"]],
                "unknown_views": [m7.get(c, {}).get("unknown_pv", 0), m30.get(c, {}).get("unknown_pv", 0), mall[c]["unknown_pv"]],
            })
        else:
            for cn in city_names:
                lon, lat = mall[c]["city_coords"][cn]
                places_out.append({
                    "name": cn,
                    "country": c,
                    "lon": lon,
                    "lat": lat,
                    "kind": "city",
                    "views": [
                        m7.get(c, {}).get("cities", {}).get(cn, 0),
                        m30.get(c, {}).get("cities", {}).get(cn, 0),
                        mall[c]["cities"][cn],
                    ],
                })
            if mall[c]["unknown_pv"] > 0:
                places_out.append({
                    "name": f"{c} (city unrecorded)",
                    "country": c,
                    "lon": lon_c,
                    "lat": lat_c,
                    "kind": "unrecorded",
                    "views": [
                        m7.get(c, {}).get("unknown_pv", 0),
                        m30.get(c, {}).get("unknown_pv", 0),
                        mall[c]["unknown_pv"],
                    ],
                })

    places_out.sort(key=lambda x: (-x["views"][2], x["name"]))
    return {
        "periods": [7, 30, 365],
        "views": [
            sum(r["pageviews"] for r in rows_7),
            sum(r["pageviews"] for r in rows_30),
            sum(r["pageviews"] for r in rows_all),
        ],
        "regions": regions_out,
        "places": places_out,
    }


def main():
    default_project, default_region = read_config()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=int, default=default_project)
    parser.add_argument("--region", choices=["us", "eu"], default=default_region)
    parser.add_argument("--out", type=Path, default=ROOT / "_data/visitor_stats.json")
    args = parser.parse_args()
    if not args.project or not args.region:
        parser.error("Missing PostHog project ID or region.")
    host = f"{args.region}.posthog.com"
    key = read_key(host, args.project)
    if not key or key.startswith("phc_"):
        sys.exit("POSTHOG_PERSONAL_API_KEY (or macOS Keychain entry) is required.")

    rows_7 = query_posthog(host, args.project, key, 7)
    rows_30 = query_posthog(host, args.project, key, 30)
    rows_all = query_posthog(host, args.project, key, 365)
    payload = build_payload(rows_7, rows_30, rows_all)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(f"Wrote {args.out}: views={payload['views']}, regions={len(payload['regions'])}, places={len(payload['places'])}")


if __name__ == "__main__":
    main()
