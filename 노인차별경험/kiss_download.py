"""
KISS PDF 자동 다운로드 - 통합 스크립트
검색어: 노인 차별경험

[사용법]
  1. 기존 Chrome 창을 모두 닫기
  2. python kiss_download.py 실행
  3. Chrome이 열리면 충남대 중앙도서관 로그인 -> KISS 검색결과 페이지 도달
  4. 검색결과 페이지가 표시되면 자동 다운로드 시작

[기능]
  - 다운로드 가능(pdfDown) 논문: PDF 자동 다운로드
  - 열람하기(openLink) 논문: 스킵 + CSV 기록
  - 모든 페이지 끝까지 순회
  - 파일명 형식: 001_2024_논문제목.pdf
  - 실시간 진행 상황 표시
"""
import os, time, glob, re, shutil, subprocess, sys, csv, json

# ── Windows 콘솔 인코딩 안전 출력 ──
_builtin_print = print

def safe_print(*args, **kwargs):
    """Windows cp949 콘솔에서도 안전하게 출력 (flush=True 강제)"""
    kwargs['flush'] = True
    try:
        _builtin_print(*args, **kwargs)
    except UnicodeEncodeError:
        text = " ".join(str(a) for a in args)
        kwargs.pop('end', None)
        kwargs.pop('sep', None)
        _builtin_print(text.encode('ascii', 'replace').decode('ascii'), **kwargs)

print = safe_print

import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  설정
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
SEARCH_URL = (
    "https://kiss-kstudy-com.libra.cnu.ac.kr/Search/Result"
    "?field=0&query=%EB%85%B8%EC%9D%B8+%EC%B0%A8%EB%B3%84%EA%B2%BD%ED%97%98&isDetail=N"
)
SAVE_DIR   = r"H:\1_1_1_byungsun\0_0_개인\크롤링\노인차별경험\PDF"
SKIP_LOG   = r"H:\1_1_1_byungsun\0_0_개인\크롤링\노인차별경험\스킵_열람하기.csv"
MAX_PAGES  = 20          # 충분히 크게 (마지막 페이지에서 자동 종료)
WAIT_SEC   = 5           # 다운로드 대기 시간(초)
DEBUG_PORT = 9222        # Chrome 원격 디버깅 포트

os.makedirs(SAVE_DIR, exist_ok=True)
TEMP_DL = os.path.join(SAVE_DIR, "_temp")
os.makedirs(TEMP_DL, exist_ok=True)

# Chrome 기본 다운로드 폴더 (fallback 확인용)
DEFAULT_DL = os.path.join(os.path.expanduser("~"), "Downloads")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  유틸리티 함수
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def sanitize(name):
    """파일명에 사용할 수 없는 문자를 제거"""
    name = re.sub(r'[\\/:*?"<>|\n\r\t]', '', name).strip()
    return name[:120] if len(name) > 120 else name


def wait_for_download(folder, timeout=30):
    """crdownload 파일이 사라질 때까지 대기 (다운로드 완료)"""
    end = time.time() + timeout
    while time.time() < end:
        if not glob.glob(os.path.join(folder, "*.crdownload")):
            time.sleep(1)
            return True
        time.sleep(1)
    return False


def find_new_files(folder, before_set, extensions=None):
    """다운로드 전후 파일 비교하여 새 파일 찾기"""
    after = set(glob.glob(os.path.join(folder, "*")))
    after = {f for f in after if not f.endswith(".crdownload")}
    new = after - before_set
    if extensions:
        new = {f for f in new if any(f.lower().endswith(e) for e in extensions)}
    return new


def snapshot_files(folder, extensions=None):
    """폴더의 현재 파일 목록 스냅샷"""
    files = set(glob.glob(os.path.join(folder, "*")))
    files = {f for f in files if not f.endswith(".crdownload")}
    if extensions:
        files = {f for f in files if any(f.lower().endswith(e) for e in extensions)}
    return files


