"""普段使いのブラウザで保存したストアパスポートのHTMLから、訪問済み店舗を取り込み、蓄積する。

ストアパスポートのページには、訪問履歴が JavaScript 変数 `Stamp.store_all` として埋め込まれている
(店舗ID・初回/最終訪問日・訪問回数など)。HTMLを解析する必要はなく、この JSON を読むだけでよい。
自動操作のブラウザではログインできないため、ログインは普段のブラウザ(Chrome/Edge)で行い、
ページを保存して渡す方式にしている。ID/パスワードはこのスクリプトでは扱わない。

使い方:
  1. 普段のブラウザで My Starbucks にログインし、ストアパスポートを開く
     https://www.starbucks.co.jp/mystarbucks/mystore/?nid=mp_mp_mystore_txt
  2. Ctrl+S →「ウェブページ、HTMLのみ」で保存する(または F12 → Elements で <html> を右クリック →
     Copy → Copy outerHTML をテキストファイルに貼り付ける)
  3. PowerShell:  python .\\tools\\import_visited.py  保存したファイル.html
結果:
  tools/data/visited.json  … 訪問履歴を蓄積(店舗IDごと。閉店店舗も記録が残る)
  tools/data/visited-import.json … アプリの「取り込み(JSON)」で読み込むファイル({"ids":[...]})
どちらも個人情報なので公開しないこと(tools/data/ は .gitignore 済み)。
"""
import json, re, sys, datetime, pathlib

HERE = pathlib.Path(__file__).parent
DATA = HERE / "data"
OUT = DATA / "visited.json"
APP_OUT = DATA / "visited-import.json"
STORES = HERE.parent / "stores.json"
DATA.mkdir(parents=True, exist_ok=True)


def load_store_all(html):
    m = re.search(r"Stamp\.store_all\s*=\s*(\[.*?\]);\s*\n", html, re.S)
    if not m:
        sys.exit("Stamp.store_all が見つかりません。ログイン後のストアパスポートのページを保存したか確認してください。")
    return json.loads(m.group(1))


def main():
    if len(sys.argv) < 2:
        sys.exit("使い方: python import_visited.py 保存したHTMLファイル")
    html = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
    rows = load_store_all(html)
    print(f"訪問済み店舗: {len(rows)} 件")

    known = {s["id"] for s in json.loads(STORES.read_text(encoding="utf-8"))} if STORES.exists() else set()
    today = datetime.date.today().isoformat()
    old = json.loads(OUT.read_text(encoding="utf-8")).get("stores", {}) if OUT.exists() else {}

    new = 0
    for r in rows:
        sid = str(r["store_id"])
        if sid not in old:
            new += 1
        old[sid] = {
            "name": r.get("name", ""),
            "first_visit": (r.get("first_visit_date") or "")[:10],
            "last_visit": (r.get("last_visit_date") or "")[:10],
            "count": int(r.get("frequency_of_visits") or 0),
            "closed": str(r.get("is_exist")) in ("0", "False", "false", ""),
            "added": old.get(sid, {}).get("added", today),
        }

    OUT.write_text(json.dumps({"updated": today, "stores": old}, ensure_ascii=False, indent=1), encoding="utf-8")

    # アプリ用: stores.json にある店舗IDだけ(閉店店舗は地図に出ないため除外)
    ids = sorted((i for i in old if not known or i in known), key=int)
    APP_OUT.write_text(json.dumps({"ids": ids}, ensure_ascii=False), encoding="utf-8")

    skipped = [(i, v["name"]) for i, v in old.items() if known and i not in known]
    print(f"新規 {new} 件 / 累計 {len(old)} 件 -> {OUT}")
    print(f"アプリ用 {len(ids)} 件 -> {APP_OUT}")
    if skipped:
        print(f"stores.json に無い(閉店など)店舗: {len(skipped)} 件")
        for i, n in skipped:
            print("  ", i, n)


if __name__ == "__main__":
    main()
