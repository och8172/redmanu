from __future__ import annotations

from datetime import date, datetime
from html import escape
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from football_api import FootballAPIError, clear_api_cache, get_dashboard_data

KST = ZoneInfo("Asia/Seoul")

st.set_page_config(
    page_title="맨유 팬 대시보드",
    page_icon="🔴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------
# 한글 이름/표시
# ---------------------------------------------------------
TEAM_KO = {
    "MUN": "맨체스터 유나이티드",
    "MCI": "맨체스터 시티",
    "ARS": "아스널",
    "LIV": "리버풀",
    "CHE": "첼시",
    "TOT": "토트넘",
    "NEW": "뉴캐슬",
    "AVL": "애스턴 빌라",
    "BHA": "브라이턴",
    "WHU": "웨스트햄",
    "WOL": "울버햄프턴",
    "EVE": "에버턴",
    "FUL": "풀럼",
    "CRY": "크리스털 팰리스",
    "BRE": "브렌트퍼드",
    "BOU": "본머스",
    "NFO": "노팅엄 포리스트",
    "LEE": "리즈 유나이티드",
    "BUR": "번리",
    "SUN": "선덜랜드",
    "LEI": "레스터 시티",
    "SOU": "사우샘프턴",
    "IPS": "입스위치",
    "SHU": "셰필드 유나이티드",
    "NOR": "노리치 시티",
    "WBA": "웨스트브로미치",
    "MID": "미들즈브러",
    "COV": "코번트리",
    "LUT": "루턴 타운",
    "WAT": "왓퍼드",
}

COMP_KO = {
    "Premier League": "프리미어리그",
    "FA Cup": "FA컵",
    "EFL Cup": "카라바오컵",
    "League Cup": "카라바오컵",
    "UEFA Europa League": "유로파리그",
    "UEFA Champions League": "챔피언스리그",
    "UEFA Conference League": "컨퍼런스리그",
    "Community Shield": "커뮤니티 실드",
}

STATUS_KO = {
    "SCHEDULED": "예정",
    "TIMED": "예정",
    "IN_PLAY": "진행 중",
    "PAUSED": "하프타임",
    "EXTRA_TIME": "연장전",
    "PENALTY_SHOOTOUT": "승부차기",
    "FINISHED": "종료",
    "POSTPONED": "연기",
    "SUSPENDED": "중단",
    "CANCELLED": "취소",
    "AWARDED": "몰수",
}

POSITION_KO = {
    "Goalkeeper": "골키퍼",
    "Defence": "수비수",
    "Defender": "수비수",
    "Centre-Back": "센터백",
    "Left-Back": "왼쪽 수비수",
    "Right-Back": "오른쪽 수비수",
    "Midfield": "미드필더",
    "Midfielder": "미드필더",
    "Central Midfield": "중앙 미드필더",
    "Defensive Midfield": "수비형 미드필더",
    "Attacking Midfield": "공격형 미드필더",
    "Offence": "공격수",
    "Attacker": "공격수",
    "Centre-Forward": "중앙 공격수",
    "Left Winger": "왼쪽 윙어",
    "Right Winger": "오른쪽 윙어",
}


def team_ko(team: dict | None) -> str:
    team = team or {}
    tla = team.get("tla")
    if tla and tla in TEAM_KO:
        return TEAM_KO[tla]
    return team.get("shortName") or team.get("name") or "-"


def ko_competition(name: str | None) -> str:
    if not name:
        return "기타 대회"
    return COMP_KO.get(name, name)


def fmt_kst(utc_text: str | None, compact: bool = False) -> str:
    if not utc_text:
        return "시간 미정"
    try:
        dt = datetime.fromisoformat(utc_text.replace("Z", "+00:00")).astimezone(KST)
        weekdays = ["월", "화", "수", "목", "금", "토", "일"]
        if compact:
            return f"{dt:%m.%d}({weekdays[dt.weekday()]}) {dt:%H:%M}"
        return f"{dt:%Y.%m.%d} ({weekdays[dt.weekday()]}) {dt:%H:%M}"
    except Exception:
        return utc_text


def score_values(match: dict):
    score = match.get("score", {}).get("fullTime", {})
    return score.get("home"), score.get("away")


def score_text(match: dict) -> str:
    home, away = score_values(match)
    if home is None or away is None:
        return "-"
    return f"{home} : {away}"


def united_result(match: dict, team_id: int) -> str:
    if match.get("status") != "FINISHED":
        return "-"
    hg, ag = score_values(match)
    if hg is None or ag is None:
        return "-"
    if hg == ag:
        return "무"
    home_id = match.get("homeTeam", {}).get("id")
    won = (home_id == team_id and hg > ag) or (home_id != team_id and ag > hg)
    return "승" if won else "패"


def result_badge(result: str) -> str:
    cls = {"승": "win", "무": "draw", "패": "loss"}.get(result, "none")
    return f'<span class="result-badge {cls}">{escape(result)}</span>'


def total_table(payload: dict) -> list[dict]:
    for standing in payload.get("standings", []):
        if standing.get("type") == "TOTAL":
            return standing.get("table", [])
    standings = payload.get("standings", [])
    return standings[0].get("table", []) if standings else []


def season_stats(matches: list[dict], team_id: int):
    finished = [m for m in matches if m.get("status") == "FINISHED"]
    w = d = l = 0
    for m in finished:
        r = united_result(m, team_id)
        if r == "승":
            w += 1
        elif r == "무":
            d += 1
        elif r == "패":
            l += 1
    played = w + d + l
    rate = round((w / played) * 100, 1) if played else 0.0
    return played, w, d, l, rate


def next_match(matches: list[dict]) -> dict | None:
    allowed = {"SCHEDULED", "TIMED", "POSTPONED"}
    items = [m for m in matches if m.get("status") in allowed]
    items.sort(key=lambda m: m.get("utcDate", ""))
    return items[0] if items else None


def recent_finished(matches: list[dict], n: int = 5) -> list[dict]:
    items = [m for m in matches if m.get("status") == "FINISHED"]
    items.sort(key=lambda m: m.get("utcDate", ""), reverse=True)
    return items[:n]


def opponent_for(match: dict, team_id: int) -> dict:
    home = match.get("homeTeam", {})
    away = match.get("awayTeam", {})
    return away if home.get("id") == team_id else home


def h2h_matches(history: list[dict], team_id: int, opponent_id: int) -> list[dict]:
    result = []
    for m in history:
        ids = {
            m.get("homeTeam", {}).get("id"),
            m.get("awayTeam", {}).get("id"),
        }
        if team_id in ids and opponent_id in ids and m.get("status") == "FINISHED":
            result.append(m)
    result.sort(key=lambda m: m.get("utcDate", ""), reverse=True)
    return result


def h2h_stats(matches: list[dict], team_id: int) -> dict:
    w = d = l = gf = ga = 0
    for m in matches:
        hg, ag = score_values(m)
        if hg is None or ag is None:
            continue
        if m.get("homeTeam", {}).get("id") == team_id:
            muf, opp = hg, ag
        else:
            muf, opp = ag, hg
        gf += muf
        ga += opp
        if muf > opp:
            w += 1
        elif muf == opp:
            d += 1
        else:
            l += 1
    played = w + d + l
    return {
        "경기": played,
        "승": w,
        "무": d,
        "패": l,
        "득점": gf,
        "실점": ga,
        "승률": round(w / played * 100, 1) if played else 0.0,
    }


def age_from_birth(birth: str | None) -> str:
    if not birth:
        return "-"
    try:
        born = date.fromisoformat(birth)
        today = date.today()
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        return str(age)
    except Exception:
        return "-"


# ---------------------------------------------------------
# CSS - 밝은 카드형 UI
# ---------------------------------------------------------
st.markdown(
    """
    <style>
    :root {
        --red: #DA291C;
        --red2: #F04438;
        --soft-red: #FFF0EF;
        --bg: #F7F8FC;
        --card: #FFFFFF;
        --text: #172033;
        --muted: #6D7482;
        --line: #E8EAF0;
        --green: #19A463;
        --green-bg: #EAF8F1;
        --yellow: #C98400;
        --yellow-bg: #FFF6DB;
        --loss: #D64545;
        --loss-bg: #FDECEC;
    }

    .stApp {
        background:
            radial-gradient(circle at 85% 0%, rgba(218,41,28,.10), transparent 28rem),
            linear-gradient(180deg, #FBFCFF 0%, #F6F7FB 48%, #F8F9FC 100%);
        color: var(--text);
    }

    .block-container {
        max-width: 1320px;
        padding-top: 1.1rem;
        padding-bottom: 3.5rem;
    }

    section[data-testid="stSidebar"] {
        background: rgba(255,255,255,.98);
        border-right: 1px solid var(--line);
    }

    .hero {
        background: linear-gradient(135deg, #FFFFFF 0%, #FFF4F2 100%);
        border: 1px solid #F1DAD7;
        border-radius: 28px;
        padding: 28px 30px;
        box-shadow: 0 14px 44px rgba(34,39,51,.07);
        margin-bottom: 18px;
        overflow: hidden;
        position: relative;
    }

    .hero::after {
        content: "";
        position: absolute;
        width: 230px;
        height: 230px;
        right: -70px;
        top: -95px;
        border-radius: 50%;
        background: rgba(218,41,28,.08);
    }

    .hero-grid {
        display: grid;
        grid-template-columns: 110px 1fr;
        gap: 22px;
        align-items: center;
        position: relative;
        z-index: 1;
    }

    .club-logo {
        width: 92px;
        height: 92px;
        object-fit: contain;
        filter: drop-shadow(0 8px 12px rgba(0,0,0,.09));
    }

    .hero-kicker {
        color: var(--red);
        font-size: .78rem;
        font-weight: 900;
        letter-spacing: .08em;
        margin-bottom: 6px;
    }

    .hero-title {
        color: var(--text);
        font-size: clamp(2rem, 4.5vw, 3.7rem);
        line-height: 1.05;
        font-weight: 950;
        margin: 0;
        letter-spacing: -.04em;
    }

    .hero-sub {
        color: var(--muted);
        margin-top: 9px;
        line-height: 1.65;
    }

    div[data-testid="stMetric"] {
        background: rgba(255,255,255,.98);
        border: 1px solid var(--line);
        border-radius: 18px;
        padding: 15px 16px;
        box-shadow: 0 8px 24px rgba(35,42,56,.045);
    }

    div[data-testid="stMetricLabel"] {
        color: var(--muted);
        font-weight: 750;
    }

    div[data-testid="stMetricValue"] {
        color: var(--text);
        font-weight: 900;
    }

    .next-card {
        background: linear-gradient(135deg, #FFFFFF 0%, #FFF3F1 100%);
        border: 1px solid #F0D5D1;
        border-radius: 24px;
        padding: 26px;
        min-height: 235px;
        box-shadow: 0 10px 30px rgba(34,39,51,.055);
    }

    .label {
        color: var(--muted);
        font-size: .78rem;
        font-weight: 800;
    }

    .comp-pill {
        display: inline-block;
        margin-top: 9px;
        padding: 6px 11px;
        border-radius: 999px;
        background: var(--soft-red);
        color: var(--red);
        font-size: .76rem;
        font-weight: 850;
    }

    .match-logos {
        display: grid;
        grid-template-columns: 1fr 46px 1fr;
        align-items: center;
        gap: 9px;
        margin: 20px 0 15px;
        text-align: center;
    }

    .team-logo-sm {
        width: 52px;
        height: 52px;
        object-fit: contain;
        display: block;
        margin: 0 auto 8px;
    }

    .team-name {
        color: var(--text);
        font-weight: 900;
        line-height: 1.25;
    }

    .vs {
        color: var(--red);
        font-weight: 950;
        font-size: .9rem;
    }

    .match-time {
        text-align: center;
        color: var(--muted);
        font-weight: 650;
    }

    .recent-card {
        background: #FFFFFF;
        border: 1px solid var(--line);
        border-radius: 17px;
        padding: 13px 15px;
        margin-bottom: 9px;
        box-shadow: 0 5px 16px rgba(34,39,51,.035);
    }

    .recent-top {
        display: flex;
        justify-content: space-between;
        gap: 10px;
        color: var(--muted);
        font-size: .76rem;
        margin-bottom: 7px;
    }

    .recent-main {
        display: grid;
        grid-template-columns: 1fr auto 1fr auto;
        gap: 10px;
        align-items: center;
        color: var(--text);
        font-weight: 800;
    }

    .recent-main .away {
        text-align: right;
    }

    .score {
        padding: 4px 8px;
        border-radius: 9px;
        background: #F4F5F8;
        font-weight: 950;
        white-space: nowrap;
    }

    .result-badge {
        display: inline-block;
        min-width: 28px;
        text-align: center;
        padding: 4px 8px;
        border-radius: 999px;
        font-size: .74rem;
        font-weight: 950;
    }

    .result-badge.win { color: var(--green); background: var(--green-bg); }
    .result-badge.draw { color: var(--yellow); background: var(--yellow-bg); }
    .result-badge.loss { color: var(--loss); background: var(--loss-bg); }
    .result-badge.none { color: var(--muted); background: #F3F4F6; }

    .form-strip {
        display: flex;
        gap: 7px;
        align-items: center;
        flex-wrap: wrap;
        margin: 6px 0 16px;
    }

    .section-head {
        margin-top: 7px;
        margin-bottom: 13px;
    }

    .section-title {
        color: var(--text);
        font-size: 1.28rem;
        font-weight: 950;
        margin: 0;
    }

    .section-desc {
        color: var(--muted);
        font-size: .88rem;
        margin-top: 3px;
    }

    .h2h-card {
        background: #FFFFFF;
        border: 1px solid var(--line);
        border-radius: 20px;
        padding: 18px;
        text-align: center;
        box-shadow: 0 8px 24px rgba(35,42,56,.04);
    }

    .h2h-big {
        font-size: 1.7rem;
        font-weight: 950;
        color: var(--text);
        margin-top: 3px;
    }

    .h2h-label {
        color: var(--muted);
        font-size: .78rem;
        font-weight: 750;
    }

    .notice {
        color: var(--muted);
        font-size: .78rem;
        line-height: 1.55;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid var(--line);
        border-radius: 16px;
        overflow: hidden;
    }

    button[data-baseweb="tab"] {
        font-weight: 800;
    }

    .footer {
        color: #858B98;
        font-size: .78rem;
        margin-top: 30px;
        text-align: center;
    }

    @media (max-width: 760px) {
        .block-container { padding-left: 1rem; padding-right: 1rem; }
        .hero { padding: 21px 18px; border-radius: 22px; }
        .hero-grid { grid-template-columns: 70px 1fr; gap: 13px; }
        .club-logo { width: 64px; height: 64px; }
        .hero-title { font-size: 2rem; }
        .hero-sub { font-size: .86rem; }
        .next-card { padding: 18px; min-height: 0; }
        .match-logos { grid-template-columns: 1fr 34px 1fr; }
        .team-logo-sm { width: 42px; height: 42px; }
        .team-name { font-size: .88rem; }
        .recent-main { grid-template-columns: 1fr auto 1fr auto; font-size: .8rem; gap: 6px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_key_exists() -> bool:
    try:
        return bool(st.secrets.get("FOOTBALL_DATA_API_KEY"))
    except Exception:
        return False


def render_recent_cards(matches: list[dict], team_id: int):
    if not matches:
        st.info("최근 종료 경기 데이터가 없습니다.")
        return
    for m in matches:
        home = team_ko(m.get("homeTeam"))
        away = team_ko(m.get("awayTeam"))
        result = united_result(m, team_id)
        st.markdown(
            f"""
            <div class="recent-card">
              <div class="recent-top">
                <span>{escape(ko_competition(m.get("competition", {}).get("name")))}</span>
                <span>{escape(fmt_kst(m.get("utcDate"), compact=True))}</span>
              </div>
              <div class="recent-main">
                <span>{escape(home)}</span>
                <span class="score">{escape(score_text(m))}</span>
                <span class="away">{escape(away)}</span>
                {result_badge(result)}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_next(m: dict | None):
    if not m:
        st.info("현재 API에서 확인되는 다음 경기가 없습니다.")
        return
    home = m.get("homeTeam", {})
    away = m.get("awayTeam", {})
    hcrest = home.get("crest") or ""
    acrest = away.get("crest") or ""
    st.markdown(
        f"""
        <div class="next-card">
          <div class="label">다음 경기</div>
          <span class="comp-pill">{escape(ko_competition(m.get("competition", {}).get("name")))}</span>
          <div class="match-logos">
            <div>
              <img class="team-logo-sm" src="{escape(hcrest)}">
              <div class="team-name">{escape(team_ko(home))}</div>
            </div>
            <div class="vs">VS</div>
            <div>
              <img class="team-logo-sm" src="{escape(acrest)}">
              <div class="team-name">{escape(team_ko(away))}</div>
            </div>
          </div>
          <div class="match-time">{escape(fmt_kst(m.get("utcDate")))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def standings_df(table: list[dict], team_id: int) -> pd.DataFrame:
    rows = []
    for row in table:
        team = row.get("team", {})
        rows.append({
            "로고": team.get("crest"),
            "순위": row.get("position"),
            "팀": ("🔴 " if team.get("id") == team_id else "") + team_ko(team),
            "경기": row.get("playedGames"),
            "승": row.get("won"),
            "무": row.get("draw"),
            "패": row.get("lost"),
            "득점": row.get("goalsFor"),
            "실점": row.get("goalsAgainst"),
            "득실차": row.get("goalDifference"),
            "승점": row.get("points"),
        })
    return pd.DataFrame(rows)


def render_squad(team_detail: dict):
    squad = team_detail.get("squad", [])
    if not squad:
        st.info("선수단 데이터가 제공되지 않았습니다.")
        return
    rows = []
    for p in squad:
        rows.append({
            "등번호": p.get("shirtNumber") if p.get("shirtNumber") is not None else "-",
            "선수": p.get("name") or "-",
            "포지션": POSITION_KO.get(p.get("position"), p.get("position") or "-"),
            "나이": age_from_birth(p.get("dateOfBirth")),
            "국적": p.get("nationality") or "-",
        })
    df = pd.DataFrame(rows)
    # 숫자 등번호 우선
    df["_sort"] = pd.to_numeric(df["등번호"], errors="coerce").fillna(999)
    df = df.sort_values(["_sort", "선수"]).drop(columns="_sort")
    st.dataframe(df, hide_index=True, use_container_width=True)


def scorers_tables(payload: dict, team_id: int):
    items = payload.get("scorers", [])
    if not items:
        st.info("현재 득점/도움 순위 데이터가 없습니다.")
        if payload.get("error"):
            st.caption(payload["error"])
        return

    rows = []
    for x in items:
        team = x.get("team", {})
        rows.append({
            "선수": x.get("player", {}).get("name") or "-",
            "팀": ("🔴 " if team.get("id") == team_id else "") + team_ko(team),
            "득점": x.get("goals") or 0,
            "도움": x.get("assists") or 0,
            "PK 득점": x.get("penalties") or 0,
        })

    df = pd.DataFrame(rows)
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("#### ⚽ 프리미어리그 득점 순위")
        g = df.sort_values(["득점", "도움"], ascending=[False, False]).head(10).reset_index(drop=True)
        g.insert(0, "순위", range(1, len(g) + 1))
        st.dataframe(g[["순위", "선수", "팀", "득점"]], hide_index=True, use_container_width=True)
    with right:
        st.markdown("#### 🎯 프리미어리그 도움 순위")
        a = df.sort_values(["도움", "득점"], ascending=[False, False]).head(10).reset_index(drop=True)
        a.insert(0, "순위", range(1, len(a) + 1))
        st.dataframe(a[["순위", "선수", "팀", "도움"]], hide_index=True, use_container_width=True)

    united = df[df["팀"].str.startswith("🔴")]
    if not united.empty:
        st.markdown("#### 🔴 맨유 선수 공격포인트")
        united = united.sort_values(["득점", "도움"], ascending=[False, False])
        st.dataframe(united, hide_index=True, use_container_width=True)


# ---------------------------------------------------------
# 사이드바
# ---------------------------------------------------------
with st.sidebar:
    st.title("🔴 맨유 팬사이트")
    st.caption("경기 · 순위 · 선수 · 상대전적")
    st.divider()
    st.markdown("### 데이터 자동 갱신")
    st.write("화면은 5분마다 자동 확인됩니다.")
    if st.button("🔄 지금 새로고침", use_container_width=True):
        clear_api_cache()
        st.rerun()
    st.divider()
    st.markdown("### API 상태")
    if api_key_exists():
        st.success("API 키 연결 완료")
    else:
        st.error("API 키가 없습니다")
    st.caption("football-data.org API v4")


@st.fragment(run_every="5m")
def live_dashboard():
    try:
        data = get_dashboard_data()
    except FootballAPIError as e:
        st.error(f"축구 API 연결 오류: {e}")
        return
    except Exception as e:
        st.error(f"예상하지 못한 오류가 발생했습니다: {e}")
        return

    team_id = data["team_id"]
    team = data["team"]
    team_detail = data["team_detail"]
    matches = data["matches"].get("matches", [])
    history = data["history"].get("matches", [])
    table = total_table(data["standings"])
    pl_teams = data["pl_teams"]
    crest = team_detail.get("crest") or team.get("crest") or ""

    # HERO
    st.markdown(
        f"""
        <div class="hero">
          <div class="hero-grid">
            <img class="club-logo" src="{escape(crest)}">
            <div>
              <div class="hero-kicker">🔴 RED DEVILS</div>
              <h1 class="hero-title">맨체스터 유나이티드</h1>
              <div class="hero-sub">
                경기 일정 · 최근 결과 · 리그 순위 · 선수단 · 득점/도움 · 모든 프리미어리그 팀 상대전적
              </div>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    played, wins, draws, losses, win_rate = season_stats(matches, team_id)
    league_row = next(
        (r for r in table if r.get("team", {}).get("id") == team_id),
        None,
    )
    rank = league_row.get("position") if league_row else "-"
    points = league_row.get("points") if league_row else "-"

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("현재 리그 순위", f"{rank}위" if rank != "-" else "-")
    c2.metric("리그 승점", points)
    c3.metric("전체 경기", played)
    c4.metric("승 · 무 · 패", f"{wins} · {draws} · {losses}")
    c5.metric("승률", f"{win_rate:.1f}%")

    recent5 = recent_finished(matches, 5)
    st.markdown('<div class="form-strip"><span class="label">최근 5경기</span>', unsafe_allow_html=True)
    form_html = '<div class="form-strip"><span class="label">최근 5경기 전적</span>'
    for m in reversed(recent5):
        form_html += result_badge(united_result(m, team_id))
    form_html += "</div>"
    st.markdown(form_html, unsafe_allow_html=True)

    tabs = st.tabs([
        "🏠 홈",
        "📅 경기 일정",
        "🏆 승점표",
        "👥 선수단",
        "⚽ 득점·도움",
        "🔥 상대전적",
        "ℹ️ 정보",
    ])

    # HOME
    with tabs[0]:
        left, right = st.columns([.9, 1.1], gap="large")
        with left:
            st.markdown(
                '<div class="section-head"><div class="section-title">다음 경기</div>'
                '<div class="section-desc">가장 가까운 공식 경기 일정입니다.</div></div>',
                unsafe_allow_html=True,
            )
            render_next(next_match(matches))

        with right:
            st.markdown(
                '<div class="section-head"><div class="section-title">최근 5경기 결과</div>'
                '<div class="section-desc">맨유의 가장 최근 종료 경기입니다.</div></div>',
                unsafe_allow_html=True,
            )
            render_recent_cards(recent5, team_id)

        st.markdown("### 대회별 시즌 성적")
        comp_rows = []
        competitions = sorted(
            {ko_competition(m.get("competition", {}).get("name")) for m in matches}
        )
        for comp in competitions:
            subset = [
                m for m in matches
                if ko_competition(m.get("competition", {}).get("name")) == comp
            ]
            p, w, d, l, wr = season_stats(subset, team_id)
            if p:
                comp_rows.append({
                    "대회": comp,
                    "경기": p,
                    "승": w,
                    "무": d,
                    "패": l,
                    "승률": f"{wr:.1f}%",
                })
        if comp_rows:
            st.dataframe(pd.DataFrame(comp_rows), hide_index=True, use_container_width=True)
        else:
            st.info("종료된 경기가 생기면 자동으로 계산됩니다.")

    # FIXTURES
    with tabs[1]:
        st.markdown("### 경기 일정 및 결과")
        rows = []
        for m in matches:
            rows.append({
                "일시": fmt_kst(m.get("utcDate")),
                "대회": ko_competition(m.get("competition", {}).get("name")),
                "홈팀": team_ko(m.get("homeTeam")),
                "스코어": score_text(m),
                "원정팀": team_ko(m.get("awayTeam")),
                "상태": STATUS_KO.get(m.get("status"), m.get("status") or "-"),
                "맨유 결과": united_result(m, team_id),
                "_utc": m.get("utcDate", ""),
                "_status": m.get("status", ""),
            })
        df = pd.DataFrame(rows)
        if df.empty:
            st.info("표시할 경기 데이터가 없습니다.")
        else:
            col_a, col_b = st.columns([1, 1])
            comps = ["전체"] + sorted(df["대회"].dropna().unique().tolist())
            selected_comp = col_a.selectbox("대회", comps)
            selected_status = col_b.selectbox(
                "경기 상태",
                ["전체", "예정 경기", "종료 경기"],
            )
            shown = df.copy()
            if selected_comp != "전체":
                shown = shown[shown["대회"] == selected_comp]
            if selected_status == "예정 경기":
                shown = shown[shown["_status"].isin(["SCHEDULED", "TIMED", "POSTPONED"])]
            elif selected_status == "종료 경기":
                shown = shown[shown["_status"] == "FINISHED"]
            shown = shown.sort_values("_utc")
            st.dataframe(
                shown[["일시", "대회", "홈팀", "스코어", "원정팀", "상태", "맨유 결과"]],
                hide_index=True,
                use_container_width=True,
            )

    # TABLE
    with tabs[2]:
        st.markdown("### 프리미어리그 승점표")
        if table:
            sdf = standings_df(table, team_id)
            st.dataframe(
                sdf,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "로고": st.column_config.ImageColumn(""),
                },
            )
        else:
            st.info("순위 데이터가 없습니다.")

    # SQUAD
    with tabs[3]:
        col1, col2, col3 = st.columns(3)
        col1.metric("홈구장", team_detail.get("venue") or "-")
        col2.metric("창단", team_detail.get("founded") or "-")
        coach = team_detail.get("coach") or {}
        col3.metric("감독", coach.get("name") or "-")
        st.markdown("### 현재 선수단")
        render_squad(team_detail)

    # SCORERS
    with tabs[4]:
        st.markdown("### 득점 및 도움 순위")
        st.caption("현재 프리미어리그 시즌 기준입니다.")
        scorers_tables(data["scorers"], team_id)

    # H2H
    with tabs[5]:
        st.markdown("### 모든 프리미어리그 팀과의 맨유 상대전적")
        st.caption(
            "football-data.org가 현재 계정에 제공한 맨유의 최근 최대 500경기 범위에서 계산합니다. "
            "따라서 공식 역대 통산 전적과는 범위가 다를 수 있습니다."
        )

        opponents = [t for t in pl_teams if t.get("id") != team_id]
        opponents.sort(key=lambda t: team_ko(t))

        summary_rows = []
        for opp in opponents:
            ms = h2h_matches(history, team_id, opp["id"])
            s = h2h_stats(ms, team_id)
            recent = ms[:5]
            form = " ".join(united_result(m, team_id) for m in reversed(recent)) if recent else "-"
            summary_rows.append({
                "로고": opp.get("crest"),
                "상대 팀": team_ko(opp),
                "경기": s["경기"],
                "승": s["승"],
                "무": s["무"],
                "패": s["패"],
                "득점": s["득점"],
                "실점": s["실점"],
                "승률": f'{s["승률"]:.1f}%',
                "최근 5번": form,
            })

        if summary_rows:
            st.dataframe(
                pd.DataFrame(summary_rows),
                hide_index=True,
                use_container_width=True,
                column_config={
                    "로고": st.column_config.ImageColumn(""),
                },
            )
        else:
            st.info("상대전적을 계산할 경기 기록이 없습니다.")

        st.divider()
        st.markdown("### 팀별 상세 상대전적")

        if opponents:
            labels = {team_ko(t): t for t in opponents}
            selected_name = st.selectbox("상대 팀을 선택하세요", list(labels.keys()))
            selected = labels[selected_name]
            selected_matches = h2h_matches(history, team_id, selected["id"])
            s = h2h_stats(selected_matches, team_id)

            a, b, c, d, e = st.columns(5)
            a.metric("맞대결", s["경기"])
            b.metric("맨유 승", s["승"])
            c.metric("무승부", s["무"])
            d.metric("맨유 패", s["패"])
            e.metric("승률", f'{s["승률"]:.1f}%')

            st.markdown(f"#### 🔴 맨유 vs {selected_name} · 최근 5번 맞대결")
            render_recent_cards(selected_matches[:5], team_id)

            if not selected_matches:
                st.info("현재 API가 제공한 기록 범위에서는 맞대결 기록을 찾지 못했습니다.")

        if data["history"].get("error"):
            st.warning("과거 경기 일부를 불러오지 못했습니다: " + data["history"]["error"])

    # INFO
    with tabs[6]:
        season = data["competition"].get("currentSeason", {})
        st.markdown("### 사이트 정보")
        st.json({
            "팀": team_detail.get("name"),
            "팀 ID": team_id,
            "홈구장": team_detail.get("venue"),
            "현재 시즌 시작": season.get("startDate"),
            "현재 시즌 종료": season.get("endDate"),
            "현재 시즌 경기 데이터": len(matches),
            "상대전적 계산용 과거 경기": len(history),
            "자동 화면 갱신": "5분",
            "API 캐시": "기본 5분 / 상대전적 30분",
        })
        st.markdown(
            '<div class="notice">상대전적은 API가 현재 계정에 허용한 데이터와 최대 500경기 제한을 기반으로 계산합니다. '
            '선수단·득점·도움 역시 API의 현재 제공 범위에 따라 일부 값이 비어 있을 수 있습니다.</div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        f'<div class="footer">마지막 확인: {datetime.now(KST):%Y.%m.%d %H:%M:%S} KST · '
        '개인 비공식 맨체스터 유나이티드 팬 대시보드</div>',
        unsafe_allow_html=True,
    )


live_dashboard()