def make_dst_path(count, year, title):
    """최종 저장 파일 경로 생성"""
    safe = sanitize(title)
    year_tag = f"_{year}" if year else ""
    dst = os.path.join(SAVE_DIR, f"{count:03d}{year_tag}_{safe}.pdf")
    if os.path.exists(dst):
        dst = os.path.join(SAVE_DIR, f"{count:03d}{year_tag}_{safe}_2.pdf")
    return dst


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  1단계: Chrome 디버깅 모드 실행
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print("=" * 60)
print("  KISS 학술논문 PDF 자동 다운로드")
print("=" * 60)
print()
print("  ** 기존 Chrome 창을 모두 닫아주세요! **")
print()

chrome_paths = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]
chrome_exe = next((p for p in chrome_paths if os.path.exists(p)), None)
if not chrome_exe:
    print("  Chrome을 찾을 수 없습니다.")
    sys.exit(1)

user_data = os.path.join(os.environ["TEMP"], "chrome_kiss_debug")

# Chrome Preferences 파일에 다운로드 설정 (Chrome 시작 전에 작성)
prefs_dir = os.path.join(user_data, "Default")
os.makedirs(prefs_dir, exist_ok=True)
prefs_path = os.path.join(prefs_dir, "Preferences")
prefs = {}
if os.path.exists(prefs_path):
    try:
        with open(prefs_path, "r", encoding="utf-8") as f:
            prefs = json.load(f)
    except:
        prefs = {}

# 다운로드 경로 설정
if "download" not in prefs:
    prefs["download"] = {}
prefs["download"]["default_directory"] = TEMP_DL.replace("\\", "/")
prefs["download"]["prompt_for_download"] = False
prefs["download"]["directory_upgrade"] = True

# PDF를 브라우저에서 열지 않고 바로 다운로드
if "plugins" not in prefs:
    prefs["plugins"] = {}
prefs["plugins"]["always_open_pdf_externally"] = True

with open(prefs_path, "w", encoding="utf-8") as f:
    json.dump(prefs, f)

print(f"  Chrome 디버깅 모드 시작 (포트: {DEBUG_PORT})")
subprocess.Popen([
    chrome_exe,
    f"--remote-debugging-port={DEBUG_PORT}",
    f"--user-data-dir={user_data}",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-popup-blocking",                          # 팝업 차단 비활성화
    "--disable-features=InsecureDownloadWarnings",       # 다운로드 경고 비활성화
    "--safebrowsing-disable-download-protection",        # 다운로드 보호 비활성화
    SEARCH_URL
])

print(f"  Chrome 로딩 대기 중... (5초)")
time.sleep(5)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  2단계: Selenium 연결
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
opts = Options()
opts.add_experimental_option("debuggerAddress", f"127.0.0.1:{DEBUG_PORT}")
driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=opts
)
wait = WebDriverWait(driver, 15)

print(f"  연결 성공! 현재 URL: {driver.current_url}")

# 페이지 로딩 완료 대기
for _ in range(30):
    try:
        if driver.execute_script("return document.readyState") == "complete":
            break
    except:
        pass
    time.sleep(1)
time.sleep(2)

# CDP: Browser 수준 다운로드 설정 (Page보다 더 안정적)
def set_cdp_download():
    """CDP로 다운로드 경로 설정 (여러 방법 시도)"""
    # 방법 1: Browser.setDownloadBehavior (최신)
    try:
        driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": TEMP_DL,
            "eventsEnabled": True
        })
        return "Browser.setDownloadBehavior"
    except:
        pass
    # 방법 2: Page.setDownloadBehavior (구버전)
    try:
        driver.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": TEMP_DL
        })
        return "Page.setDownloadBehavior"
    except:
        pass
    return None

cdp_method = set_cdp_download()
if cdp_method:
    print(f"  CDP 다운로드 설정: {cdp_method}")
else:
    print("  [경고] CDP 다운로드 설정 실패 - Preferences/requests 방식 사용")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  3단계: 검색결과 페이지 도착 대기
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def is_search_page():
    """현재 URL이 KISS 검색결과 페이지인지 확인"""
    try:
        url = driver.current_url.lower()
        return "search/result" in url and "kiss" in url
    except:
        return False

