import requests
import sqlite3
import pandas as pd
import time
from datetime import datetime
# 生成score
CONDITION_URL = "https://pocketapi.48.cn/scan/api/scan/v2/get/condition"
MVP_URL = "https://pocketapi.48.cn/scan/api/scan/v1/query/mvp"

HEADERS = {
    "Content-Type": "application/json;charset=UTF-8",
    "User-Agent": "Mozilla/5.0",
    # ✅ 2026 也可以改成 2025/2026，主要是 Referer
    "Referer": "http://mvp.ckg48.com/2026/#/home"
}

def get_all_members(year=2026):
    """获取全部队伍及成员名单（全员）"""
    resp = requests.post(CONDITION_URL, headers=HEADERS, json={"year": year}, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    if not data.get("success"):
        raise RuntimeError("成员列表接口返回失败：" + str(data))

    teams = data["content"]["teamMemberData"]

    members = []
    for team in teams:
        team_name = team["teamName"]
        team_id = team["teamId"]

        for m in team["starInfos"]:
            members.append({
                "year": str(year),
                "teamName": team_name,
                "teamId": str(team_id),
                "memberName": m["memberName"],
                "memberId": str(m["memberId"]),
                "memberAbbr": m.get("memberAbbr", "")
            })

    return members


def query_score(year, teamId, memberId):
    """查询单个成员积分"""
    payload = {"year": str(year), "teamId": str(teamId), "userId": str(memberId)}
    resp = requests.post(MVP_URL, headers=HEADERS, json=payload, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    if not data.get("success"):
        raise RuntimeError("积分接口返回失败：" + str(data))

    return data["content"]


def init_db(conn):
    """初始化表结构（如果不存在则创建）"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            week_date TEXT,
            year TEXT,
            teamName TEXT,
            teamId TEXT,
            memberName TEXT,
            memberId TEXT,
            memberAbbr TEXT,
            totalScore REAL,
            openLiveTicketScore REAL,
            pocketVipScore REAL,
            openLiveScore REAL,
            tenYearEpScore REAL
        )
    """)
    conn.commit()


def main():
    year = 2026
    week_date = datetime.now().strftime("%Y-%m-%d")  # 本次数据版本日期
    db_name = "mvp_scores.db"

    members = get_all_members(year)
    print(f"✅ 成功获取成员数量：{len(members)}（全员）")

    rows = []

    for i, m in enumerate(members, 1):
        print(f"[{i}/{len(members)}] {m['teamName']} - {m['memberName']}")

        try:
            c = query_score(m["year"], m["teamId"], m["memberId"])
            rows.append({
                "week_date": week_date,
                "year": m["year"],
                "teamName": m["teamName"],
                "teamId": m["teamId"],
                "memberName": m["memberName"],
                "memberId": m["memberId"],
                "memberAbbr": m["memberAbbr"],

                "totalScore": float(c.get("totalScore", 0) or 0),
                "openLiveTicketScore": float(c.get("openLiveTicketScore", 0) or 0),
                "pocketVipScore": float(c.get("pocketVipScore", 0) or 0),
                "openLiveScore": float(c.get("openLiveScore", 0) or 0),
                "tenYearEpScore": float(c.get("tenYearEpScore", 0) or 0),
            })

        except Exception as e:
            print("❌ 查询失败：", e)
            rows.append({
                "week_date": week_date,
                "year": m["year"],
                "teamName": m["teamName"],
                "teamId": m["teamId"],
                "memberName": m["memberName"],
                "memberId": m["memberId"],
                "memberAbbr": m["memberAbbr"],
                "totalScore": None,
                "openLiveTicketScore": None,
                "pocketVipScore": None,
                "openLiveScore": None,
                "tenYearEpScore": None,
            })

        time.sleep(0.2)  # 限速，避免请求过快

    df = pd.DataFrame(rows)

    # ✅ 写入 SQLite
    conn = sqlite3.connect(db_name)
    init_db(conn)

    # 如果你每周只跑一次，不需要去重；如果怕重复执行，可先删掉同 week_date 的记录：
    conn.execute("DELETE FROM scores WHERE week_date=? AND year=?", (week_date, str(year)))
    conn.commit()

    df.to_sql("scores", conn, if_exists="append", index=False)
    conn.close()

    print(f"\n✅ 本周数据已写入数据库：{db_name}")
    print(f"✅ 版本日期 week_date = {week_date}")
    print(f"✅ 写入记录数：{len(df)}")


if __name__ == "__main__":
    main()
