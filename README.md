# KISS 학술논문 PDF 자동 다운로드 도구

KISS(Korean Information Service System, 한국학술정보)에서 학술 논문 PDF를 **자동으로 다운로드**하는 Python 스크립트입니다.

대학교 도서관 프록시(충남대학교 `libra.cnu.ac.kr`)를 통해 KISS에 접속하여, 검색 결과의 논문을 순서대로 다운로드하고, PDF 파일을 **`001_2024_논문제목.pdf`** 형식으로 자동 저장합니다.

---

## 주요 기능

- **원클릭 실행**: Chrome 실행 + 로그인 대기 + 다운로드를 **하나의 스크립트**로 처리
- **전체 페이지 순회**: 검색 결과의 모든 페이지를 자동으로 탐색
- **다운로드/열람하기 구분**: `pdfDown`(다운로드 가능) 논문만 다운로드, `openLink`(열람하기) 논문은 스킵
- **스킵 로그**: 열람하기로 스킵된 논문 정보를 CSV 파일로 기록 (제목, 저자, 연도, 학술지)
- **파일명에 연도 포함**: `001_2024_논문제목.pdf` 형식으로 저장
- **실시간 진행 상황**: 다운로드 건수, 스킵 건수, 실패 건수를 실시간으로 표시
- **다중 다운로드 방식**: CDP(Browser.setDownloadBehavior) + Chrome Preferences + 기본 Downloads 폴더 확인

---

## 핵심 사용법 (반드시 이 순서대로!)

> **이 순서를 지키지 않으면 다운로드가 실패합니다!**

```
┌─────────────────────────────────────────────────────┐
│  1. 기존 Chrome 창을 모두 닫기                       │
│  2. python kiss_download.py 실행                     │
│  3. Chrome이 자동으로 열림                           │
│  4. 충남대 중앙도서관 로그인 (학번/비밀번호)          │
│  5. KISS 검색결과 페이지가 표시되면 자동 다운로드     │
└─────────────────────────────────────────────────────┘
```

### 왜 이 순서가 중요한가?

KISS는 대학교 도서관 프록시를 통해서만 논문 다운로드가 가능합니다.
**먼저 충남대 중앙도서관에 로그인한 후 KISS에 접속해야** 다운로드 권한이 생깁니다.

스크립트가 직접 KISS URL로 이동하면 프록시 인증 페이지가 나타나므로,
사용자가 로그인을 완료하면 스크립트가 자동으로 감지하여 다운로드를 시작합니다.

---

## 사전 준비

### 1. Python 설치

Python 3.8 이상이 필요합니다.

```bash
python --version
```

### 2. 필수 패키지 설치

```bash
pip install selenium webdriver-manager requests
```

| 패키지 | 용도 |
|--------|------|
| `selenium` | Chrome 브라우저 자동 제어 |
| `webdriver-manager` | ChromeDriver 자동 설치/버전 관리 |
| `requests` | PDF 직접 다운로드 (fallback) |

### 3. Google Chrome 설치

최신 버전의 Chrome이 설치되어 있어야 합니다.

---

## 상세 사용법

### 1단계: 스크립트 실행

```bash
# 기존 Chrome 창을 모두 닫은 후 실행
python kiss_download.py
```

### 2단계: Chrome에서 로그인

Chrome이 자동으로 열리며 KISS 검색 페이지로 이동합니다.

- 충남대 중앙도서관 프록시 인증 페이지가 나타나면:
  1. **학번(ID)** 입력
  2. **비밀번호** 입력
  3. **로그인** 클릭

- 이미 KISS 검색결과 페이지가 표시되면 자동으로 다운로드가 시작됩니다.

### 3단계: 자동 다운로드 진행

```
============================================================
  KISS 학술논문 PDF 자동 다운로드
============================================================
  연결 성공! 현재 URL: https://kiss-kstudy-com.libra.cnu.ac.kr/...
  CDP 다운로드 설정: Browser.setDownloadBehavior

  다운로드를 시작합니다!

============================================================
  [페이지 1]
============================================================
  다운로드 가능: 8건 | 열람하기: 2건 | 총: 10건

  [DL] [001] (2023) 노인의 지역사회환경 만족 유형별 삶의 만족도...
       -> 001_2023_노인의 지역사회환경 만족 유형별...pdf  (TEMP)

  [SKIP] (2024) 장애 노인의 주거 특성과 차별 경험이...  [박선숙]

  [현재까지] 다운로드 8건 | 스킵 2건 | 실패 0건 | 총 10건

  -> 페이지 2 이동 완료
```

### 4단계: 결과 확인

```
============================================================
  완료!
  다운로드: 68건
  스킵(열람하기): 53건
  실패: 1건
  저장: H:\...\PDF
  스킵 로그: H:\...\스킵_열람하기.csv
============================================================
```

---

## 설정 변경 가이드

스크립트 상단의 설정 값을 수정하여 동작을 변경할 수 있습니다.