if not is_search_page():
    print()
    print("=" * 60)
    print("  로그인 또는 프록시 인증이 필요합니다.")
    print("  Chrome에서 충남대 중앙도서관 로그인 후")
    print("  KISS 검색결과 페이지로 이동해주세요.")
    print("  자동으로 감지하여 시작합니다...")
    print("=" * 60)

    for i in range(300):
        time.sleep(1)
        if is_search_page():
            print(f"\n  검색결과 페이지 도달! ({i+1}초 경과)")
            time.sleep(3)
            break
        if i % 30 == 0 and i > 0:
            print(f"  대기 중... ({i}초)")
    else:
        print("  대기 시간 초과 (5분). 종료.")
        sys.exit(1)

# 로그인 후 CDP 재설정
set_cdp_download()

# requests 세션 준비 (Selenium 쿠키 공유)
http_session = requests.Session()
http_session.verify = False


def sync_cookies_to_requests():
    """Selenium 브라우저의 쿠키를 requests 세션에 복사"""
    http_session.cookies.clear()
    try:
        # CDP로 모든 쿠키 가져오기 (HttpOnly 포함)
        cdp_cookies = driver.execute_cdp_cmd("Network.getAllCookies", {})
        for c in cdp_cookies.get("cookies", []):
            http_session.cookies.set(c["name"], c["value"], domain=c.get("domain", ""))
    except:
        # fallback: Selenium의 get_cookies (현재 도메인만)
        for c in driver.get_cookies():
            http_session.cookies.set(c["name"], c["value"], domain=c.get("domain", ""))
    # User-Agent도 Chrome과 동일하게
    try:
        ua = driver.execute_script("return navigator.userAgent")
        http_session.headers["User-Agent"] = ua
    except:
        pass


sync_cookies_to_requests()

print()
print("  다운로드를 시작합니다!")
print()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  4단계: 페이지별 다운로드 루프
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
download_count = 0
skip_count = 0
total_count = 0
fail_count = 0
skipped = []

