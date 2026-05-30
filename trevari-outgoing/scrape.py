"""
트레바리 '놀러가기' 모임 목록 + 독후감 수 수집 스크립트

흐름:
1. product-public-api (비인증) → 모임 목록 (clubID, order, 날짜, 장소, 책 제목)
2. user-backend-api GraphQL (인증 필요) → 독후감 수

인증:
- 트레바리에 로그인 후 브라우저 콘솔에서 `document.cookie` 실행
- `tr_user_token` 값을 복사해서 TOKEN 변수에 입력
"""

import urllib.request
import json
import re

TOKEN = "여기에_tr_user_token_값_입력"

DATE_PATTERN = re.compile(r"6/(3|4|5|6|7|8|9|10|11)\(")


def fetch_clubs(date_pattern=DATE_PATTERN):
    """product-public-api에서 모임 목록 수집"""
    clubs = []
    page = 1
    while True:
        url = (
            f"https://product-public-api.trevari.co.kr/api/v1/categories/outgoing/products"
            f"?eligible=false&page_no={page}&page_size=200"
        )
        with urllib.request.urlopen(url) as resp:
            data = json.loads(resp.read())

        for item in data["data"]:
            date_str = item["display"]["thumbnailBadges"]["bottomLeft"] or ""
            if not date_pattern.match(date_str):
                continue
            link = item["display"]["link"]
            m = re.search(r"clubID=([^&]+)&order=(\d+)", link)
            if not m:
                continue
            clubs.append({
                "clubID": m.group(1),
                "order": int(m.group(2)),
                "name": item["display"]["title"],
                "book": item["display"]["subTitle"],
                "date": date_str,
                "place": item["display"]["thumbnailBadges"]["topLeft"],
            })

        if not data["paging"]["hasNext"]:
            break
        page += 1

    return clubs


def fetch_review_counts(clubs, chunk_size=20):
    """GraphQL 배치 쿼리로 독후감 수 일괄 조회"""
    counts = {}

    for i in range(0, len(clubs), chunk_size):
        chunk = clubs[i : i + chunk_size]
        parts = [
            f'c{j}: bookreviewsTemp(options: {{ where: {{ clubID: "{c["clubID"]}", order: {c["order"]} }} }}) {{ id }}'
            for j, c in enumerate(chunk)
        ]
        query = "{ " + " ".join(parts) + " }"
        payload = json.dumps({"query": query}).encode()
        req = urllib.request.Request(
            "https://user-backend-api.trevari.co.kr/graphql",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {TOKEN}",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read()).get("data", {})

        for j, c in enumerate(chunk):
            key = f"{c['clubID']}_{c['order']}"
            counts[key] = len(data.get(f"c{j}", []))

        print(f"진행: {i + len(chunk)}/{len(clubs)}")

    return counts


def main():
    print("모임 목록 수집 중...")
    clubs = fetch_clubs()
    print(f"총 {len(clubs)}개 모임")

    print("독후감 수 조회 중...")
    counts = fetch_review_counts(clubs)

    results = []
    for c in clubs:
        key = f"{c['clubID']}_{c['order']}"
        results.append({**c, "review_count": counts.get(key, 0)})

    # 독후감 많은 순 정렬
    results.sort(key=lambda x: (-x["review_count"], x["date"]))

    print("\n=== 독후감 현황 (내림차순) ===")
    for r in results:
        if r["review_count"] > 0:
            print(f"{r['review_count']:2d}개  {r['date']} [{r['place']}] {r['name']}")

    with open("results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("\nresults.json 저장 완료")


if __name__ == "__main__":
    main()
