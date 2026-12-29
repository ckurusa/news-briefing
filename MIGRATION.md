# 이전·자동화 가이드 (집 PC + GitHub Actions)

이 문서에는 키·토큰·비밀번호를 적지 않는다. 이 저장소는 공개(Public)다.

## 전체 구조
- 매일 GitHub Actions(`.github/workflows/daily.yml`)가 브리핑을 만들어 카카오 전송 + Pages 게시를 한다. PC가 꺼져 있어도 된다.
- 카카오 토큰·발송 이력은 **비공개 저장소 `ckurusa/news-briefing-state`** 에만 둔다.
- 집 PC는 개발·수동 실행·재인증용이다. 스케줄 등록은 필요 없다.

## A. 집 PC 준비
1. Git, Python 3.12+ 설치. 개인 계정 `ckurusa`로 `gh auth login`.
2. `git clone https://github.com/ckurusa/news-briefing.git` 후 폴더에서
   `pip install -r requirements.txt`
3. `.env.example`을 `.env`로 복사하고 값을 채운다 (아래 키는 각 사이트에서 직접 확인/재발급).
   - `ANTHROPIC_API_KEY`: Anthropic 콘솔
   - `KAKAO_REST_API_KEY`, `KAKAO_REDIRECT_URI`, (사용 중이면) `KAKAO_CLIENT_SECRET`: 카카오 개발자센터 내 앱
4. 카카오 재인증: `python send_kakao.py auth` → `data/kakao_token.json` 생성
   (인증 코드는 터미널에만 입력, 채팅창에 붙여넣지 않는다)
5. 확인: `python main.py --collect-only`, `python main.py --no-send` (전송 없음)
6. PC를 켜면 오늘 신문이 뜨게 설정 (1회): 프로젝트 폴더에서
   `powershell -ExecutionPolicy Bypass -File setup_startup.ps1`
   (로그인할 때마다 기본 브라우저로 최신 신문이 열린다. 해제는 같은 명령에 `-Remove`. 자세한 내용은 아래 D단계)

## B. GitHub 쪽 준비 (웹)
1. 비공개 저장소 `news-briefing-state` 생성 (Private).
   A-4에서 만든 `data/kakao_token.json`을 이 저장소 루트에 올린다. (`history.json`, `ideas.json`은 없으면 비워 둬도 된다.)
2. 상태 저장소 접근용 deploy key: SSH 키 쌍을 만들어 공개키는 `news-briefing-state`의 Settings → Deploy keys에 **Allow write access**로 등록하고, 개인키는 아래 `STATE_DEPLOY_KEY` 시크릿에 넣는다 (그 저장소 하나에만 권한이 있고 만료가 없다). 개인키 파일은 등록 후 삭제한다.
3. 공개 저장소 Settings → Secrets and variables → Actions 에 등록:
   - `CLAUDE_CODE_OAUTH_TOKEN` (Claude 구독으로 요약, 추가 요금 없음. 터미널에서 `claude setup-token`으로 발급, 1년마다 갱신)
   - `ANTHROPIC_API_KEY` (유료. 구독 토큰이 있으면 쓰이지 않으므로 없어도 된다)
   - `KAKAO_REST_API_KEY`
   - `KAKAO_CLIENT_SECRET` (앱에서 사용 중일 때만)
   - `STATE_DEPLOY_KEY` (위 개인키)
4. Settings → Pages: 소스는 `main` 브랜치 `/docs` (기존 설정 유지).

## C. 시험 → 전환
1. Actions 탭 → "나믿따 뉴스브리핑" → Run workflow, `send` 체크 해제(시험, 전송 없음). 로그에서 수집·요약이 성공하는지 본다.
2. 정상이면 `send` 체크하고 한 번 실행 → 카카오 수신, 신문 링크, Pages 반영 확인.
3. 하루 이틀 자동 실행을 지켜본 뒤, 회사 PC의 예약 작업 "나믿따 뉴스브리핑"을 해제한다
   (`Unregister-ScheduledTask -TaskName "나믿따 뉴스브리핑"`). 해제하기 전에는 같은 브리핑이 두 번 올 수 있다.
4. 회사 PC에서는 `.env`, `data/kakao_token.json`을 삭제한다.

## D. PC를 켜면 오늘 신문 띄우기 (회사·집 PC 각각 1회)
`powershell -ExecutionPolicy Bypass -File setup_startup.ps1` 을 실행하면 Windows 시작 프로그램 폴더에 신문 주소(`https://ckurusa.github.io/news-briefing/`) 바로가기가 생겨, 로그인할 때마다 기본 브라우저로 최신 신문이 열린다. 해제는 같은 명령에 `-Remove`.
- 이 주소는 항상 가장 최근 신문을 보여 준다. 클라우드 게시(보통 06:00~06:10경) 전에 켜거나 GitHub 예약이 유난히 늦은 날에는 전날 신문이 보일 수 있으니 그땐 새로고침한다.

## E. 거래처 뉴스 (카카오톡 전용)
거래처 목록은 비공개 저장소 `news-briefing-state`의 `clients.json`에만 둔다. 추가·삭제는 그 파일을 고치면 다음 실행부터 반영된다. 이 공개 저장소(코드·문서·커밋 메시지)에는 거래처 이름을 적지 않는다. 소식이 없는 날은 보내지 않는다.

## 알아 둘 점
- GitHub 스케줄은 실측 2시간 반~6시간씩 늦게 시작된다(2026년 12월). 그래서 01:07·03:37·07:15(KST) 세 번 예약하고, 먼저 시작된 실행이 06:00까지 기다렸다 발행하며 나머지는 건너뛴다. 그래도 정시 도착은 보장되지 않는다.
- 카카오 refresh token은 갱신 시 새로 발급될 수 있어, 실행 끝에 상태 저장소에 다시 저장한다. 약 2개월간 한 번도 실행되지 않으면 만료되니 그땐 A-4를 다시 한다.
- Yahoo Finance 등 외부 데이터가 GitHub 서버에서 막히면 시세가 비어 보일 수 있다. 시험 실행 로그로 확인한다.