for page in range(1, MAX_PAGES + 1):
    print()
    print("=" * 60)
    print(f"  [페이지 {page}]")
    print("=" * 60)
    time.sleep(3)

    # ── 요소 수집 ──
    buttons      = driver.find_elements(By.XPATH, "//button[contains(@onclick,'pdfDown')]")
    view_buttons = driver.find_elements(By.XPATH, "//button[contains(@onclick,'openLink')]")
    titles       = driver.find_elements(By.CSS_SELECTOR, "div.title a")
    if not titles:
        titles = driver.find_elements(By.XPATH,
            "//div[contains(@class,'tit')]//a | //p[contains(@class,'tit')]//a")
    years    = driver.find_elements(By.CSS_SELECTOR, "span.day")
    authors  = driver.find_elements(By.CSS_SELECTOR, "span.auth")
    info_divs = driver.find_elements(By.CSS_SELECTOR, "div.info")

    # article ID 추출 (pdfDown)
    article_ids = []
    for btn in buttons:
        try:
            onclick = btn.get_attribute("onclick") or ""
            m = re.search(r"pdfDown\(['\"](\d+)['\"]\)", onclick)
            if m:
                article_ids.append(m.group(1))
        except:
            pass

    # article ID 추출 (openLink = 열람하기)
    view_ids = []
    for btn in view_buttons:
        try:
            onclick = btn.get_attribute("onclick") or ""
            m = re.search(r"openLink\(['\"]oa['\"],\s*['\"](\d+)['\"]\)", onclick)
            if m:
                view_ids.append(m.group(1))
        except:
            pass

    # 텍스트 추출 (제목, 연도, 저자, 학술지)
    title_texts = []
    for t in titles:
        try:
            txt = t.text.strip() or t.get_attribute("textContent").strip()
            title_texts.append(txt)
        except:
            title_texts.append("")

    year_texts = []
    for y in years:
        try:
            year_texts.append(y.text.strip())
        except:
            year_texts.append("")

    author_texts = []
    for a in authors:
        try:
            author_texts.append(a.text.strip())
        except:
            author_texts.append("")

    journal_texts = []
    for info in info_divs:
        try:
            links = info.find_elements(By.TAG_NAME, "a")
            journal_texts.append(links[0].text.strip() if links else "")
        except:
            journal_texts.append("")

    # col_title ID로 각 논문의 article ID 매칭
    col_titles = driver.find_elements(By.CSS_SELECTOR, "div.col_title[id]")
    col_ids = []
    for ct in col_titles:
        try:
            col_ids.append(ct.get_attribute("id") or "")
        except:
            col_ids.append("")

    total_on_page = len(title_texts)
    print(f"  다운로드 가능: {len(article_ids)}건 | 열람하기: {len(view_ids)}건 | 총: {total_on_page}건")

    if total_on_page == 0:
        print("  논문 없음. 종료.")
        break

    pdf_id_set  = set(article_ids)
    view_id_set = set(view_ids)

    # ── 각 논문 처리 ──
    for idx in range(total_on_page):
        total_count += 1
        title_text   = title_texts[idx]   if idx < len(title_texts)   else ""
        year_text    = year_texts[idx]    if idx < len(year_texts)    else ""
        author_text  = author_texts[idx]  if idx < len(author_texts)  else ""
        journal_text = journal_texts[idx] if idx < len(journal_texts) else ""
        col_id       = col_ids[idx]       if idx < len(col_ids)       else ""

        if col_id in pdf_id_set:
            # ===== 다운로드 가능 논문 =====
            download_count += 1
            print(f"\n  [DL] [{download_count:03d}] ({year_text}) {title_text[:55]}")

            # (A) 다운로드 전 파일 스냅샷
            snap_temp    = snapshot_files(TEMP_DL)
            snap_default = snapshot_files(DEFAULT_DL)
            main_window  = driver.current_window_handle
            handles_before = set(driver.window_handles)

            # (B) pdfDown 호출
            try:
                driver.execute_script(f"pdfDown('{col_id}');")
            except Exception as e:
                print(f"       pdfDown 호출 실패: {e}")
                download_count -= 1
                fail_count += 1
                continue

            time.sleep(3)

            # (C) alert 처리
            try:
                alert = driver.switch_to.alert
                alert_msg = alert.text
                alert.accept()
                print(f"       알림: {alert_msg}")
                download_count -= 1
                fail_count += 1
                time.sleep(1)
                continue
            except:
                pass

            # (D) 새 탭/창 확인 -> requests로 직접 다운로드
            downloaded = False
            handles_after = set(driver.window_handles)
            new_handles = handles_after - handles_before

            if new_handles:
                new_h = list(new_handles)[0]
                driver.switch_to.window(new_h)
                time.sleep(3)
                pdf_url = driver.current_url
                print(f"       URL: {pdf_url[:80]}")

                # requests로 PDF 직접 다운로드 시도
                try:
                    sync_cookies_to_requests()
                    resp = http_session.get(pdf_url, stream=True, timeout=30)
                    content_type = resp.headers.get('content-type', '').lower()
                    content_len  = len(resp.content)

                    if resp.status_code == 200 and content_len > 5000:
                        dst = make_dst_path(download_count, year_text, title_text)
                        with open(dst, 'wb') as f:
                            f.write(resp.content)
                        print(f"       -> {os.path.basename(dst)}  ({content_len:,} bytes)")
                        downloaded = True
                    else:
                        print(f"       requests: status={resp.status_code}, size={content_len}, type={content_type}")
                except Exception as e:
                    print(f"       requests 다운로드 실패: {e}")

                # 새 탭 닫기
                try:
                    driver.close()
                except:
                    pass
                driver.switch_to.window(main_window)
                time.sleep(1)

            # (E) TEMP_DL 폴더에서 새 파일 확인
            if not downloaded:
                time.sleep(WAIT_SEC)
                wait_for_download(TEMP_DL, timeout=15)

                new_files = find_new_files(TEMP_DL, snap_temp)
                if new_files:
                    src = sorted(new_files, key=os.path.getctime)[-1]
                    dst = make_dst_path(download_count, year_text, title_text)
                    ext = os.path.splitext(src)[1]
                    if ext and ext.lower() != ".pdf":
                        dst = dst.replace(".pdf", ext)
                    shutil.move(src, dst)
                    print(f"       -> {os.path.basename(dst)}  (TEMP)")
                    downloaded = True

            # (F) Chrome 기본 Downloads 폴더 확인 (fallback)
            if not downloaded:
                new_default = find_new_files(DEFAULT_DL, snap_default)
                # 최근 10초 이내에 생성된 파일만
                recent = [f for f in new_default
                          if time.time() - os.path.getctime(f) < 15]
                if recent:
                    src = sorted(recent, key=os.path.getctime)[-1]
                    dst = make_dst_path(download_count, year_text, title_text)
                    shutil.move(src, dst)
                    print(f"       -> {os.path.basename(dst)}  (Downloads)")
                    downloaded = True

            if not downloaded:
                print(f"       -> 파일 없음 (유료논문 등)")
                download_count -= 1
                fail_count += 1

        elif col_id in view_id_set:
            # ===== 열람하기 (스킵) =====
            skip_count += 1
            print(f"  [SKIP] ({year_text}) {title_text[:55]}  [{author_text}]")
            skipped.append({
                "순번": total_count,
                "제목": title_text,
                "저자": author_text,
                "연도": year_text,
                "학술지": journal_text,
                "article_id": col_id
            })
        else:
            # ===== 분류 불가 (스킵 처리) =====
            skip_count += 1
            print(f"  [????] ({year_text}) {title_text[:55]}")
            skipped.append({
                "순번": total_count,
                "제목": title_text,
                "저자": author_text,
                "연도": year_text,
                "학술지": journal_text,
                "article_id": col_id
            })

    # 진행 상황 요약
    print(f"\n  [현재까지] 다운로드 {download_count}건 | 스킵 {skip_count}건 | 실패 {fail_count}건 | 총 {total_count}건")

    # ── 다음 페이지 이동 ──
    if page < MAX_PAGES:
        old_first_id = col_ids[0] if col_ids else ""
        moved = False

        # 방법 1: 페이지 번호 직접 클릭 (ActionChains)
        try:
            paging = driver.find_elements(By.XPATH,
                f"//ul[@id='pagination']//a[normalize-space(text())='{page+1}']")
            if paging:
                ActionChains(driver).move_to_element(paging[0]).click().perform()
                time.sleep(4)
                new_col = driver.find_elements(By.CSS_SELECTOR, "div.col_title[id]")
                if new_col and new_col[0].get_attribute("id") != old_first_id:
                    moved = True
                    print(f"\n  -> 페이지 {page+1} 이동 완료")
        except:
            pass

        # 방법 2: next 버튼 클릭
        if not moved:
            try:
                next_btn = driver.find_element(By.CSS_SELECTOR, "#pagination a#next")
                ActionChains(driver).move_to_element(next_btn).click().perform()
                time.sleep(4)
                new_col = driver.find_elements(By.CSS_SELECTOR, "div.col_title[id]")
                if new_col and new_col[0].get_attribute("id") != old_first_id:
                    moved = True
                    print(f"\n  -> 페이지 {page+1} 이동 완료 (next)")
            except:
                pass

        # 방법 3: 일반 click
        if not moved:
            try:
                paging2 = driver.find_elements(By.XPATH,
                    f"//a[normalize-space(text())='{page+1}']")
                if paging2:
                    paging2[0].click()
                    time.sleep(4)
                    new_col = driver.find_elements(By.CSS_SELECTOR, "div.col_title[id]")
                    if new_col and new_col[0].get_attribute("id") != old_first_id:
                        moved = True
                        print(f"\n  -> 페이지 {page+1} 이동 완료 (click)")
            except:
                pass

        if not moved:
            print(f"\n  마지막 페이지. 종료.")
            break

        # 페이지 이동 후 CDP 다운로드 설정 재적용
        set_cdp_download()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  5단계: 결과 저장 및 정리
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if skipped:
    with open(SKIP_LOG, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f,
            fieldnames=["순번", "제목", "저자", "연도", "학술지", "article_id"])
        writer.writeheader()
        writer.writerows(skipped)

# TEMP_DL 정리
try:
    remaining = glob.glob(os.path.join(TEMP_DL, "*"))
    if not remaining:
        shutil.rmtree(TEMP_DL, ignore_errors=True)
    else:
        print(f"\n  [참고] _temp 폴더에 {len(remaining)}개 파일 남아있음")
except:
    pass

print()
print("=" * 60)
print(f"  완료!")
print(f"  다운로드: {download_count}건")
print(f"  스킵(열람하기): {skip_count}건")
print(f"  실패: {fail_count}건")
print(f"  저장: {SAVE_DIR}")
if skipped:
    print(f"  스킵 로그: {SKIP_LOG}")
print("=" * 60)
