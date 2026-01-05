from flask import Flask, request, jsonify, render_template
import sqlite3
import os

app = Flask(__name__)
DB_NAME = "mvp_scores.db"

@app.route("/")
def index():
    return render_template("index.html")

def get_conn():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    return conn

@app.route("/api/snapshots")
def api_snapshots():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT snapshot_id FROM snapshots ORDER BY snapshot_id DESC")
    data = [r[0] for r in cur.fetchall()]
    conn.close()
    return jsonify({"success": True, "snapshots": data})

@app.route("/api/condition_cached")
def api_condition_cached():
    snapshot_id = request.args.get("snapshot_id")
    if not snapshot_id:
        return jsonify({"success": False, "message": "缺少 snapshot_id"}), 400

    conn = get_conn()
    cur = conn.cursor()

    # 获取队伍列表
    cur.execute("""
        SELECT DISTINCT teamName, teamId
        FROM scores
        WHERE snapshot_id=?
        ORDER BY teamName
    """, (snapshot_id,))
    teams = cur.fetchall()

    team_member_data = []
    for teamName, teamId in teams:
        cur.execute("""
            SELECT memberName, memberId
            FROM scores
            WHERE snapshot_id=? AND teamId=?
            ORDER BY memberName
        """, (snapshot_id, teamId))
        members = [{"memberName": r[0], "memberId": r[1]} for r in cur.fetchall()]

        team_member_data.append({
            "teamName": teamName,
            "teamId": teamId,
            "starInfos": members
        })

    conn.close()
    return jsonify({"success": True, "content": {"teamMemberData": team_member_data}})

@app.route("/api/mvp_cached")
def api_mvp_cached():
    snapshot_id = request.args.get("snapshot_id")
    member_id = request.args.get("memberId")

    if not snapshot_id or not member_id:
        return jsonify({"success": False, "message": "缺少 snapshot_id 或 memberId"}), 400

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT memberName, teamName, totalScore, openLiveTicketScore, pocketVipScore, openLiveScore, tenYearEpScore
        FROM scores
        WHERE snapshot_id=? AND memberId=?
    """, (snapshot_id, member_id))

    row = cur.fetchone()
    conn.close()

    if not row:
        return jsonify({"success": False, "message": "未找到历史数据"}), 404

    return jsonify({
        "success": True,
        "content": {
            "snapshot_id": snapshot_id,
            "memberName": row[0],
            "teamName": row[1],
            "totalScore": row[2],
            "openLiveTicketScore": row[3],
            "pocketVipScore": row[4],
            "openLiveScore": row[5],
            "tenYearEpScore": row[6]
        }
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)  # 本地 debug 可以 True