### 검색어 변경

```python
# SEARCH_URL의 query 파라미터를 변경
# URL 인코딩 필요: https://www.urlencoder.org/ 에서 변환
SEARCH_URL = (
    "https://kiss-kstudy-com.libra.cnu.ac.kr/Search/Result"
    "?field=0&query=%EB%85%B8%EC%9D%B8+%EC%B0%A8%EB%B3%84%EA%B2%BD%ED%97%98&isDetail=N"
)
```

### 저장 경로 변경

```python
SAVE_DIR = r"C:\Users\사용자\Desktop\논문"  # 원하는 경로로 변경
SKIP_LOG = r"C:\Users\사용자\Desktop\스킵_열람하기.csv"
```

### 다운로드 건수 변경

```python
MAX_PAGES = 20   # 1페이지 = 10건, 20페이지 = 최대 200건
```

### 다운로드 대기 시간 조절

```python
WAIT_SEC = 5     # 기본값
WAIT_SEC = 8     # 느린 네트워크
WAIT_SEC = 3     # 빠른 네트워크
```

### 다른 대학에서 사용하기

`SEARCH_URL`의 도메인을 해당 대학 프록시로 변경:

```python
# 충남대: kiss-kstudy-com.libra.cnu.ac.kr
# 서울대: kiss-kstudy-com.libproxy.snu.ac.kr
# 고려대: kiss-kstudy-com.proxy.korea.ac.kr
```

---

## 트러블슈팅

### "Chrome을 찾을 수 없습니다"

Chrome이 기본 경로에 설치되어 있지 않은 경우.
스크립트의 `chrome_paths` 리스트에 Chrome 설치 경로를 추가하세요.

### "파일 없음 (유료논문 등)"

- 대학 구독 범위 밖의 유료 논문
- 로그인 세션이 만료된 경우 -> Chrome에서 다시 로그인

### 다운로드가 전혀 안 되는 경우

1. Chrome을 모두 닫고 스크립트를 다시 실행
2. **반드시 충남대 중앙도서관에 먼저 로그인** 후 KISS 접속
3. 검색결과 페이지가 표시된 것을 확인 후 대기

### Chrome 프로세스가 남아있는 경우

```bash
# Windows
taskkill /F /IM chrome.exe

# 또는 작업 관리자(Ctrl+Shift+Esc)에서 Chrome 종료
```

---

## 기술 설명

### Chrome 디버깅 모드 (Remote Debugging)

```
Python 스크립트
  ↓
Chrome --remote-debugging-port=9222 --user-data-dir=TEMP
  ↓
사용자가 수동 로그인 (프록시 인증)
  ↓
Selenium → debuggerAddress=127.0.0.1:9222 → 로그인된 세션 활용
  ↓
CDP: Browser.setDownloadBehavior → 다운로드 경로 설정
  ↓
pdfDown('articleId') JavaScript 실행 → PDF 자동 다운로드
```

### 다운로드 감지 방식 (3단계 fallback)

1. **TEMP 폴더 감지**: `pdfDown()` 호출 전후 파일 비교
2. **requests 직접 다운로드**: 새 탭이 열리면 URL을 캡처하여 `requests`로 직접 다운로드
3. **기본 Downloads 폴더**: Chrome 기본 다운로드 폴더에서 최근 파일 확인

### 페이지 이동 방식

KISS는 SPA(Single Page Application) 방식으로, 일반 `click()`으로는 페이지가 변경되지 않습니다.
`ActionChains`를 사용하여 실제 마우스 클릭을 시뮬레이션합니다:

```python
ActionChains(driver).move_to_element(page_link).click().perform()
```

### 논문 분류 기준

| 버튼 | onclick 함수 | 동작 |
|------|-------------|------|
| 다운로드 | `pdfDown('articleId')` | PDF 자동 다운로드 |
| 열람하기 | `openLink('oa','articleId')` | 스킵 + CSV 기록 |

---

## 파일 구조

```
├── kiss_download.py       # 통합 스크립트 (Chrome 실행 + 로그인 대기 + 다운로드)
├── README.md              # 이 파일
└── PDF/                   # 다운로드된 PDF 저장 폴더 (자동 생성)
    ├── 001_2023_논문제목.pdf
    ├── 002_2024_논문제목.pdf
    ├── ...
    └── 스킵_열람하기.csv   # 스킵된 논문 정보 (순번, 제목, 저자, 연도, 학술지)
```

---

## 실행 결과 예시 (노인 차별경험)

| 항목 | 결과 |
|------|------|
| 검색어 | 노인 차별경험 |
| 처리 페이지 | 1~13페이지 |
| 다운로드 | 68건 |
| 스킵 (열람하기) | 53건 |
| 실패 (유료논문) | 1건 |

---

## 라이선스

이 프로젝트는 학술 연구 목적으로 제작되었습니다.
다운로드한 논문의 저작권은 해당 논문의 저자 및 출판사에 있습니다.
