# KISS 학술논문 PDF 자동 다운로드

KISS(한국학술정보) 학술 데이터베이스에서 특정 키워드로 검색된 논문의 PDF를 자동으로 다운로드하는 Python 스크립트입니다.

충남대학교 중앙도서관 프록시를 통해 KISS에 접근하여, 대학 구독 범위 내의 논문을 자동으로 다운로드합니다.

## 주요 기능

- Chrome 디버깅 모드를 통한 브라우저 자동화 (Selenium)
- 대학 도서관 프록시 인증 후 자동 다운로드 시작
- `다운로드` 가능 논문: PDF 자동 저장
- `열람하기` 전용 논문: 스킵 후 별도 CSV 로그 기록
- 모든 검색결과 페이지 자동 순회 (AJAX 페이지네이션 처리)
- 실시간 진행 상황 표시
- 파일명에 출판연도 포함: `001_2024_논문제목.pdf`

## 사전 준비

### 필수 프로그램
- Python 3.8+
- Google Chrome

### Python 패키지 설치

```bash
pip install selenium webdriver-manager requests
```

## 사용법

### 중요: 반드시 이 순서대로 진행해야 합니다!

> **핵심**: 먼저 충남대 중앙도서관에 로그인한 후 KISS에 접속한 상태에서 코드를 실행해야 정상 작동합니다.
> 도서관 로그인 없이 실행하면 프록시 인증 실패로 다운로드가 되지 않습니다.

#### 1단계: 기존 Chrome 창 모두 닫기

스크립트가 Chrome을 디버깅 모드로 새로 실행하므로, 기존에 열려있는 Chrome 창을 모두 닫아주세요.

#### 2단계: 스크립트 실행

```bash
python kiss_download.py
```

#### 3단계: 충남대 중앙도서관 로그인

Chrome이 자동으로 열리면서 KISS 검색결과 페이지로 이동합니다.
이때 대학 도서관 프록시 로그인 페이지가 나타나면:

1. 충남대학교 중앙도서관 계정으로 로그인
2. KISS 검색결과 페이지가 표시될 때까지 대기
3. 검색결과 페이지 감지 시 자동으로 다운로드 시작

#### 4단계: 자동 다운로드 진행

- 각 논문별 다운로드/스킵 상태가 실시간으로 표시됩니다
- 모든 페이지를 순회한 후 자동 종료됩니다

## 검색어 변경 방법

스크립트 상단의 `SEARCH_URL`을 수정하면 다른 키워드로 검색할 수 있습니다:

```python
SEARCH_URL = (
    "https://kiss-kstudy-com.libra.cnu.ac.kr/Search/Result"
    "?field=0&query=여기에+검색어+입력&isDetail=N"
)
```

검색어는 URL 인코딩이 필요합니다. KISS 사이트에서 검색 후 URL을 복사하는 것이 가장 간편합니다.

## 저장 경로 변경

```python
SAVE_DIR = r"원하는\저장\경로"
SKIP_LOG = r"원하는\경로\스킵_열람하기.csv"
```

## 출력 파일

### PDF 파일

`PDF/` 폴더에 아래 형식으로 저장됩니다:

```
001_2023_논문제목.pdf
002_2024_다른논문제목.pdf
...
```

### 스킵 로그 (CSV)

`스킵_열람하기.csv` 파일에 열람하기(다운로드 불가) 논문의 정보가 기록됩니다:

| 순번 | 제목 | 저자 | 연도 | 학술지 | article_id |
|------|------|------|------|--------|------------|
| 6 | 장애 노인의 주거 특성과... | 박선숙 | 2024 | 미래사회 | 54580058 |

## 기술 구현 상세

### 다운로드 메커니즘 (3단계 fallback)

1. **Chrome CDP (Browser.setDownloadBehavior)**: 브라우저 수준의 다운로드 경로 설정
2. **Chrome Preferences 파일**: Chrome 프로필에 다운로드 설정 사전 적용
3. **requests 직접 다운로드**: 새 탭이 열릴 경우 URL을 캡처하여 직접 다운로드

### 페이지네이션

KISS는 AJAX 기반 SPA로, 일반적인 `click()`으로는 페이지 이동이 안 됩니다.
`ActionChains`를 사용하여 실제 마우스 클릭을 시뮬레이션합니다:

1. 페이지 번호 직접 클릭 (ActionChains)
2. Next 버튼 클릭 (ActionChains)
3. 일반 click (fallback)

### 논문 분류

- `pdfDown('articleId')` 버튼이 있는 논문 → 다운로드 시도
- `openLink('oa', 'articleId')` 버튼이 있는 논문 → 열람하기 전용 (스킵)

## 문제 해결

### Chrome이 이미 실행 중일 때

기존 Chrome 프로세스를 모두 종료한 후 다시 실행하세요:
```bash
# Windows
taskkill /f /im chrome.exe
```

### 다운로드가 안 될 때

1. 충남대 중앙도서관에 먼저 로그인했는지 확인
2. VPN 또는 캠퍼스 네트워크에 연결되어 있는지 확인
3. Chrome 창에서 KISS 검색결과가 정상적으로 표시되는지 확인

### UnicodeEncodeError 발생 시

스크립트 내부에서 자동으로 처리됩니다. Windows 콘솔에서 일부 특수 문자가 `?`로 표시될 수 있으나 다운로드에는 영향 없습니다.

## 환경

- Python 3.10
- Selenium 4.x
- webdriver-manager
- Windows 10/11
- Google Chrome (최신 버전)
