from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from football_api import (
    FootballAPIError,
    clear_api_cache,
    get_dashboard_data,
)

KST = ZoneInfo("Asia/Seoul")

st.set_page_config(
    page_title="맨체스터 유나이티드 팬 대시보드",
    page_icon="🔴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- CSS ----------
st.markdown(
    """
    <style>
        :root {
            --mu-red: #DA291C;
            --mu-dark: #0B0B0D;
            --card: #17171A;
            --line: #2A2A30;
            --muted: #A7A7AD;
            --gold: #FBE122;
        }

        .stApp {
            background:
                radial-gradient(circle at 92% 4%, rgba(218,41,28,.20), transparent 22rem),
                #0B0B0D;
        }

        .block-container {
            max-width: 1280px;
            padding-top: 1.5rem;
            padding-bottom: 3rem;
        }

        .hero {
            border: 1px solid var(--line);
            border-radius: 24px;
            padding: 28px 32px;
            background:
                linear-gradient(135deg, rgba(218,41,28,.28), rgba(20,20,23,.92));
            margin-bottom: 18px;
        }

        .eyebrow {
            color: #ff6258;
            font-size: .78rem;
            font-weight: 800;
            letter-spacing: .16em;
        }

        .hero h1 {
            margin: .25rem 0 .4rem 0;
            font-size: clamp(2rem, 5vw, 4.1rem);
            line-height: 1;
        }

        .muted { color: var(--muted); }

        .match-card, .panel {
            border: 1px solid var(--line);
            border-radius: 18px;
            padding: 20px;
            background: rgba(23,23,26,.94);
        }

        .match-card {
            min-height: 178px;
        }

        .match-teams {
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 18px;
            font-weight: 800;
            font-size: 1.12rem;
            text-align: center;
            margin: 14px 0;
        }

        .vs {
            color: var(--mu-red);
            font-size: .9rem;
        }

        .competition-pill {
            display: inline-block;
            padding: 5px 10px;
            border-radius: 999px;
            background: rgba(218,41,28,.15);
            color: #ff6c63;
            border: 1px solid rgba(218,41,28,.45);
            font-size: .75rem;
            font-weight: 700;
        }

        div[data-testid="stMetric"] {
            border: 1px solid var(--line);
            border-radius: 16px;
            padding: 16px;
            background: rgba(23,23,26,.92);
        }

        div[data-testid="stMetricLabel"] {
            color: var(--muted);
        }

        div[data-testid="stMetricValue"] {
            font-weight: 850;
        }

        .result-w { color: #55d187; font-weight: 800; }
        .result-d { color: #ffd166; font-weight: 800; }
        .result-l { color: #ff6b6b; font-weight: 800; }

        .status-dot {
            width: 8px;
            height: 8px;
            border-radius: 999px;
            background: #55d187;
            display: inline-block;
            margin-right: 6px;
        }

        .footer-note {
            color: #7d7d84;
            font-size: .78rem;
            margin-top: 24px;
        }

        @media (max-width: 700px) {
            .hero { padding: 22px 20px; }
            .match-teams { font-size: .95rem; gap: 9px; }
        }
    </style>
    """,
    unsafe_allow_html=True,
)

COMP_KO = {
    "Premier League": "프리미어리그",
    "FA Cup": "FA컵",
    "EFL Cup": "카라바오컵",
    "League Cup": "카라바오컵",
    "UEFA Europa League": "UEFA 유로파리그",
    "UEFA Champions League": "UEFA 챔피언스리그",
    "UEFA Conference League": "UEFA 컨퍼런스리그",
    "Community Shield": "커뮤니티 실드",
}

STATUS_KO = {
    "SCHEDULED": "예정",
    "TIMED": "예정",
    "IN_PLAY": "진행 중",
    "PAUSED": "하프타임",
    "FINISHED": "종료",
    "POSTPONED": "연기",
    "SUSPENDED": "중단",
    "CANCELLED": "취소",
}


def ko_competition(name: str | None) -> str:
    if not name:
        return "기타 대회"
    return COMP_KO.get(name, name)


def fmt_kst(utc_text: str | None) -> str:
    if not utc_text:
        return "시간 미정"
    try:
        dt = datetime.fromisoformat(utc_text.replace("Z", "+00:00")).astimezone(KST)
        return dt.strftime("%Y.%m.%d (%a) %H:%M KST").replace(
            "Mon", "월"
        ).replace("Tue", "화").replace("Wed", "수").replace(
            "Thu", "목"
        ).replace("Fri", "금").replace("Sat", "토").replace("Sun", "일")
    except Exception:
        return utc_text


def score_text(match: dict) -> str:
    score = match.get("score", {}).get("fullTime", {})
    home = score.get("home")
    away = score.get("away")
    if home is None or away is None:
        return "-"
    return f"{home} : {away}"


def united_result(match: dict, team_id: int) -> str:
    if match.get("status") != "FINISHED":
        return "-"
    home_id = match.get("homeTeam", {}).get("id")
    away_id = match.get("awayTeam", {}).get("id")
    score = match.get("score", {}).get("fullTime", {})
    hg, ag = score.get("home"), score.get("away")
    if hg is None or ag is None:
        return "-"
    if hg == ag:
        return "무"
    won = (home_id == team_id and hg > ag) or (away_id == team_id and ag > hg)
    return "승" if won else "패"


def normalize_matches(matches: list[dict], team_id: int) -> pd.DataFrame:
    rows = []
    for m in matches:
        rows.append(
            {
                "일시": fmt_kst(m.get("utcDate")),
                "대회": ko_competition(m.get("competition", {}).get("name")),
                "홈": m.get("homeTeam", {}).get("shortName") or m.get("homeTeam", {}).get("name", "-"),
                "스코어": score_text(m),
                "원정": m.get("awayTeam", {}).get("shortName") or m.get("awayTeam", {}).get("name", "-"),
                "상태": STATUS_KO.get(m.get("status"), m.get("status", "-")),
                "맨유 결과": united_result(m, team_id),
                "_utc": m.get("utcDate", ""),
                "_status": m.get("status", ""),
            }
        )
    return pd.DataFrame(rows)


def total_table(standings_payload: dict) -> list[dict]:
    for standing in standings_payload.get("standings", []):
        if standing.get("type") == "TOTAL":
            return standing.get("table", [])
    standings = standings_payload.get("standings", [])
    return standings[0].get("table", []) if standings else []


def next_match(matches: list[dict]) -> dict | None:
    upcoming_status = {"SCHEDULED", "TIMED", "POSTPONED"}
    upcoming = [m for m in matches if m.get("status") in upcoming_status]
    upcoming.sort(key=lambda x: x.get("utcDate", ""))
    return upcoming[0] if upcoming else None


def recent_finished(matches: list[dict], n: int = 5) -> list[dict]:
    finished = [m for m in matches if m.get("status") == "FINISHED"]
    finished.sort(key=lambda x: x.get("utcDate", ""), reverse=True)
    return finished[:n]


def season_stats(matches: list[dict], team_id: int) -> tuple[int, int, int, int, float]:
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
    rate = round(w / played * 100, 1) if played else 0.0
    return played, w, d, l, rate


def render_next_match(m: dict | None) -> None:
    if not m:
        st.info("현재 API에서 확인되는 다음 경기 일정이 없습니다.")
        return

    home = m.get("homeTeam", {}).get("shortName") or m.get("homeTeam", {}).get("name", "-")
    away = m.get("awayTeam", {}).get("shortName") or m.get("awayTeam", {}).get("name", "-")
    comp = ko_competition(m.get("competition", {}).get("name"))
    date_text = fmt_kst(m.get("utcDate"))

    st.markdown(
        f"""
        <div class="match-card">
            <span class="competition-pill">{comp}</span>
            <div class="match-teams">
                <span>{home}</span>
                <span class="vs">VS</span>
                <span>{away}</span>
            </div>
            <div class="muted" style="text-align:center">{date_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_league_table(table: list[dict], team_id: int) -> None:
    if not table:
        st.warning("리그 순위 데이터를 가져오지 못했습니다.")
        return

    rows = []
    for r in table:
        team = r.get("team", {})
        name = team.get("shortName") or team.get("name", "-")
        if team.get("id") == team_id:
            name = f"🔴 {name}"
        rows.append(
            {
                "순위": r.get("position"),
                "팀": name,
                "경기": r.get("playedGames"),
                "승": r.get("won"),
                "무": r.get("draw"),
                "패": r.get("lost"),
                "득점": r.get("goalsFor"),
                "실점": r.get("goalsAgainst"),
                "득실": r.get("goalDifference"),
                "승점": r.get("points"),
            }
        )
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, use_container_width=True)


def render_rivals(table: list[dict], team_id: int) -> None:
    rivals = {
        "Manchester United FC",
        "Manchester City FC",
        "Liverpool FC",
        "Arsenal FC",
        "Chelsea FC",
    }
    rows = []
    for r in table:
        team = r.get("team", {})
        name = team.get("name", "")
        if name in rivals or team.get("id") == team_id:
            rows.append(
                {
                    "팀": "🔴 맨체스터 유나이티드" if team.get("id") == team_id else (team.get("shortName") or name),
                    "순위": r.get("position"),
                    "경기": r.get("playedGames"),
                    "승": r.get("won"),
                    "무": r.get("draw"),
                    "패": r.get("lost"),
                    "득실": r.get("goalDifference"),
                    "승점": r.get("points"),
                }
            )

    if rows:
        df = pd.DataFrame(rows).sort_values("순위")
        st.dataframe(df, hide_index=True, use_container_width=True)
    else:
        st.info("라이벌 비교에 사용할 현재 리그 데이터가 없습니다.")


def api_key_exists() -> bool:
    try:
        return bool(st.secrets.get("FOOTBALL_DATA_API_KEY"))
    except Exception:
        return False


# ---------- Sidebar ----------
with st.sidebar:
    st.title("🔴 UNITED")
    st.caption("실시간 팬 대시보드")
    st.divider()

    st.markdown("**자동 갱신**")
    st.write("5분마다 자동 확인")
    st.caption("API 캐시 TTL도 5분으로 설정")

    if st.button("🔄 지금 새로고침", use_container_width=True):
        clear_api_cache()
        st.rerun()

    st.divider()
    st.markdown("**데이터 소스**")
    st.write("football-data.org API v4")
    st.caption("API 제공 범위/요금제에 따라 일부 컵 대회가 표시되지 않을 수 있습니다.")

    if api_key_exists():
        st.success("API 키 연결됨")
    else:
        st.error("API 키가 없습니다")


st.markdown(
    """
    <div class="hero">
        <div class="eyebrow">MANCHESTER UNITED · LIVE DASHBOARD</div>
        <h1>맨체스터 유나이티드</h1>
        <div class="muted">실제 경기 일정 · 결과 · 프리미어리그 순위 · 시즌 승률 · 라이벌 비교</div>
    </div>
    """,
    unsafe_allow_html=True,
)


@st.fragment(run_every="5m")
def live_dashboard() -> None:
    try:
        data = get_dashboard_data()
    except FootballAPIError as e:
        st.error(f"축구 API 연결 오류: {e}")
        st.info(
            "Streamlit Community Cloud의 App settings → Secrets에 "
            'FOOTBALL_DATA_API_KEY = "발급받은_API_KEY" 형식으로 입력하세요.'
        )
        return
    except Exception as e:
        st.error(f"예상하지 못한 오류가 발생했습니다: {e}")
        return

    team_id = data["team_id"]
    team = data["team"]
    matches = data["matches"].get("matches", [])
    standings_payload = data["standings"]
    table = total_table(standings_payload)
    upcoming = next_match(matches)
    played, wins, draws, losses, win_rate = season_stats(matches, team_id)

    league_row = next((r for r in table if r.get("team", {}).get("id") == team_id), None)
    rank = league_row.get("position") if league_row else "-"
    points = league_row.get("points") if league_row else "-"

    season = data["competition"].get("currentSeason", {})
    season_label = ""
    if season.get("startDate") and season.get("endDate"):
        sy = season["startDate"][:4]
        ey = season["endDate"][:4]
        season_label = f"{sy}/{ey[-2:]} 시즌"

    # Key metrics
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("PL 현재 순위", f"{rank}위" if rank != "-" else "-")
    c2.metric("PL 승점", points)
    c3.metric("전체 경기", played)
    c4.metric("승-무-패", f"{wins}-{draws}-{losses}")
    c5.metric("전체 승률", f"{win_rate:.1f}%")

    st.caption(
        f"🟢 API 연결 정상 · {season_label} · 마지막 화면 갱신 "
        f"{datetime.now(KST).strftime('%Y.%m.%d %H:%M:%S KST')}"
    )

    tab_home, tab_matches, tab_table, tab_rivals, tab_api = st.tabs(
        ["🏠 대시보드", "⚽ 경기 일정", "🏆 승점표", "🔥 라이벌 비교", "🛠 API 상태"]
    )

    with tab_home:
        left, right = st.columns([1.05, 1], gap="large")
        with left:
            st.subheader("다음 경기")
            render_next_match(upcoming)

        with right:
            st.subheader("최근 5경기")
            recent = recent_finished(matches, 5)
            if not recent:
                st.info("종료된 경기 데이터가 아직 없습니다.")
            else:
                recent_df = normalize_matches(recent, team_id)[
                    ["일시", "대회", "홈", "스코어", "원정", "맨유 결과"]
                ]
                st.dataframe(recent_df, hide_index=True, use_container_width=True)

        st.subheader("대회별 시즌 성적")
        comp_stats = []
        competitions = sorted(
            {ko_competition(m.get("competition", {}).get("name")) for m in matches}
        )
        for comp in competitions:
            comp_matches = [
                m for m in matches
                if ko_competition(m.get("competition", {}).get("name")) == comp
            ]
            p, w, d, l, wr = season_stats(comp_matches, team_id)
            if p:
                comp_stats.append(
                    {"대회": comp, "경기": p, "승": w, "무": d, "패": l, "승률": f"{wr:.1f}%"}
                )
        if comp_stats:
            st.dataframe(pd.DataFrame(comp_stats), hide_index=True, use_container_width=True)
        else:
            st.info("완료된 경기 데이터가 쌓이면 대회별 성적이 자동 계산됩니다.")

    with tab_matches:
        st.subheader("전체 경기 일정 · 결과")

        df = normalize_matches(matches, team_id)
        if df.empty:
            st.info("현재 API에서 제공되는 경기 데이터가 없습니다.")
        else:
            comps = ["전체"] + sorted(df["대회"].dropna().unique().tolist())
            selected = st.selectbox("대회 선택", comps, key="competition_filter")

            show_df = df.copy()
            if selected != "전체":
                show_df = show_df[show_df["대회"] == selected]

            status_option = st.radio(
                "경기 상태",
                ["전체", "예정 경기", "종료 경기"],
                horizontal=True,
                key="status_filter",
            )
            if status_option == "예정 경기":
                show_df = show_df[show_df["_status"].isin(["SCHEDULED", "TIMED", "POSTPONED"])]
            elif status_option == "종료 경기":
                show_df = show_df[show_df["_status"] == "FINISHED"]

            show_df = show_df.sort_values("_utc", ascending=True)
            st.dataframe(
                show_df[["일시", "대회", "홈", "스코어", "원정", "상태", "맨유 결과"]],
                hide_index=True,
                use_container_width=True,
            )

    with tab_table:
        st.subheader("프리미어리그 순위")
        render_league_table(table, team_id)

    with tab_rivals:
        st.subheader("맨유 vs 주요 라이벌 · 현재 리그 성적")
        st.caption("현재 프리미어리그 누적 성적 기준 비교입니다.")
        render_rivals(table, team_id)

    with tab_api:
        st.subheader("API 연결 정보")
        st.json(
            {
                "team": team.get("name"),
                "team_id": team_id,
                "competition": data["competition"].get("name"),
                "competition_code": data["competition"].get("code"),
                "season_start": season.get("startDate"),
                "season_end": season.get("endDate"),
                "matches_received": len(matches),
                "auto_refresh": "5 minutes while session is active",
                "cache_ttl": "300 seconds",
            }
        )
        st.caption(
            "컵 대회 표시 여부는 football-data.org에서 현재 계정에 허용한 대회 범위에 따라 달라질 수 있습니다."
        )


live_dashboard()

st.markdown(
    """
    <div class="footer-note">
        개인 비공식 팬 대시보드입니다. Manchester United 및 각 대회의 공식 웹사이트와는 무관합니다.
    </div>
    """,
    unsafe_allow_html=True,
)
