from __future__ import annotations

import os
import time
from typing import Any

import requests
import streamlit as st

BASE_URL = "https://api.football-data.org/v4"
PL_CODE = "PL"
CACHE_TTL = 300


class FootballAPIError(RuntimeError):
    pass


def _api_key() -> str:
    # Streamlit Cloud/local secrets first, environment variable second.
    key = ""
    try:
        key = st.secrets.get("FOOTBALL_DATA_API_KEY", "")
    except Exception:
        key = ""

    key = key or os.getenv("FOOTBALL_DATA_API_KEY", "")
    if not key:
        raise FootballAPIError(
            "FOOTBALL_DATA_API_KEY가 설정되지 않았습니다."
        )
    return key


def _request(path: str, params: dict[str, Any] | None = None) -> dict:
    url = f"{BASE_URL}{path}"
    headers = {
        "X-Auth-Token": _api_key(),
        "User-Agent": "manutd-streamlit-fan-dashboard/1.0",
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=15)
    except requests.RequestException as e:
        raise FootballAPIError(f"네트워크 오류: {e}") from e

    # One gentle retry on rate limiting.
    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        try:
            wait = min(max(int(retry_after or "2"), 1), 10)
        except ValueError:
            wait = 2
        time.sleep(wait)
        try:
            response = requests.get(url, headers=headers, params=params, timeout=15)
        except requests.RequestException as e:
            raise FootballAPIError(f"재시도 중 네트워크 오류: {e}") from e

    if response.status_code == 401:
        raise FootballAPIError("API 키가 올바르지 않습니다(401).")
    if response.status_code == 403:
        raise FootballAPIError(
            "현재 API 요금제/권한으로 이 데이터를 조회할 수 없습니다(403)."
        )
    if response.status_code == 429:
        raise FootballAPIError(
            "API 호출 제한에 도달했습니다(429). 잠시 후 다시 시도하세요."
        )
    if not response.ok:
        detail = response.text[:300]
        raise FootballAPIError(
            f"football-data.org 응답 오류 {response.status_code}: {detail}"
        )

    try:
        return response.json()
    except ValueError as e:
        raise FootballAPIError("API가 JSON이 아닌 응답을 반환했습니다.") from e


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def get_competition() -> dict:
    return _request(f"/competitions/{PL_CODE}")


@st.cache_data(ttl=6 * 60 * 60, show_spinner=False)
def get_pl_teams() -> dict:
    # Team identity changes extremely rarely, so keep this cache much longer.
    return _request(f"/competitions/{PL_CODE}/teams")


def find_manchester_united(teams_payload: dict) -> dict:
    teams = teams_payload.get("teams", [])

    # Prefer TLA where available.
    for team in teams:
        if team.get("tla") == "MUN":
            return team

    # Fallback by canonical name.
    for team in teams:
        name = (team.get("name") or "").lower()
        short = (team.get("shortName") or "").lower()
        if "manchester united" in name or "manchester united" in short:
            return team

    raise FootballAPIError(
        "현재 프리미어리그 팀 목록에서 Manchester United를 찾지 못했습니다."
    )


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def get_standings() -> dict:
    return _request(f"/competitions/{PL_CODE}/standings")


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def get_team_matches(team_id: int, date_from: str, date_to: str) -> dict:
    # The team matches endpoint can return the team's matches across competitions
    # available to the authenticated account inside the season date window.
    return _request(
        f"/teams/{team_id}/matches",
        params={
            "dateFrom": date_from,
            "dateTo": date_to,
            "limit": 500,
        },
    )


def get_dashboard_data() -> dict:
    competition = get_competition()
    teams_payload = get_pl_teams()
    team = find_manchester_united(teams_payload)

    season = competition.get("currentSeason") or {}
    date_from = season.get("startDate")
    date_to = season.get("endDate")
    if not date_from or not date_to:
        raise FootballAPIError("현재 프리미어리그 시즌 날짜를 확인할 수 없습니다.")

    standings = get_standings()
    matches = get_team_matches(team["id"], date_from, date_to)

    return {
        "competition": competition,
        "team": team,
        "team_id": team["id"],
        "standings": standings,
        "matches": matches,
    }


def clear_api_cache() -> None:
    st.cache_data.clear()
