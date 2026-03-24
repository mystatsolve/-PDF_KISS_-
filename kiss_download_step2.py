"""
================================================================================
  KISS(한국학술정보) PDF 자동 다운로드 - Step 2: 로그인 후 다운로드 실행
================================================================================

[개요]
  이 스크립트는 Step 1(kiss_download.py)에서 열린 Chrome 브라우저에 연결하여
  KISS 검색결과의 PDF를 자동으로 다운로드하는 **2단계** 스크립트입니다.

[실행 조건 - 반드시 확인]
  1. kiss_download.py(Step 1)가 먼저 실행되어 Chrome이 디버깅 모드로 열려 있어야 함
  2. 열린 Chrome에서 충남대 중앙도서관 로그인이 완료된 상태여야 함
  3. Chrome 화면에 KISS 검색결과 페이지(논문 목록)가 표시되고 있어야 함

[사용 순서]
  (1) kiss_download.py 실행 → Chrome 열림
  (2) Chrome에서 충남대 도서관 로그인 (학번 + 비밀번호)
      - 로그인 URL: https://library.cnu.ac.kr/login
      - 로그인 후 자동으로 KISS 검색결과로 이동됨
  (3) 검색결과 페이지가 보이면 이 스크립트(kiss_download_step2.py) 실행
  (4) 자동으로 다운로드 버튼을 순서대로 클릭하며 PDF 저장

[이 스크립트가 하는 일]
  1. 이미 열려있는 Chrome(포트 9222)에 Selenium으로 연결
  2. 현재 페이지가 로그인 페이지인지 검색결과인지 확인
  3. 검색결과의 "다운로드" 버튼을 여러 CSS/XPath 셀렉터로 탐색
  4. 각 버튼을 순서대로 클릭하여 PDF 다운로드
  5. 다운로드된 파일을 "001_논문제목.pdf" 형식으로 이름 변경
  6. 다음 페이지로 이동하여 반복

[kiss_download.py와의 차이점]
  - kiss_download.py : Chrome을 새로 실행 + 로그인 페이지로 이동
  - 이 스크립트      : 이미 열린 Chrome에 연결만 함 (Chrome 실행하지 않음)
  → 즉, Chrome 실행 = Step1, 다운로드 = Step2 로 역할 분리

[트러블슈팅]
  - "연결 실패" → Chrome이 디버깅 모드로 실행 중인지 확인 (Step 1 재실행)
  - "아직 로그인 페이지" → Chrome에서 로그인을 먼저 완료하세요
  - "다운로드 버튼 0개" → debug_page1.html 파일로 페이지 구조 확인 후 셀렉터 수정
  - "파일 없음" → 유료 논문이거나 로그인이 만료된 경우. 다시 로그인 후 재시도

[설정 변경]
  - SAVE_DIR   : PDF 저장 폴더 경로 (kiss_download.py와 동일하게 설정)
  - MAX_PAGES  : 다운로드할 페이지 수 (1페이지 = 10건)
  - WAIT_SEC   : 다운로드 대기 시간(초)
  - DEBUG_PORT : Chrome 디버깅 포트 (kiss_download.py와 동일해야 함!)

작성일: 2026-03-24
================================================================================
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  라이브러리 임포트
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
import os          # 파일/폴더 경로 처리
import time        # 대기(sleep) 처리
import glob        # 파일 패턴 검색 (*.crdownload 감지)
import re          # 정규표현식 (파일명 정리)
import shutil      # 파일 이동 (임시폴더 → 최종폴더)

from selenium import webdriver                          # 브라우저 자동화
from selenium.webdriver.chrome.service import Service    # ChromeDriver 관리
from selenium.webdriver.chrome.options import Options    # Chrome 옵션
from selenium.webdriver.common.by import By              # 요소 탐색 (XPATH, CSS 등)
from selenium.webdriver.support.ui import WebDriverWait  # 명시적 대기
from selenium.webdriver.support import expected_conditions as EC  # 대기 조건
from webdriver_manager.chrome import ChromeDriverManager # ChromeDriver 자동 설치


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  사용자 설정 (kiss_download.py와 동일하게 맞춰주세요)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# PDF 저장 폴더
SAVE_DIR = r"H:\1_1_1_byungsun\0_0_개인\크롤링\PDF"

# 다운로드할 페이지 수 (1페이지 = 10건)
MAX_PAGES = 5

# 각 다운로드 후 대기 시간(초)
WAIT_SEC = 4

# Chrome 디버깅 포트 (kiss_download.py에서 설정한 값과 반드시 동일해야 함)
DEBUG_PORT = 9222


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  폴더 생성
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

os.makedirs(SAVE_DIR, exist_ok=True)

# 임시 다운로드 폴더: Chrome이 여기에 먼저 다운로드 → 이름 변경 후 SAVE_DIR로 이동
TEMP_DL = os.path.join(SAVE_DIR, "_temp")
os.makedirs(TEMP_DL, exist_ok=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  유틸리티 함수
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def sanitize_filename(name):
    """
    논문 제목에서 Windows 파일명에 사용 불가능한 문자를 제거

    제거 대상: \\ / : * ? " < > | 및 줄바꿈/탭
    길이 제한: 최대 150자 (Windows 경로 길이 제한 방지)

    예시:
        "사회적 고립과 우울: 매개효과 분석" → "사회적 고립과 우울 매개효과 분석"
    """
    name = re.sub(r'[\\/:*?"<>|\n\r\t]', '', name).strip()
    return name[:150] if len(name) > 150 else name


def wait_for_download(timeout=30):
    """
    Chrome 다운로드 완료를 감지

    Chrome은 다운로드 중인 파일에 .crdownload 확장자를 붙임
    예: "논문.pdf.crdownload" → 다운로드 완료 시 → "논문.pdf"
    .crdownload 파일이 없어지면 다운로드 완료로 판단

    timeout(초) 내에 완료되지 않으면 False 반환
    """
    end_time = time.time() + timeout
    while time.time() < end_time:
        crdownloads = glob.glob(os.path.join(TEMP_DL, "*.crdownload"))
        if not crdownloads:
            time.sleep(1)
            return True
        time.sleep(1)
    return False


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  기존 Chrome에 연결 (디버깅 모드)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# [핵심 원리]
# kiss_download.py에서 Chrome을 --remote-debugging-port=9222로 실행했으므로,
# 이 스크립트는 새 Chrome을 열지 않고 기존 Chrome에 "연결만" 함.
#
# debuggerAddress 옵션:
#   - Selenium에게 "새 브라우저를 열지 말고 이 주소에 연결해"라고 지시
#   - 127.0.0.1:9222 = 로컬 컴퓨터의 9222번 포트
#   - 이 포트에서 Chrome이 디버깅 프로토콜(CDP)로 통신 중
#

print("기존 Chrome에 연결 중...")
chrome_opts = Options()
chrome_opts.add_experimental_option("debuggerAddress", f"127.0.0.1:{DEBUG_PORT}")

try:
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=chrome_opts
    )
except Exception as e:
    print(f"\n연결 실패: {e}")
    print("\n[해결 방법]")
    print("  1. kiss_download.py를 먼저 실행하세요 (Chrome 디버깅 모드 시작)")
    print("  2. 기존 Chrome 창을 모두 닫고 kiss_download.py를 재실행하세요")
    print(f"  3. 디버깅 포트({DEBUG_PORT})가 다른 프로그램에 사용 중인지 확인하세요")
    exit(1)

wait = WebDriverWait(driver, 15)

# Chrome DevTools Protocol(CDP)로 다운로드 경로 설정
# 이 명령이 없으면 Chrome 기본 다운로드 폴더(보통 '다운로드')에 저장됨
driver.execute_cdp_cmd("Page.setDownloadBehavior", {
    "behavior": "allow",
    "downloadPath": TEMP_DL
})

print(f"현재 URL: {driver.current_url}")
print(f"페이지 제목: {driver.title}")

# ── 로그인 상태 확인 ──
# URL에 "login"이 포함되어 있으면 아직 로그인이 안 된 것
if "login" in driver.current_url.lower():
    print("\n" + "=" * 50)
    print("  아직 로그인 페이지입니다!")
    print("  Chrome에서 충남대 도서관 로그인을 먼저 완료하세요.")
    print("  로그인 후 검색결과 페이지가 보이면 이 스크립트를 다시 실행하세요.")
    print("=" * 50)
    exit(1)

time.sleep(2)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  다운로드 진행
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# [다운로드 흐름]
#
# 각 페이지에 대해:
#   (1) "다운로드" 버튼 요소를 여러 가지 셀렉터로 탐색
#   (2) 논문 제목 요소를 여러 가지 셀렉터로 탐색
#   (3) 각 버튼을 클릭하여 PDF 다운로드
#   (4) 임시폴더에서 파일을 찾아 제목으로 이름 변경
#   (5) 최종 폴더로 이동
#   (6) 다음 페이지로 이동
#
# [셀렉터를 여러 개 시도하는 이유]
#   KISS 웹사이트의 HTML 구조가 버전에 따라 다를 수 있고,
#   대학 프록시를 경유하면 HTML이 약간 변형될 수 있기 때문.
#   여러 셀렉터를 순서대로 시도하여 호환성을 높임.
#

download_count = 0  # 총 다운로드 성공 건수

for page in range(1, MAX_PAGES + 1):
    print(f"\n{'='*40}")
    print(f"  페이지 {page}")
    print(f"{'='*40}")
    time.sleep(2)

    # ── 다운로드 버튼 탐색 ──
    # 여러 XPath 셀렉터를 순서대로 시도하여 버튼을 찾음
    dl_buttons = []
    for selector in [
        # (1) 텍스트가 정확히 "다운로드"인 <a> 태그
        "//a[normalize-space(text())='다운로드']",
        # (2) 텍스트가 정확히 "다운로드"인 <button> 태그
        "//button[normalize-space(text())='다운로드']",
        # (3) class에 "down"이 포함된 <a> 태그
        "//a[contains(@class,'down')]",
        # (4) onclick에 "download"가 포함된 <a> 태그
        "//a[contains(@onclick,'download')]",
        # (5) href에 "download"가 포함된 <a> 태그
        "//a[contains(@href,'download')]",
        # (6) href에 "Download"(대문자)가 포함된 <a> 태그
        "//a[contains(@href,'Download')]",
        # (7) <span>다운로드</span>를 감싸는 <a> 태그
        "//span[text()='다운로드']/parent::a",
    ]:
        dl_buttons = driver.find_elements(By.XPATH, selector)
        if dl_buttons:
            print(f"  셀렉터 '{selector}' -> {len(dl_buttons)}개 발견")
            break

    # ── 논문 제목 탐색 ──
    # CSS 셀렉터로 시도
    title_elements = []
    for selector in [
        "p.tit a",              # <p class="tit"><a>제목</a></p>
        "div.tit a",            # <div class="tit"><a>제목</a></div>
        "div.title a",          # <div class="title"><a>제목</a></div>
        "p.title a",            # <p class="title"><a>제목</a></p>
        "a.articleTitle",       # <a class="articleTitle">제목</a>
        ".srch-cont a",         # 검색결과 컨테이너 내 링크
        ".list-titles a",       # 목록 제목 내 링크
        "div.list_con p.tit a", # 목록 컨텐츠 > 제목
        "div.cont a.tit",       # 컨텐츠 > 제목 링크
    ]:
        title_elements = driver.find_elements(By.CSS_SELECTOR, selector)
        if title_elements:
            print(f"  제목 셀렉터 '{selector}' -> {len(title_elements)}개 발견")
            break

    # CSS로 못 찾으면 XPath로 재시도
    if not title_elements:
        for xp in [
            "//p[contains(@class,'tit')]/a",
            "//div[contains(@class,'tit')]/a",
            "//a[contains(@class,'tit')]",
        ]:
            title_elements = driver.find_elements(By.XPATH, xp)
            if title_elements:
                print(f"  제목 XPath '{xp}' -> {len(title_elements)}개 발견")
                break

    print(f"  다운로드 버튼: {len(dl_buttons)}개, 제목: {len(title_elements)}개")

    # 다운로드 버튼을 못 찾은 경우 → 디버그 파일 저장
    if not dl_buttons:
        debug_path = os.path.join(SAVE_DIR, f"debug_page{page}.html")
        with open(debug_path, "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print(f"  다운로드 버튼을 찾지 못했습니다.")
        print(f"  디버그 파일: {debug_path}")
        print(f"  → 이 HTML 파일을 열어 실제 다운로드 버튼의 태그/클래스를 확인하세요.")
        print(f"  → 확인 후 위의 셀렉터 목록에 추가하면 됩니다.")
        break

    # 상단 "전체 다운로드" 버튼 제외
    # 개별 논문 다운로드 버튼 수가 제목 수보다 많으면 첫 번째를 전체 다운로드로 간주
    if len(dl_buttons) > len(title_elements) + 1:
        dl_buttons = dl_buttons[1:]

    # ── 각 논문 순서대로 다운로드 ──
    for idx in range(min(len(dl_buttons), 10)):  # 한 페이지 최대 10건
        btn = dl_buttons[idx]
        try:
            # (1) 논문 제목 추출
            title_text = f"논문_{download_count+1:03d}"
            if idx < len(title_elements):
                # .text → 화면에 표시된 텍스트
                t = title_elements[idx].text.strip()
                if not t:
                    # textContent → 숨겨진 텍스트까지 포함
                    t = title_elements[idx].get_attribute("textContent").strip()
                if t:
                    title_text = t

            print(f"\n  [{download_count+1:03d}] {title_text[:70]}")

            # (2) 다운로드 전 임시폴더 파일 목록 스냅샷
            before = set(glob.glob(os.path.join(TEMP_DL, "*")))
            before = {f for f in before if not f.endswith(".crdownload")}

            # (3) 현재 브라우저 탭(윈도우) 핸들 기록
            #     다운로드 클릭 시 새 탭이 열릴 수 있으므로, 원래 탭을 기억해둠
            main_window = driver.current_window_handle
            handles_before = set(driver.window_handles)

            # (4) 버튼이 보이도록 스크롤 → 클릭
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
            time.sleep(0.5)

            try:
                btn.click()
            except Exception:
                # 일반 클릭 실패 시 JavaScript로 강제 클릭
                # (요소가 다른 요소에 가려져 있을 때 유용)
                driver.execute_script("arguments[0].click();", btn)

            time.sleep(1)

            # (5) JavaScript alert 팝업 자동 처리
            try:
                alert = driver.switch_to.alert
                print(f"       알림: {alert.text}")
                alert.accept()  # "확인" 버튼 클릭
                time.sleep(1)
            except:
                pass

            # (6) 새 탭이 열린 경우 처리
            #     일부 다운로드 버튼은 새 탭에서 PDF를 직접 표시함
            #     → 새 탭 닫고 원래 탭으로 복귀
            handles_after = set(driver.window_handles)
            new_handles = handles_after - handles_before
            if new_handles:
                new_handle = list(new_handles)[0]
                driver.switch_to.window(new_handle)
                time.sleep(3)  # PDF 다운로드 트리거 대기
                driver.close()
                driver.switch_to.window(main_window)
                time.sleep(1)

            # (7) 다운로드 완료 대기
            time.sleep(WAIT_SEC)
            wait_for_download(timeout=20)

            # (8) 새로 다운로드된 파일 찾기
            after = set(glob.glob(os.path.join(TEMP_DL, "*")))
            after = {f for f in after if not f.endswith(".crdownload")}
            new_files = after - before

            if new_files:
                # (9) 파일 이름 변경 및 이동
                src = sorted(new_files, key=os.path.getctime)[-1]
                ext = os.path.splitext(src)[1] or ".pdf"
                safe_name = sanitize_filename(title_text)
                dst = os.path.join(SAVE_DIR, f"{download_count+1:03d}_{safe_name}{ext}")
                if os.path.exists(dst):
                    dst = os.path.join(SAVE_DIR, f"{download_count+1:03d}_{safe_name}_2{ext}")
                shutil.move(src, dst)
                print(f"       -> 저장: {os.path.basename(dst)}")
                download_count += 1
            else:
                print(f"       -> 파일 없음 (유료논문 등)")

        except Exception as e:
            print(f"       오류: {e}")
            try:
                driver.switch_to.window(driver.window_handles[0])
            except:
                pass
            continue

    # ── 다음 페이지로 이동 ──
    if page < MAX_PAGES:
        try:
            # 방법 1: 다음 페이지 번호 링크 직접 클릭
            next_num = driver.find_element(By.XPATH,
                f"//a[normalize-space(text())='{page+1}']")
            next_num.click()
            print(f"\n  -> 페이지 {page+1}로 이동")
            time.sleep(3)
        except:
            try:
                # 방법 2: "다음" 버튼 클릭
                next_btn = driver.find_element(By.XPATH,
                    "//a[contains(text(),'다음')] | //a[contains(@class,'next')]")
                next_btn.click()
                time.sleep(3)
            except:
                print(f"\n  다음 페이지 없음. 종료.")
                break


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  완료 및 정리
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 임시 폴더가 비어있으면 삭제
try:
    remaining = glob.glob(os.path.join(TEMP_DL, "*"))
    if not remaining:
        shutil.rmtree(TEMP_DL, ignore_errors=True)
except:
    pass

print(f"\n{'='*50}")
print(f"  총 {download_count}건 다운로드 완료!")
print(f"  저장: {SAVE_DIR}")
print(f"{'='*50}")
