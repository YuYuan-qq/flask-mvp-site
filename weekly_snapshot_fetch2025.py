import requests
import sqlite3
import pandas as pd
import time
from datetime import datetime

CONDITION_URL = "https://pocketapi.48.cn/scan/api/scan/v2/get/condition"
MVP_URL = "https://pocketapi.48.cn/scan/api/scan/v1/query/mvp"

HEADERS = {
    "Content-Type": "application/json;charset=UTF-8",
    "User-Agent": "Mozilla/5.0",
    "Referer": "http://mvp.ckg48.com/2025/#/home"
}

DB_NAME = "mvp_scores.db"

def init_db(conn):
    # 快照表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS snapshots (
            snapshot_id TEXT PRIMARY KEY,
            created_at TEXT,
            year TEXT,
            note TEXT
        )
    """)
    # 分数表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            snapshot_id TEXT,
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
            tenYearEpScore REAL,
            PRIMARY KEY (snapshot_id, memberId)
        )
    """)
    # 索引（加速按队伍/成员查询）
    conn.execute("CREATE INDEX IF NOT EXISTS idx_scores_team ON scores(snapshot_id, teamName)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_scores_member ON scores(snapshot_id, memberId)")
    conn.commit()

def get_all_members(year=2025):
    resp = requests.post(CONDITION_URL, headers=HEADERS, json={"year": year}, timeout=15)
    resp.raise_for_status()
    data = resp.json()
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
    payload = {"year": str(year), "teamId": str(teamId), "userId": str(memberId)}
    resp = requests.post(MVP_URL, headers=HEADERS, json=payload, timeout=15)
    resp.raise_for_status()
    return resp.json()["content"]

def main():
    year = 2025

    # ✅ snapshot_id 就用日期（你也可以改成 2025W01 等）
    snapshot_id = datetime.now().strftime("2026-01-01")  # 获取当前的日期和时间作为快照ID
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    members = get_all_members(year)
    print(f"✅ 获取全员数量：{len(members)}")

    rows = []
    for i, m in enumerate(members, 1):
        print(f"[{i}/{len(members)}] {m['teamName']} - {m['memberName']}")
        try:
            c = query_score(m["year"], m["teamId"], m["memberId"])
            rows.append({
                "snapshot_id": snapshot_id,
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

        time.sleep(0.2)

    df = pd.DataFrame(rows)

    conn = sqlite3.connect(DB_NAME)
    init_db(conn)

    # ✅ 写入快照表（如果重复 snapshot_id，就更新）
    conn.execute("""
        INSERT OR REPLACE INTO snapshots(snapshot_id, created_at, year, note)
        VALUES (?, ?, ?, ?)
    """, (snapshot_id, created_at, str(year), "自动抓取快照"))
    conn.commit()

    # ✅ 关键：删除同 snapshot_id 的旧数据
    conn.execute("DELETE FROM scores WHERE snapshot_id=?", (snapshot_id,))
    conn.commit()

    # ✅ 检查 DataFrame 内部是否有重复 (snapshot_id, memberId)
    dup = df.duplicated(subset=["snapshot_id", "memberId"]).sum()
    print("DataFrame 内部重复数量：", dup)

    if dup > 0:
        print("⚠️ 发现重复数据，开始去重...")
        df = df.drop_duplicates(subset=["snapshot_id", "memberId"], keep="last")
        print("去重后行数：", len(df))

    # ✅ 再插入最新数据
    df.to_sql("scores", conn, if_exists="append", index=False)
    conn.close()

    print(f"\n✅ 快照保存完成：snapshot_id={snapshot_id}，写入 {len(df)} 条")
    print(f"✅ 数据库文件：{DB_NAME}")

if __name__ == "__main__":
    main()
