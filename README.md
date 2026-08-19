# Manchester United Streamlit Live Dashboard

맨체스터 유나이티드의 실제 경기 일정, 결과, 프리미어리그 승점표, 승률, 라이벌 비교를
`football-data.org API v4`에서 받아 Streamlit으로 보여주는 개인 팬 대시보드입니다.

## 파일 구조

```text
.
├── app.py
├── football_api.py
├── requirements.txt
├── .gitignore
└── .streamlit/
    ├── config.toml
    └── secrets.toml.example
```

## 1. API 키 발급

1. football-data.org에서 계정을 만들고 API Token을 발급받습니다.
2. 실제 API 키는 GitHub 저장소에 올리지 마세요.

## 2. 로컬 실행

`.streamlit/secrets.toml.example`을 복사해 `.streamlit/secrets.toml`을 만들고 아래처럼 입력합니다.

```toml
FOOTBALL_DATA_API_KEY = "발급받은_API_KEY"
```

설치/실행:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 3. GitHub 업로드

아래 파일은 GitHub에 올립니다.

- `app.py`
- `football_api.py`
- `requirements.txt`
- `.gitignore`
- `.streamlit/config.toml`
- `.streamlit/secrets.toml.example`

아래 실제 비밀 파일은 절대 올리지 않습니다.

```text
.streamlit/secrets.toml
```

`.gitignore`에 이미 제외되어 있습니다.

## 4. Streamlit Community Cloud 배포

1. GitHub 저장소를 Streamlit Community Cloud에서 선택합니다.
2. Main file path는 `app.py`로 지정합니다.
3. Advanced settings 또는 배포 후 App settings의 Secrets에 아래를 넣습니다.

```toml
FOOTBALL_DATA_API_KEY = "발급받은_API_KEY"
```

4. Deploy합니다.

## 자동 업데이트 방식

- 화면은 `@st.fragment(run_every="5m")`로 세션이 활성화되어 있는 동안 5분마다 자동 재실행됩니다.
- API 데이터는 `st.cache_data(ttl=300)`으로 5분 캐시합니다.
- 사이드바의 `지금 새로고침` 버튼을 누르면 캐시를 지우고 즉시 다시 조회합니다.
- 프리미어리그 팀 목록은 팀 식별용이므로 6시간 캐시합니다.

## 데이터 범위

- 프리미어리그 순위: `/v4/competitions/PL/standings`
- 맨유 팀 ID: `/v4/competitions/PL/teams`에서 자동 탐색
- 맨유 경기: `/v4/teams/{team_id}/matches`
- 컵 대회 포함 여부는 football-data.org 계정의 현재 API 권한 및 제공 범위에 따라 달라질 수 있습니다.

## 보안

API 키를 `app.py`, `football_api.py`, `README.md`에 직접 적지 마세요.
Streamlit Secrets 또는 환경 변수 `FOOTBALL_DATA_API_KEY`만 사용하세요.
