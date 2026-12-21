"""スターバックス公式の店舗検索サイトが内部で使っている検索APIから、全店舗の一覧と緯度経度を取得し、
../stores.json に保存する。

使い方 (PowerShell):
    python fetch_stores.py

ブラウザは不要(標準ライブラリのみ)。都道府県ごとに100件ずつ、待機を入れて取得する。個人利用に限ること。
"""
import json, time, pathlib, urllib.parse, urllib.request

OUT = pathlib.Path(__file__).parent.parent / "stores.json"
API = "https://hn8madehag.execute-api.ap-northeast-1.amazonaws.com/prd-2019-08-21/storesearch"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
    "Origin": "https://store.starbucks.co.jp",
    "Referer": "https://store.starbucks.co.jp/",
    "Accept": "application/json",
}
PAGE = 100
WAIT = 0.6  # 秒。サーバー負荷を避ける


def query(pref_code, start):
    params = {
        "size": PAGE,
        "q.parser": "structured",
        "q": f"(and ver:10000 record_type:1 pref_code:{pref_code})",
        "fq": "(and data_type:'prd')",
        "sort": "zip_code asc,store_id asc",
        "start": start,
    }
    url = API + "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["hits"]


def to_store(hit):
    f = hit.get("fields", {})
    try:
        # "location" がWGS84(Google/OSM向け)。"location_jp" は日本測地系なので使わない。
        lat, lng = (float(x) for x in f["location"].split(","))
    except (KeyError, ValueError, AttributeError):
        return None
    return {
        "id": str(f.get("store_id") or hit["id"]),
        "name": f.get("name", "").strip(),
        "pref": f.get("address_1", ""),
        "address": f.get("address_5", ""),
        "lat": lat,
        "lng": lng,
        "type": f.get("store_type", ""),
    }


def main():
    stores, expected = {}, 0
    for code in range(1, 48):
        start, found = 0, None
        while found is None or start < found:
            try:
                hits = query(code, start)
            except Exception as e:
                print(f"  エラー pref_code={code} start={start}: {e}")
                break
            found = hits["found"]
            for h in hits["hit"]:
                s = to_store(h)
                if s:
                    stores[s["id"]] = s
            start += PAGE
            time.sleep(WAIT)
        expected += found or 0
        print(f"pref_code={code:>2}: {found} 件  (累計 {len(stores)} 店舗)")

    result = sorted(stores.values(), key=lambda s: (int(s["id"]) if s["id"].isdigit() else 0))
    print(f"\nAPI上の件数 {expected} / 取得 {len(result)} 店舗")

    # 安全装置: 取得が不完全(API不調など)なときは、既存の stores.json を上書きしない
    old_n = len(json.loads(OUT.read_text(encoding="utf-8"))) if OUT.exists() else 0
    if not result or len(result) < expected * 0.98 or (old_n and len(result) < old_n * 0.9):
        raise SystemExit(f"取得結果が不完全なため保存しません(既存 {old_n} 店舗 / 取得 {len(result)} 店舗 / API上 {expected})")
    OUT.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"保存 {len(result)} 店舗 (既存 {old_n}) -> {OUT}")


if __name__ == "__main__":
    main()
