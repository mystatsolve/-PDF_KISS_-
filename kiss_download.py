"""
================================================================================
  KISS(한국학술정보) PDF 자동 다운로드 - Step 1: Chrome 실행 + 로그인
================================================================================

[개요]
  이 스크립트는 KISS(Korean Information Service System, https://kiss.kstudy.com)에서
  학술 논문 PDF를 자동으로 다운로드하기 위한 **1단계** 스크립트입니다.

  대학교 도서관 프록시(충남대 libra.cnu.ac.kr)를 통해 접속하며,
  Chrome 브라우저를 "디버깅 모드"로 열어 Selenium이 제어할 수 있도록 합니다.

[사용 흐름 - 반드시 2단계로 진행]
  (1) 이 스크립트(kiss_download.py) 실행
      → Chrome이 열리고 충남대 도서관 로그인 페이지가 표시됨
  (2) 사용자가 Chrome에서 **수동으로 로그인** 완료
      → 로그인 후 KISS 검색결과 페이지(사회적고립 761건)가 표시되면 준비 완료
  (3) kiss_download_step2.py 실행
      → 같은 Chrome에 연결하여 PDF 자동 다운로드 시작

[왜 2단계로 나눠야 하는가?]
  - KISS는 대학교 도서관 프록시(libra.cnu.ac.kr)를 통해 접속해야 논문 다운로드 가능
  - 프록시 접속 시 대학교 도서관 로그인(학번/비밀번호)이 필요
  - 로그인은 캡챠, 2FA 등이 있을 수 있어 자동화가 어려움
  - 따라서 로그인만 수동으로 처리하고, 이후 다운로드를 자동화하는 구조

[Chrome 디버깅 모드란?]
  - Chrome을 --remote-debugging-port 옵션으로 실행하면,
    외부 프로그램(Selenium)이 해당 포트를 통해 Chrome을 원격 제어 가능
  - 이를 통해 "이미 로그인된 Chrome 세션"에 Selenium을 연결할 수 있음
  - 일반 Selenium 방식(새 Chrome 인스턴스)과 달리, 기존 쿠키/세션이 유지됨

[사전 준비]
  1. Python 3.8+ 설치
  2. 필요 패키지 설치:
     pip install selenium webdriver-manager
  3. Google Chrome 브라우저 설치
  4. 실행 전 기존 Chrome 창을 모두 닫기 (디버깅 포트 충돌 방지)

[주의사항]
  - 반드시 기존에 열려있는 Chrome 창을 모두 닫은 후 실행하세요
  - Chrome이 이미 실행 중이면 디버깅 포트 연결이 실패할 수 있습니다
  - 학교 네트워크(교내 Wi-Fi 또는 VPN)에 연결된 상태여야 합니다

[설정 변경]
  - SEARCH_URL : KISS 검색결과 URL (검색어 변경 시 URL 인코딩 주의)
  - SAVE_DIR   : PDF 저장 폴더 경로
  - MAX_PAGES  : 다운로드할 검색결과 페이지 수 (1페이지=10건)
  - WAIT_SEC   : 각 다운로드 후 대기 시간(초), 느린 네트워크에서는 늘려주세요
  - DEBUG_PORT : Chrome 디버깅 포트 (기본 9222, 충돌 시 변경)

작성일: 2026-03-24
================================================================================
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  라이브러리 임포트
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
import os          # 파일/폴더 경로 처리
import time        # 대기(sleep) 처리
import glob        # 파일 패턴 검색 (다운로드 완료 감지용)
import re          # 정규표현식 (파일명 정리용)
import shutil      # 파일 이동 (임시폴더 → 최종폴더)
import subprocess  # Chrome 프로세스 실행
import sys         # 시스템 종료

from selenium import webdriver                          # 브라우저 자동화 핵심 라이브러리
from selenium.webdriver.chrome.service import Service    # ChromeDriver 서비스 관리
from selenium.webdriver.chrome.options import Options    # Chrome 실행 옵션 설정
from selenium.webdriver.common.by import By              # 요소 탐색 방법 (XPATH, CSS 등)
from selenium.webdriver.support.ui import WebDriverWait  # 명시적 대기 (요소 로딩 대기)
from selenium.webdriver.support import expected_conditions as EC  # 대기 조건
from webdriver_manager.chrome import ChromeDriverManager # ChromeDriver 자동 설치/관리


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  사용자 설정 (필요에 따라 수정)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# [검색결과 URL]
# KISS 검색결과 페이지 URL (충남대 도서관 프록시 경유)
# - 검색어를 바꾸려면 query= 뒤의 값을 URL 인코딩하여 변경
# - 예: "사회적고립" → %EC%82%AC%ED%9A%8C%EC%A0%81%EA%B3%A0%EB%A6%BD
# - URL 인코딩 도구: https://www.urlencoder.org/
SEARCH_URL = (
    "https://kiss-kstudy-com.libra.cnu.ac.kr/Search/Result"
    "?field=0&query=%EC%82%AC%ED%9A%8C%EC%A0%81%EA%B3%A0%EB%A6%BD&isDetail=N"
)

# [저장 폴더]
# 다운로드된 PDF가 저장될 최종 경로 (자동 생성됨)
SAVE_DIR = r"H:\1_1_1_byungsun\0_0_개인\크롤링\PDF"

# [다운로드 페이지 수]
# KISS 검색결과는 1페이지당 10건 표시
# MAX_PAGES=5 → 최대 50건 다운로드
MAX_PAGES = 5

# [다운로드 대기 시간(초)]
# 각 PDF 다운로드 후 다음 클릭까지 대기하는 시간
# 네트워크가 느리면 이 값을 늘려주세요 (예: 6~10)
WAIT_SEC = 4

# [Chrome 디버깅 포트]
# Selenium이 Chrome에 연결하기 위한 포트 번호
# 다른 프로그램이 9222를 사용 중이면 다른 번호로 변경 (예: 9333)
DEBUG_PORT = 9222


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  폴더 생성
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# PDF 저장 폴더 생성 (이미 있으면 무시)
os.makedirs(SAVE_DIR, exist_ok=True)

# 임시 다운로드 폴더 생성
# Chrome이 PDF를 먼저 이 폴더에 다운로드하고,
# 다운로드 완료 후 제목으로 이름을 바꿔서 SAVE_DIR로 이동함
TEMP_DL = os.path.join(SAVE_DIR, "_temp")
os.makedirs(TEMP_DL, exist_ok=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  유틸리티 함수
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def sanitize_filename(name):
    """
    파일명에 사용할 수 없는 특수문자를 제거하는 함수

    Windows에서 파일명에 사용 불가능한 문자: \ / : * ? " < > |
    이 문자들과 줄바꿈/탭 문자를 모두 제거하고,
    파일명이 150자를 초과하면 잘라냄 (Windows 경로 길이 제한 방지)

    Args:
        name (str): 원본 논문 제목
    Returns:
        str: 파일명으로 사용 가능한 정리된 문자열
    """
    name = re.sub(r'[\\/:*?"<>|\n\r\t]', '', name).strip()
    return name[:150] if len(name) > 150 else name


def wait_for_download(timeout=30):
    """
    Chrome 다운로드 완료를 감지하는 함수

    Chrome은 다운로드 중인 파일에 .crdownload 확장자를 붙임
    이 파일이 사라지면 다운로드가 완료된 것으로 판단

    Args:
        timeout (int): 최대 대기 시간(초). 이 시간이 지나면 False 반환
    Returns:
        bool: True=다운로드 완료, False=타임아웃
    """
    end_time = time.time() + timeout
    while time.time() < end_time:
        # .crdownload 파일이 있는지 확인
        crdownloads = glob.glob(os.path.join(TEMP_DL, "*.crdownload"))
        if not crdownloads:
            time.sleep(1)  # 파일시스템 반영 대기
            return True
        time.sleep(1)
    return False


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  1단계: Chrome을 디버깅 모드로 실행
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# [왜 디버깅 모드로 여는가?]
# 일반적으로 Selenium은 새로운 Chrome 인스턴스를 생성하는데,
# 이 경우 쿠키/세션이 없어 로그인 상태가 유지되지 않음.
# 디버깅 모드로 Chrome을 열면:
#   (1) 사용자가 직접 로그인 가능
#   (2) 로그인 후 Selenium이 같은 세션에 연결하여 자동화 수행
#   (3) 로그인 쿠키가 그대로 유지되어 PDF 다운로드 권한 확보
#

print("=" * 50)
print("기존 Chrome 창을 모두 닫아주세요.")
print("디버깅 모드로 Chrome을 시작합니다...")
print("=" * 50)

# Chrome 실행 파일 경로 탐색
# Windows에서 Chrome이 설치될 수 있는 3가지 일반적인 경로를 순서대로 확인
chrome_paths = [
    # 64비트 설치 경로
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    # 32비트 설치 경로
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    # 사용자별 설치 경로 (%LOCALAPPDATA% = C:\Users\{사용자명}\AppData\Local)
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]

chrome_exe = None
for p in chrome_paths:
    if os.path.exists(p):
        chrome_exe = p
        break

if not chrome_exe:
    print("Chrome을 찾을 수 없습니다. Chrome이 설치되어 있는지 확인하세요.")
    sys.exit(1)

print(f"Chrome 경로: {chrome_exe}")

# Chrome을 디버깅 모드로 실행
# --remote-debugging-port : Selenium이 연결할 디버깅 포트 지정
# --user-data-dir         : 별도의 사용자 프로필 폴더 (기존 Chrome 프로필과 충돌 방지)
# --no-first-run          : "Chrome에 오신 것을 환영합니다" 화면 비활성화
# --no-default-browser-check : 기본 브라우저 설정 확인 팝업 비활성화
# 마지막 인자(SEARCH_URL) : Chrome이 열릴 때 바로 이 URL로 이동
user_data = os.path.join(os.environ["TEMP"], "chrome_kiss_debug")
subprocess.Popen([
    chrome_exe,
    f"--remote-debugging-port={DEBUG_PORT}",
    f"--user-data-dir={user_data}",
    "--no-first-run",
    "--no-default-browser-check",
    SEARCH_URL
])
print(f"Chrome이 포트 {DEBUG_PORT}에서 디버깅 모드로 시작되었습니다.")
print("Chrome 시작 대기 중... (5초)")
time.sleep(5)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  2단계: Selenium으로 Chrome에 연결
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# debuggerAddress 옵션을 사용하면 Selenium이 새 Chrome을 열지 않고
# 이미 실행 중인 Chrome(디버깅 모드)에 연결함
# → 사용자가 로그인한 세션을 그대로 활용 가능
#

chrome_opts = Options()
# 이미 실행 중인 Chrome의 디버깅 포트에 연결
chrome_opts.add_experimental_option("debuggerAddress", f"127.0.0.1:{DEBUG_PORT}")

print("Selenium으로 Chrome에 연결 중...")
driver = webdriver.Chrome(
    # ChromeDriverManager가 현재 Chrome 버전에 맞는 ChromeDriver를 자동 다운로드
    service=Service(ChromeDriverManager().install()),
    options=chrome_opts
)
# 요소를 찾을 때 최대 15초까지 대기하는 WebDriverWait 설정
wait = WebDriverWait(driver, 15)

# Chrome DevTools Protocol(CDP)을 사용하여 다운로드 경로를 임시 폴더로 설정
# 이렇게 하면 Chrome이 PDF를 TEMP_DL 폴더에 저장함
driver.execute_cdp_cmd("Page.setDownloadBehavior", {
    "behavior": "allow",        # 다운로드 허용
    "downloadPath": TEMP_DL     # 다운로드 경로 지정
})

# 현재 페이지 URL 확인 (로그인 페이지인지 검색결과인지 판별)
print(f"연결 성공! 현재 URL: {driver.current_url}")
time.sleep(2)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  3단계: 검색결과에서 PDF 다운로드
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# [다운로드 로직]
# 1. 현재 페이지에서 "다운로드" 텍스트가 있는 버튼/링크를 모두 찾음
# 2. 각 논문의 제목도 함께 추출
# 3. 다운로드 버튼을 순서대로 클릭
# 4. 다운로드된 파일을 "001_논문제목.pdf" 형식으로 이름 변경
# 5. 다음 페이지로 이동하여 반복
#

download_count = 0  # 총 다운로드 완료 건수

for page in range(1, MAX_PAGES + 1):
    print(f"\n{'='*40}")
    print(f"  페이지 {page}")
    print(f"{'='*40}")
    time.sleep(3)

    # ── 다운로드 버튼 찾기 ──
    # KISS 검색결과 페이지에서 각 논문 옆에 있는 "다운로드" 버튼을 XPath로 탐색
    # <a> 태그 또는 <button> 태그 중 텍스트에 "다운로드"가 포함된 요소
    dl_buttons = driver.find_elements(By.XPATH,
        "//a[contains(text(),'다운로드')] | //button[contains(text(),'다운로드')]")

    # 상단에 "전체선택 + 다운로드" 버튼이 있을 수 있음
    # 개별 논문의 다운로드 버튼만 사용하기 위해, 버튼이 10개 초과이면 첫 번째 제외
    if len(dl_buttons) > 10:
        dl_buttons = dl_buttons[1:]

    # ── 논문 제목 추출 ──
    # CSS 셀렉터로 제목 요소 탐색 (KISS 페이지 구조에 따라 다를 수 있음)
    title_elements = driver.find_elements(By.CSS_SELECTOR,
        "div.tit a, p.tit a, div.title a, p.title a, "
        "a.articleTitle, div.srch-cont a, div.list-titles a")

    # CSS로 못 찾으면 XPath로 재시도
    if not title_elements:
        title_elements = driver.find_elements(By.XPATH,
            "//div[contains(@class,'tit')]//a | //p[contains(@class,'tit')]//a")

    print(f"  다운로드 버튼: {len(dl_buttons)}개, 제목: {len(title_elements)}개")

    # 다운로드 버튼을 찾지 못한 경우
    if not dl_buttons:
        # 디버깅을 위해 현재 페이지의 HTML을 파일로 저장
        # 이 파일을 텍스트 에디터로 열어 실제 HTML 구조를 확인하고
        # 셀렉터를 수정할 수 있음
        debug_path = os.path.join(SAVE_DIR, f"debug_page{page}.html")
        with open(debug_path, "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print(f"  다운로드 버튼을 찾지 못했습니다.")
        print(f"  페이지 소스 저장: {debug_path}")
        break

    # ── 각 논문 다운로드 ──
    for idx, btn in enumerate(dl_buttons):
        try:
            # (1) 제목 추출: 해당 인덱스의 제목 요소에서 텍스트를 가져옴
            #     제목을 찾지 못하면 "논문_001" 형식의 기본 이름 사용
            title_text = f"논문_{download_count+1:03d}"
            if idx < len(title_elements):
                t = title_elements[idx].text.strip()
                if t:
                    title_text = t

            print(f"\n  [{download_count+1:03d}] {title_text[:70]}")

            # (2) 다운로드 전 임시폴더의 파일 목록을 기록
            #     다운로드 후 새로 생긴 파일을 식별하기 위함
            before = set(glob.glob(os.path.join(TEMP_DL, "*")))
            before = {f for f in before if not f.endswith(".crdownload")}

            # (3) 다운로드 버튼이 화면에 보이도록 스크롤
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
            time.sleep(0.5)

            # (4) 다운로드 버튼 클릭
            #     일반 click()이 실패하면 JavaScript로 강제 클릭
            try:
                btn.click()
            except Exception:
                driver.execute_script("arguments[0].click();", btn)

            # (5) JavaScript alert 팝업이 뜨면 자동으로 확인(수락)
            time.sleep(1)
            try:
                alert = driver.switch_to.alert
                alert_text = alert.text
                print(f"       알림: {alert_text}")
                alert.accept()
                time.sleep(1)
            except:
                pass  # alert이 없으면 무시

            # (6) 다운로드 클릭 후 새 탭이 열리는 경우 처리
            #     일부 사이트는 다운로드 시 새 탭을 열어 PDF를 표시
            #     새 탭을 닫고 원래 탭으로 돌아옴
            if len(driver.window_handles) > 1:
                driver.switch_to.window(driver.window_handles[-1])
                time.sleep(2)
                if len(driver.window_handles) > 1:
                    driver.close()
                    driver.switch_to.window(driver.window_handles[0])

            # (7) 다운로드 완료 대기
            time.sleep(WAIT_SEC)
            wait_for_download(timeout=20)

            # (8) 새로 다운로드된 파일 식별
            after = set(glob.glob(os.path.join(TEMP_DL, "*")))
            after = {f for f in after if not f.endswith(".crdownload")}
            new_files = after - before  # 새로 생긴 파일 = (다운로드 후) - (다운로드 전)

            if new_files:
                # (9) 파일명 변경: "001_논문제목.pdf" 형식
                src = sorted(new_files, key=os.path.getctime)[-1]  # 가장 최근 파일
                ext = os.path.splitext(src)[1] or ".pdf"           # 확장자 (기본 .pdf)
                safe_name = sanitize_filename(title_text)          # 특수문자 제거
                dst = os.path.join(SAVE_DIR, f"{download_count+1:03d}_{safe_name}{ext}")

                # 동일 이름 파일이 이미 있으면 _2 접미사 추가
                if os.path.exists(dst):
                    dst = os.path.join(SAVE_DIR, f"{download_count+1:03d}_{safe_name}_2{ext}")

                # 임시폴더 → 최종폴더로 파일 이동
                shutil.move(src, dst)
                print(f"       -> 저장: {os.path.basename(dst)}")
                download_count += 1
            else:
                # 파일이 다운로드되지 않은 경우
                # 원인: 유료 논문, 로그인 만료, 다운로드 권한 없음 등
                print(f"       -> 파일 없음 (로그인 필요 또는 무료 논문 아님)")

        except Exception as e:
            print(f"       오류: {e}")
            # 오류 발생 시 원래 브라우저 탭으로 복귀
            try:
                driver.switch_to.window(driver.window_handles[0])
            except:
                pass
            continue

    # ── 다음 페이지로 이동 ──
    if page < MAX_PAGES:
        try:
            # 페이지 번호 링크 클릭 (예: "2", "3", "4"...)
            next_page = driver.find_element(By.XPATH,
                f"//a[normalize-space(text())='{page+1}']")
            next_page.click()
            print(f"\n  -> 페이지 {page+1}로 이동")
            time.sleep(3)
        except:
            try:
                # 페이지 번호 링크가 없으면 "다음" 버튼 시도
                next_btn = driver.find_element(By.XPATH,
                    "//a[contains(text(),'다음')] | //a[contains(@class,'next')]")
                next_btn.click()
                print(f"\n  -> 다음 페이지로 이동")
                time.sleep(3)
            except Exception as e:
                print(f"\n  다음 페이지 없음: {e}")
                break


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  완료 및 정리
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 임시 다운로드 폴더가 비어있으면 삭제
try:
    remaining = glob.glob(os.path.join(TEMP_DL, "*"))
    if not remaining:
        shutil.rmtree(TEMP_DL, ignore_errors=True)
except:
    pass

print(f"\n{'='*50}")
print(f"  총 {download_count}건 다운로드 완료")
print(f"  저장 위치: {SAVE_DIR}")
print(f"{'='*50}")
print("브라우저는 열린 상태입니다. 필요시 수동으로 닫아주세요.")
