import argparse
import base64
import os
import random
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Optional

from playwright.sync_api import (
    Browser,
    BrowserContext,
    CDPSession,
    Locator,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

# ==========================================
# KONFIGURASI UTAMA
# ==========================================
CDP_URL = "http://127.0.0.1:9222"
PR_SOCIAL_URL = "https://pr.social"
SPEED_PROFILES = {
    "fast": {
        "scale": 0.25,
        "click_min": 0.10,
        "click_max": 0.25,
        "page_min": 0.25,
        "page_max": 0.50,
        "skip_min": 0.15,
        "skip_max": 0.35,
        "task_min": 1.0,
        "task_max": 2.0,
        "poll": 0.14,
    },
    "turbo": {
        "scale": 0.09,
        "click_min": 0.03,
        "click_max": 0.09,
        "page_min": 0.08,
        "page_max": 0.18,
        "skip_min": 0.06,
        "skip_max": 0.15,
        "task_min": 0.20,
        "task_max": 0.50,
        "poll": 0.07,
    },
}
ACTIVE_SPEED_NAME = "fast"
ACTIVE_SPEED = dict(SPEED_PROFILES["fast"])
DELAY_MIN = ACTIVE_SPEED["task_min"]
DELAY_MAX = ACTIVE_SPEED["task_max"]
ACTION_TIMEOUT = 12000      # timeout pencarian elemen (ms)
VERIFY_TIMEOUT = 22000      # timeout tunggu hasil verifikasi (ms)
COOLDOWN_POLL_SECONDS = 45  # interval tunggu saat cooldown / hourly limit
MAX_CONSECUTIVE_ERRORS = 5
DEBUG_DIR = Path(__file__).parent / "debug_logs"
PROOF_PATH = DEBUG_DIR / "last_follow_proof.png"

SOCIAL_DOMAINS = (
    "instagram.com",
    "instagr.am",
    "tiktok.com",
    "vm.tiktok.com",
    "vt.tiktok.com",
    "ok.ru",
    "odnoklassniki.ru",
    "max.ru",
    "web.max.ru",
)

SELECTORS = {
    "sidebar_tasks": [
        re.compile(r"^\s*tasks(\s+[\d,]+)?\s*$", re.IGNORECASE),
        re.compile(r"^\s*tugas(\s+[\d,]+)?\s*$", re.IGNORECASE),
    ],
    "network_all": [
        re.compile(r"^\s*all\s+networks(\s+[\d,]+)?\s*$", re.IGNORECASE),
    ],
    "network_instagram": [
        re.compile(r"^\s*instagram(\s+[\d,]+)?\s*$", re.IGNORECASE),
    ],
    "network_tiktok": [
        re.compile(r"^\s*tiktok(\s+[\d,]+)?\s*$", re.IGNORECASE),
    ],
    "network_ok": [
        re.compile(r"^\s*ok(\.ru)?(\s+[\d,]+)?\s*$", re.IGNORECASE),
    ],
    "network_max": [
        re.compile(r"^\s*max(\.ru)?(\s+[\d,]+)?\s*$", re.IGNORECASE),
    ],
    "follow_task_instagram": [
        re.compile(r"follow\s+on\s+instagram", re.IGNORECASE),
    ],
    "follow_task_tiktok": [
        re.compile(r"follow\s+on\s+tiktok", re.IGNORECASE),
    ],
    "task_ok": [
        re.compile(r"(follow|join|subscribe|add\s+friend|like|class)\s+on\s+ok(\.ru)?", re.IGNORECASE),
    ],
    "task_max": [
        re.compile(r"(follow|join|subscribe|open)(\s+(channel|group|chat))?\s+on\s+max(\.ru)?", re.IGNORECASE),
        re.compile(r"\bon\s+max(\.ru)?\b", re.IGNORECASE),
    ],
    "follow_task_any": [
        re.compile(r"follow\s+on\s+(instagram|tiktok)", re.IGNORECASE),
        re.compile(r"(follow|join|subscribe|add\s+friend|like|class)\s+on\s+ok(\.ru)?", re.IGNORECASE),
        re.compile(r"(follow|join|subscribe|open)(\s+(channel|group|chat))?\s+on\s+max(\.ru)?", re.IGNORECASE),
    ],
    "start_task": [
        re.compile(r"^\s*start(\s*[·•\-]\s*\$\d[\d.,]*|\s+task)?\s*$", re.IGNORECASE),
        re.compile(r"^\s*start\b", re.IGNORECASE),
        re.compile(r"^\s*mulai\b", re.IGNORECASE),
    ],
    "continue_task": [
        re.compile(r"^\s*continue\s*$", re.IGNORECASE),
    ],
    "cancel_task": [
        re.compile(r"^\s*cancel(\s+this)?(\s+task)?\??\s*$", re.IGNORECASE),
    ],
    "confirm_cancel": [
        re.compile(r"^\s*yes,\s*cancel\s*it\s*$", re.IGNORECASE),
        re.compile(r"yes,\s*cancel|confirm\s*cancel", re.IGNORECASE),
    ],
    "link_broken_btn": [
        re.compile(r"^\s*link\s+does\s+not\s+work\s*$", re.IGNORECASE),
        re.compile(r"link\s+does\s+not\s+work|broken\s+link|report\s+broken", re.IGNORECASE),
    ],
    "confirm_broken": [
        re.compile(r"^\s*report\s+the\s+link\s*$", re.IGNORECASE),
        re.compile(r"report\s+the\s+link|^\s*(yes|yes,\s*.*|confirm|report|send)\s*$", re.IGNORECASE),
    ],
    "open_profile_label": re.compile(
        r"open\s+the\s+(profile|group|page|post|photo|video|channel|chat|link)\s+and\s+(follow|join|subscribe|like|class)",
        re.IGNORECASE,
    ),
    "all_places_taken": re.compile(
        r"all\s+places\s+are\s+taken|someone\s+took\s+the\s+last\s+place",
        re.IGNORECASE,
    ),
    "link_locked_hint": re.compile(
        r"the\s+link\s+opens\s+after\s+you\s+start",
        re.IGNORECASE,
    ),
    "cooldown_checking": re.compile(
        r"your\s+(follows|likes)\s+are\s+being\s+checked|please\s+wait\s+a\s+few\s+minutes",
        re.IGNORECASE,
    ),
    "hourly_limit_hint": re.compile(
        r"hourly\s+limit\s+reached|a\s+break\s+to\s+keep\s+your\s+accounts\s+safe",
        re.IGNORECASE,
    ),
    "task_in_progress": re.compile(
        r"task\s+in\s+progress|you\s+have\s+another\s+task\s+in\s+progress",
        re.IGNORECASE,
    ),
    "check_follow": [
        re.compile(r"^\s*check\s+my\s+(follow|like|join|subscription|class)\s*$", re.IGNORECASE),
        re.compile(r"check\s+(my\s+)?(follow|like|join|subscri\w+|class)|periksa\s+(follow|like)\s+saya", re.IGNORECASE),
    ],
    "check_again": [
        re.compile(r"^\s*check\s+again\s*$", re.IGNORECASE),
    ],
    "upload_screenshot_btn": [
        re.compile(r"upload|choose\s+(file|screenshot)|add\s+a?\s*screenshot|attach|select\s+file|paste.*screenshot|ctrl\s*\+\s*v", re.IGNORECASE),
    ],
    "submit_proof": [
        re.compile(r"^\s*(send\s+for\s+p?review|submit(\s+screenshot|\s+proof|\s+for\s+p?review)?|send(\s+proof)?|confirm(\s+(follow|like|join))?|check\s+task|done|kirim)\s*$", re.IGNORECASE),
        re.compile(r"send\s+for\s+p?review|submit(\s+screenshot|\s+proof)?|confirm\s+my\s+(follow|like|join)", re.IGNORECASE),
    ],
    "next_task": [
        re.compile(r"^\s*next\s+task(\s*[→➔>])?\s*$", re.IGNORECASE),
        re.compile(r"next\s+task|new\s+task|tugas\s+baru|tugas\s+berikutnya", re.IGNORECASE),
    ],
    "skip_task": [
        re.compile(r"^\s*skip(\s+task)?\s*$", re.IGNORECASE),
        re.compile(r"skip|lewati", re.IGNORECASE),
    ],
    "no_tasks": re.compile(
        r"no\s+(more\s+)?tasks(\s+(on\s+\w+\s+)?(right\s+now|available))?|all\s+tasks\s+(are\s+)?(done|completed)|tidak\s+ada\s+tugas|tugas\s+(sudah\s+)?habis",
        re.IGNORECASE,
    ),
    "network_not_linked": re.compile(
        r"not\s+linked\s+yet|link\s+one\s+in\s+your\s+profile\s+first",
        re.IGNORECASE,
    ),
    "link_divider_label": re.compile(
        r"link\s+an\s+account\s+to\s+open",
        re.IGNORECASE,
    ),
    "ig_follow": re.compile(r"^\s*(follow|ikuti|follow\s+back|ikuti\s+balik)\s*$", re.IGNORECASE),
    "ig_following": re.compile(r"^\s*(following|mengikuti|requested|diminta)\s*$", re.IGNORECASE),
    "ig_action_blocked": re.compile(
        r"try\s+again\s+later|we\s+limit\s+how\s+often\s+you\s+can\s+do\s+certain\s+things|coba\s+lagi\s+nanti|kami\s+membatasi\s+seberapa\s+sering",
        re.IGNORECASE,
    ),
    "ig_unavailable": re.compile(
        r"sorry,\s+this\s+page\s+isn't\s+available|maaf,\s+halaman\s+ini\s+tidak\s+tersedia",
        re.IGNORECASE,
    ),
    "tt_follow": re.compile(r"^\s*(follow|ikuti|follow\s+back|ikuti\s+balik)\s*$", re.IGNORECASE),
    "tt_following": re.compile(r"^\s*(following|mengikuti|friends|teman|requested|diminta)\s*$", re.IGNORECASE),
    "tt_action_blocked": re.compile(
        r"you're\s+following\s+too\s+fast|terlalu\s+cepat\s+mengikuti|too\s+many\s+attempts",
        re.IGNORECASE,
    ),
    "tt_unavailable": re.compile(
        r"couldn't\s+find\s+this\s+account|account\s+not\s+found|tidak\s+dapat\s+menemukan\s+akun\s+ini|page\s+not\s+available",
        re.IGNORECASE,
    ),
    "ok_follow": re.compile(
        r"^\s*(join|follow|subscribe|add\s+(to\s+)?friends?|присоединиться|вступить|подписаться|добавить\s+в\s+друзья|gabung|ikuti)\s*$",
        re.IGNORECASE,
    ),
    "ok_following": re.compile(
        r"^\s*(in\s+group|joined|subscribed|following|friends?|request\s+sent|вы\s+в\s+группе|в\s+группе|вы\s+подписаны|подписка\s+оформлена|в\s+друзьях|запрос\s+отправлен|отписаться)\s*$",
        re.IGNORECASE,
    ),
    "ok_like": re.compile(
        r"^\s*(class!?|класс!?|like|suka)(\s+\d[\d\s.,kKmM]*)?\s*$",
        re.IGNORECASE,
    ),
    "ok_unavailable": re.compile(
        r"this\s+page\s+does\s+not\s+exist|but\s+you\s+will\s+find\s+many\s+others|"
        r"такой\s+страницы\s+нет|страница\s+не\s+найдена|page\s+not\s+found|"
        r"group\s+is\s+blocked|группа\s+заблокирована|профиль\s+удален|profile\s+is\s+deleted|"
        r"access\s+is\s+restricted|доступ\s+ограничен|user\s+not\s+found|пользователь\s+не\s+найден",
        re.IGNORECASE,
    ),
    # MAX (web.max.ru / max.ru)
    "max_open_channel": [
        re.compile(
            r"^\s*(open\s+(the\s+)?(channel|group|chat|in\s+web|in\s+browser|in\s+max)|"
            r"view\s+(in\s+web|channel)|preview\s+channel|"
            r"открыть\s+(канал|группу|чат|в\s+веб|в\s+браузере|в\s+max)|"
            r"перейти\s+(в\s+)?(канал|группу|чат)|"
            r"buka\s+(saluran(nya)?|channel|grup|di\s+web))\s*$",
            re.IGNORECASE,
        ),
        re.compile(
            r"(open\s+(the\s+)?(channel|group|chat|in\s+web)|"
            r"открыть\s+(канал|группу|чат|в\s+веб)|"
            r"перейти\s+в\s+канал|buka\s+saluran)",
            re.IGNORECASE,
        ),
    ],
    "max_join": re.compile(
        r"^\s*(join(\s+(channel|group|chat))?|subscribe|follow|"
        r"подписаться(\s+на\s+канал)?|вступить(\s+в\s+(группу|канал|чат))?|присоединиться|"
        r"gabung(\s+(saluran|grup|channel))?|bergabung|ikuti)\s*$",
        re.IGNORECASE,
    ),
    "max_joined": re.compile(
        r"^\s*(joined|subscribed|following|mute|unmute|leave(\s+(channel|group|chat))?|unsubscribe|unfollow|"
        r"вы\s+подписаны|подписка\s+оформлена|отписаться|выйти(\s+из\s+(канала|группы|чата))?|"
        r"убрать\s+звук|включить\s+звук|отключить\s+уведомления|включить\s+уведомления|обсудить|"
        r"bisukan|keluar|berhenti\s+mengikuti|sudah\s+bergabung)\s*$",
        re.IGNORECASE,
    ),
    "max_unavailable": re.compile(
        r"(channel|group|chat|page|user)\s+not\s+found|invite\s+link\s+(is\s+)?(expired|invalid)|"
        r"link\s+(has\s+)?expired|does\s+not\s+exist|unavailable|"
        r"канал\s+не\s+найден|группа\s+не\s+найдена|чат\s+не\s+найден|страница\s+не\s+найдена|"
        r"ссылка\s+(недействительна|устарела)|не\s+найдено|удален|заблокирован",
        re.IGNORECASE,
    ),
    "max_login_hint": re.compile(
        r"log\s*in\s+to\s+max|sign\s*in\s+to\s+max|enter\s+(your\s+)?phone\s+number|scan\s+qr|"
        r"войти\s+в\s+max|вход\s+в\s+max|введите\s+номер\s+телефона|отсканируйте\s+qr",
        re.IGNORECASE,
    ),
    "network_error_page": re.compile(
        r"this\s+site\s+can['’]t\s+be\s+reached|err_name_not_resolved|err_connection|no\s+internet|situs\s+ini\s+tidak\s+dapat\s+dijangkau",
        re.IGNORECASE,
    ),
}


def log(msg: str) -> None:
    timestamp = time.strftime("%H:%M:%S")
    print(f"[{timestamp}] {msg}", flush=True)


def configure_speed(mode: str) -> None:
    """Atur profil kecepatan aktif ('fast' atau 'turbo')."""
    global ACTIVE_SPEED_NAME, ACTIVE_SPEED
    chosen = mode if mode in SPEED_PROFILES else "fast"
    ACTIVE_SPEED_NAME = chosen
    ACTIVE_SPEED = dict(SPEED_PROFILES[chosen])


def interruptible_sleep(seconds: float) -> None:
    """Sleep dalam potongan kecil agar Ctrl+C langsung menghentikan script seketika."""
    if seconds <= 0:
        return
    end_time = time.time() + seconds
    while time.time() < end_time:
        remaining = end_time - time.time()
        time.sleep(min(0.25, max(0.0, remaining)))


def poll_sleep() -> None:
    interruptible_sleep(ACTIVE_SPEED["poll"])


def click_delay() -> None:
    interruptible_sleep(random.uniform(ACTIVE_SPEED["click_min"], ACTIVE_SPEED["click_max"]))


def page_delay() -> None:
    interruptible_sleep(random.uniform(ACTIVE_SPEED["page_min"], ACTIVE_SPEED["page_max"]))


def skip_delay() -> None:
    interruptible_sleep(random.uniform(ACTIVE_SPEED["skip_min"], ACTIVE_SPEED["skip_max"]))


def human_delay(min_s: float = 1.2, max_s: float = 2.5, raw: bool = False) -> None:
    if raw:
        interruptible_sleep(random.uniform(min_s, max_s))
        return
    scale = ACTIVE_SPEED["scale"]
    lo = max(0.03, min_s * scale)
    hi = max(lo + 0.02, max_s * scale)
    interruptible_sleep(random.uniform(lo, hi))


def is_social_url(url: str) -> bool:
    u = url.lower()
    return any(domain in u for domain in SOCIAL_DOMAINS)


def detect_platform(url: str, fallback_platform: str = "unknown") -> str:
    u = url.lower()
    if "max.ru" in u:
        return "max"
    if "tiktok.com" in u:
        return "tiktok"
    if "instagram.com" in u or "instagr.am" in u:
        return "instagram"
    if "ok.ru" in u or "odnoklassniki.ru" in u:
        return "ok"
    return fallback_platform


# ==========================================
# CIRCUIT BREAKER (EN/ID/RU)
# ==========================================
# Bila tanda pembatasan/checkpoint/captcha muncul, bot berhenti total --
# tidak pindah jaringan dan tidak memaksa lanjut. Ini pengaman akun,
# bukan jaminan akun bebas pembatasan.
CIRCUIT_BREAKER_URL_FRAGMENTS = (
    "/challenge/",
    "/checkpoint/",
    "/captcha",
    "/accounts/suspended",
    "/accounts/disabled",
    "suspicious",
    "/verify_identity",
    "/two_factor",
)
CIRCUIT_BREAKER_TEXT = re.compile(
    r"try\s+again\s+later|we\s+limit\s+how\s+often|action\s+blocked|"
    r"your\s+account\s+has\s+been\s+(temporarily\s+)?(blocked|restricted|suspended|disabled)|"
    r"suspicious\s+activity|confirm\s+it'?s\s+you|security\s+check|"
    r"you'?re\s+following\s+too\s+fast|too\s+many\s+attempts|"
    # Bahasa Indonesia
    r"coba\s+lagi\s+nanti|kami\s+membatasi\s+seberapa\s+sering|"
    r"akun\s+(anda|kamu)\s+(telah\s+)?(dibatasi|diblokir|dinonaktifkan)|"
    r"aktivitas\s+mencurigakan|pemeriksaan\s+keamanan|terlalu\s+cepat\s+mengikuti|"
    # Русский
    r"попробуйте\s+позже|мы\s+ограничиваем|подозрительная\s+активность|"
    r"проверка\s+безопасности|доступ\s+ограничен|"
    r"аккаунт\s+(временно\s+)?(заблокирован|ограничен)|слишком\s+много\s+попыток",
    re.IGNORECASE,
)


def detect_circuit_breaker(page: Page) -> Optional[str]:
    """Kembalikan alasan berhenti bila halaman menunjukkan pembatasan/checkpoint."""
    try:
        url = page.url.lower()
    except Exception:
        return None
    for frag in CIRCUIT_BREAKER_URL_FRAGMENTS:
        if frag in url:
            return f"URL mengandung '{frag}': {page.url}"
    try:
        body = page.locator("body").inner_text(timeout=500)
    except Exception:
        return None
    match = CIRCUIT_BREAKER_TEXT.search(body or "")
    if match:
        return f"teks pembatasan terdeteksi: {match.group(0)!r}"
    return None


def connect_over_cdp_compat(playwright, endpoint: str) -> Browser:
    """connect_over_cdp dengan no_defaults=True bila Playwright mendukungnya.

    no_defaults mencegah Playwright mengubah pengaturan download/viewport
    bawaan Chrome yang sudah login (penting di Chrome HP). Playwright lama
    belum punya parameter ini, jadi fallback tanpa parameter tersebut.
    """
    try:
        return playwright.chromium.connect_over_cdp(
            endpoint, no_defaults=True, timeout=15000
        )
    except TypeError:
        return playwright.chromium.connect_over_cdp(endpoint, timeout=15000)


def is_browser_network_error(page: Page) -> bool:
    if page.url.lower().startswith("chrome-error://"):
        return True
    try:
        body = page.locator("body").inner_text(timeout=600)
        return bool(SELECTORS["network_error_page"].search(body))
    except Exception:
        return False


def bring_to_front_cdp(page: Page) -> None:
    """Fokuskan tab langsung lewat Playwright native CDP tanpa overhead buka/tutup session CDP baru."""
    try:
        page.bring_to_front()
    except Exception:
        try:
            cdp: CDPSession = page.context.new_cdp_session(page)
            cdp.send("Page.bringToFront")
            cdp.detach()
        except Exception:
            pass


def save_debug_snapshot(page: Page, label: str, dump_open_profile_html: bool = False) -> None:
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    safe_label = re.sub(r"[^a-zA-Z0-9_-]", "_", label)
    img_path = DEBUG_DIR / f"{ts}_{safe_label}.png"
    try:
        page.screenshot(path=str(img_path), full_page=False)
        log(f"Screenshot debug disimpan: {img_path}")
    except Exception as exc:
        log(f"Gagal simpan screenshot debug: {exc}")

    if dump_open_profile_html:
        try:
            lbl = page.get_by_text(SELECTORS["open_profile_label"]).first
            if lbl.is_visible(timeout=500):
                html = lbl.locator("xpath=../../..").evaluate("el => el.outerHTML")
                html_path = DEBUG_DIR / f"{ts}_{safe_label}_panel.html"
                html_path.write_text(html, encoding="utf-8")
                log(f"HTML debug panel disimpan: {html_path}")
        except Exception:
            pass


def safe_click(locator: Locator, timeout_ms: int = 8000, allow_force: bool = True) -> bool:
    """Klik elemen secara aman dengan batas waktu agar tidak menggantung 30 detik."""
    try:
        locator.scroll_into_view_if_needed(timeout=3000)
    except Exception:
        pass
    click_delay()
    try:
        locator.click(timeout=timeout_ms)
        return True
    except Exception:
        if allow_force:
            try:
                locator.click(force=True, timeout=4000)
                return True
            except Exception:
                return False
        return False


def find_clickable_by_patterns(
    page: Page,
    patterns: list[re.Pattern],
    timeout_ms: int = 3000,
    extra_css: Optional[list[str]] = None,
    scope: Optional[Locator] = None,
) -> Optional[Locator]:
    root = scope if scope is not None else page
    deadline = time.time() + (timeout_ms / 1000.0)

    def _is_actionable(item: Locator) -> bool:
        try:
            if not item.is_visible() or not item.is_enabled():
                return False
            if (item.get_attribute("aria-disabled") or "").lower() == "true":
                return False
            return True
        except Exception:
            return False

    while True:
        for pat in patterns:
            for role in ("button", "link"):
                loc = root.get_by_role(role, name=pat)
                try:
                    count = loc.count()
                    for i in range(count):
                        item = loc.nth(i)
                        if _is_actionable(item):
                            return item
                except Exception:
                    pass

        for pat in patterns:
            loc = root.locator("button, a, [role='button'], li, .btn, span, div").filter(has_text=pat)
            try:
                count = loc.count()
                for i in range(min(count, 40) - 1, -1, -1):
                    item = loc.nth(i)
                    if _is_actionable(item):
                        box = item.bounding_box()
                        if box and box["width"] < 600 and box["height"] < 140:
                            return item
            except Exception:
                pass

        if extra_css:
            for css in extra_css:
                loc = root.locator(css)
                try:
                    count = loc.count()
                    for i in range(count):
                        item = loc.nth(i)
                        if _is_actionable(item):
                            return item
                except Exception:
                    pass

        if time.time() >= deadline:
            return None
        poll_sleep()


def get_or_open_pr_social_page(context: BrowserContext) -> Page:
    for page in context.pages:
        if "pr.social" in page.url.lower():
            bring_to_front_cdp(page)
            return page

    page = context.new_page()
    page.goto(PR_SOCIAL_URL, wait_until="domcontentloaded", timeout=30000)
    bring_to_front_cdp(page)
    return page


def ensure_logged_in(page: Page) -> None:
    url_lower = page.url.lower()
    if any(k in url_lower for k in ("login", "signin", "auth", "register")):
        log("Terdeteksi halaman login pr.social. Silakan login manual di Chrome lalu tekan Enter di terminal...")
        input()
        page.wait_for_load_state("domcontentloaded")


def is_on_tasks_view(page: Page) -> bool:
    if "/task" in page.url.lower():
        return True
    try:
        if page.get_by_text(SELECTORS["open_profile_label"]).first.is_visible(timeout=800):
            return True
    except Exception:
        pass
    if (
        find_clickable_by_patterns(page, SELECTORS["start_task"], timeout_ms=800)
        or find_clickable_by_patterns(page, SELECTORS["check_follow"], timeout_ms=800)
        or find_clickable_by_patterns(page, SELECTORS["next_task"], timeout_ms=800)
        or find_clickable_by_patterns(page, SELECTORS["continue_task"], timeout_ms=800)
    ):
        return True
    return False


def is_follow_check_cooldown(page: Page) -> bool:
    try:
        return page.get_by_text(SELECTORS["cooldown_checking"]).first.is_visible(timeout=150)
    except Exception:
        return False


def is_all_places_taken(page: Page) -> bool:
    try:
        return page.get_by_text(SELECTORS["all_places_taken"]).first.is_visible(timeout=150)
    except Exception:
        return False


def has_hourly_limit_banner(page: Page) -> bool:
    try:
        return page.get_by_text(SELECTORS["hourly_limit_hint"]).first.is_visible(timeout=150)
    except Exception:
        return False


def needs_screenshot_proof(page: Page) -> bool:
    """Cek cepat apakah tugas aktif membutuhkan bukti screenshot ('Add a screenshot' / paste Ctrl+V / Send for review)."""
    try:
        if page.locator("input[type='file']").count() > 0:
            return True
        if page.get_by_text(
            re.compile(r"add\s+a\s+screenshot|upload\s+screenshot|paste.*screenshot|ctrl\s*\+\s*v|send\s+for\s+p?review", re.IGNORECASE)
        ).first.is_visible(timeout=150):
            return True
    except Exception:
        pass
    return False


def detect_right_panel_task(page: Page) -> tuple[str, str]:
    """
    Deteksi (platform, action) dari panel kanan pr.social sebelum membuka tab target.
    platform: 'max' | 'ok' | 'instagram' | 'tiktok' | 'unknown'
    action: 'follow' | 'like' | 'unknown'
    """
    try:
        checks = (
            ("max", "follow", re.compile(r"(follow|join|subscribe|open)(\s+(channel|group|chat))?\s+on\s+max(\.ru)?|\bon\s+max(\.ru)?\b", re.IGNORECASE)),
            ("ok", "like", re.compile(r"(like|class)\s+on\s+ok(\.ru)?", re.IGNORECASE)),
            ("ok", "follow", re.compile(r"(follow|join|subscribe|add\s+friend)\s+on\s+ok(\.ru)?", re.IGNORECASE)),
            ("tiktok", "like", re.compile(r"like\s+on\s+tiktok", re.IGNORECASE)),
            ("tiktok", "follow", re.compile(r"follow\s+on\s+tiktok", re.IGNORECASE)),
            ("instagram", "like", re.compile(r"like\s+on\s+instagram", re.IGNORECASE)),
            ("instagram", "follow", re.compile(r"follow\s+on\s+instagram", re.IGNORECASE)),
        )
        for plat, act, regex in checks:
            loc = page.get_by_text(regex)
            for i in range(loc.count()):
                el = loc.nth(i)
                if el.is_visible():
                    box = el.bounding_box()
                    if box and box["x"] > 600:
                        return (plat, act)
    except Exception:
        pass

    # Cek link langsung ke max.ru di panel kanan
    try:
        max_link = page.locator("a[href*='max.ru' i]").first
        if max_link.is_visible(timeout=150):
            return ("max", "follow")
    except Exception:
        pass

    # Fallback action dari teks instruksi kotak panel kanan
    try:
        if page.get_by_text(re.compile(r"open\s+the\s+(post|photo|video)\s+and\s+(like|class)|check\s+my\s+like", re.IGNORECASE)).first.is_visible(timeout=250):
            return ("unknown", "like")
        if page.get_by_text(re.compile(r"open\s+the\s+(profile|group|page|channel|chat)\s+and\s+(follow|join|subscribe)|check\s+my\s+(follow|join)", re.IGNORECASE)).first.is_visible(timeout=250):
            return ("unknown", "follow")
    except Exception:
        pass

    return ("unknown", "unknown")


def detect_right_panel_platform(page: Page) -> str:
    return detect_right_panel_task(page)[0]


def get_in_progress_banner_text(page: Page) -> str:
    try:
        lbl = page.get_by_text(re.compile(r"^\s*task\s+in\s+progress\s*$", re.IGNORECASE)).first
        if lbl.is_visible(timeout=500):
            return " ".join((lbl.locator("xpath=../..").inner_text(timeout=500) or "").split())
    except Exception:
        pass
    return ""


def is_non_follow_panel_active(page: Page) -> bool:
    """
    Cek apakah panel kanan sedang membuka tugas yang TIDAK didukung:
    - Like on Instagram / Like on TikTok -> tidak didukung (kembalikan True).
    - MAX (Follow/Join), OK (Follow/Like), Follow on IG, Follow on TikTok -> DIDUKUNG (kembalikan False).
    """
    plat, act = detect_right_panel_task(page)
    if plat == "max":
        return False
    if plat == "ok" and act in ("like", "follow"):
        return False
    if plat in ("instagram", "tiktok") and act == "like":
        return True
    if plat == "unknown" and act == "like":
        try:
            if page.get_by_text(re.compile(r"\bon\s+ok(\.ru)?\b", re.IGNORECASE)).first.is_visible(timeout=200):
                return False
        except Exception:
            pass
        return True
    return False


def cancel_active_task_completely(page: Page) -> bool:
    """Batalkan tugas aktif 2 tahap: klik Cancel -> klik 'Yes, cancel it'."""
    bring_to_front_cdp(page)

    cont_btn = find_clickable_by_patterns(page, SELECTORS["continue_task"], timeout_ms=1200)
    if cont_btn:
        log("Membuka tugas aktif ('Continue') untuk dibatalkan...")
        cont_btn.scroll_into_view_if_needed()
        cont_btn.click()
        human_delay(1.0, 1.8)

    yes_btn = find_clickable_by_patterns(page, SELECTORS["confirm_cancel"], timeout_ms=1000)
    if yes_btn:
        log("Klik konfirmasi 'Yes, cancel it'...")
        yes_btn.scroll_into_view_if_needed()
        yes_btn.click()
        human_delay(1.2, 2.0)
        return True

    cancel_btn = find_clickable_by_patterns(page, SELECTORS["cancel_task"], timeout_ms=3000)
    if cancel_btn:
        log("Klik 'Cancel' pada tugas aktif...")
        cancel_btn.scroll_into_view_if_needed()
        cancel_btn.click()
        human_delay(0.8, 1.5)

        yes_btn = find_clickable_by_patterns(page, SELECTORS["confirm_cancel"], timeout_ms=3500)
        if yes_btn:
            log("Klik konfirmasi 'Yes, cancel it'...")
            yes_btn.scroll_into_view_if_needed()
            yes_btn.click()
            human_delay(1.2, 2.0)
        return True

    return False


def handle_task_in_progress_banner(page: Page) -> str:
    banner_text = get_in_progress_banner_text(page)
    has_warning = False
    try:
        has_warning = page.get_by_text(SELECTORS["task_in_progress"]).first.is_visible(timeout=500)
    except Exception:
        pass

    if not banner_text and not has_warning:
        return "none"

    if re.search(r"\blike\s+on\s+(instagram|tiktok)\b", banner_text, re.IGNORECASE):
        log(f"Terdeteksi tugas Like IG/TikTok nyangkut ({banner_text}). Membatalkan otomatis...")
        if cancel_active_task_completely(page):
            return "cancelled_non_follow"

    cont_btn = find_clickable_by_patterns(page, SELECTORS["continue_task"], timeout_ms=2500)
    if cont_btn:
        log("Terdeteksi 'Task in progress' -> klik tombol 'Continue'...")
        cont_btn.scroll_into_view_if_needed()
        cont_btn.click()
        human_delay(1.2, 2.0)

        if is_non_follow_panel_active(page):
            log("Tugas yang terbuka ternyata tugas Like IG/TikTok (tidak didukung). Membatalkan otomatis...")
            cancel_active_task_completely(page)
            return "cancelled_non_follow"
        return "resumed_follow"

    return "none"


def select_follow_type_filter(page: Page) -> None:
    try:
        type_select = page.locator("select").first
        if type_select.is_visible(timeout=800):
            options = type_select.locator("option").all_inner_texts()
            for opt in options:
                if re.search(r"follow", opt, re.IGNORECASE):
                    type_select.select_option(label=opt)
                    log(f"Filter Type diatur ke '{opt.strip()}'.")
                    human_delay(0.8, 1.4)
                    return
    except Exception:
        pass

    try:
        type_box = page.locator("div, button").filter(has_text=re.compile(r"^\s*Type\s+All\s*$", re.IGNORECASE)).last
        if type_box.is_visible(timeout=800):
            type_box.click()
            human_delay(0.4, 0.8)
            follow_opt = page.locator("li, div, button, [role='option']").filter(
                has_text=re.compile(r"^\s*follows?\s*$", re.IGNORECASE)
            ).first
            if follow_opt.is_visible(timeout=1500):
                follow_opt.click()
                log("Filter Type diatur ke 'Follow'.")
                human_delay(0.8, 1.4)
                return
            page.keyboard.press("Escape")
    except Exception:
        pass


def is_network_not_linked(page: Page) -> bool:
    """Cek apakah halaman jaringan yang dipilih belum ditautkan ('Not linked yet')."""
    try:
        return page.get_by_text(SELECTORS["network_not_linked"]).first.is_visible(timeout=150)
    except Exception:
        return False


def _find_linked_network_button(page: Page, network: str, timeout_ms: int = 800) -> Optional[Locator]:
    """
    Cari tombol jaringan di kolom Networks.
    Untuk selain 'all', abaikan tombol yang berada di bawah garis 'LINK AN ACCOUNT TO OPEN' (terkunci/belum linked).
    """
    key = f"network_{network}"
    if key not in SELECTORS:
        return None

    divider_y: Optional[float] = None
    if network != "all":
        try:
            div = page.get_by_text(SELECTORS["link_divider_label"]).first
            if div.is_visible(timeout=150):
                dbox = div.bounding_box()
                if dbox:
                    divider_y = dbox["y"]
        except Exception:
            pass

    deadline = time.time() + (timeout_ms / 1000.0)
    while True:
        for pat in SELECTORS[key]:
            loc = page.locator("button, a, [role='button'], li, div").filter(has_text=pat)
            try:
                count = loc.count()
                for i in range(min(count, 40) - 1, -1, -1):
                    item = loc.nth(i)
                    if not item.is_visible():
                        continue
                    box = item.bounding_box()
                    if not box or box["width"] > 360 or box["height"] > 80:
                        continue
                    if divider_y is not None and box["y"] > divider_y:
                        continue
                    return item
            except Exception:
                pass

        if time.time() >= deadline:
            return None
        poll_sleep()


def get_network_task_count(page: Page, network: str) -> int:
    """Baca jumlah tugas dari jaringan yang SUDAH LINKED (mendukung format angka dengan koma, misal '2,395')."""
    btn = _find_linked_network_button(page, network, timeout_ms=1200)
    if not btn:
        return 0
    try:
        txt = " ".join((btn.inner_text(timeout=500) or "").split())
        m = re.search(r"([\d,]+)", txt)
        if not m:
            return 1
        return int(m.group(1).replace(",", ""))
    except Exception:
        return 0


def select_all_type_filter(page: Page) -> None:
    """Kembalikan dropdown 'Type' ke 'All' (penting untuk OK.ru agar tugas Like & Follow sama-sama tampil)."""
    try:
        type_select = page.locator("select").first
        if type_select.is_visible(timeout=600):
            options = type_select.locator("option").all_inner_texts()
            for opt in options:
                if re.search(r"^\s*all\s*$", opt, re.IGNORECASE):
                    type_select.select_option(label=opt)
                    return
    except Exception:
        pass


def select_network_filter(page: Page, network: str) -> bool:
    btn = _find_linked_network_button(page, network, timeout_ms=2500)
    if btn:
        try:
            btn.scroll_into_view_if_needed()
            btn.click()
            label = {"all": "All networks", "instagram": "Instagram", "tiktok": "TikTok", "ok": "OK", "max": "MAX"}[network]
            log(f"Filter jaringan diatur ke '{label}'.")
            human_delay(1.0, 1.8)
            if is_network_not_linked(page):
                log(f"Jaringan '{label}' belum ditautkan (Not linked yet).")
                return False
            if network in ("instagram", "tiktok"):
                select_follow_type_filter(page)
            else:
                select_all_type_filter(page)
            return True
        except Exception:
            pass
    return False


def open_tasks_and_apply_filter(page: Page, network_mode: str) -> None:
    if not is_on_tasks_view(page):
        log("Mencari menu 'Tasks' di sidebar...")
        sidebar = page.locator("aside, nav, [class*='sidebar' i], [role='navigation']")
        tasks_btn: Optional[Locator] = None
        try:
            if sidebar.count() > 0:
                tasks_btn = find_clickable_by_patterns(
                    page,
                    SELECTORS["sidebar_tasks"],
                    timeout_ms=4000,
                    extra_css=["a[href='/tasks']", "a[href*='/tasks']"],
                    scope=sidebar.first,
                )
        except Exception:
            pass

        if not tasks_btn:
            tasks_btn = find_clickable_by_patterns(
                page,
                SELECTORS["sidebar_tasks"],
                timeout_ms=ACTION_TIMEOUT,
                extra_css=["a[href='/tasks']", "a[href*='/tasks']"],
            )

        if tasks_btn:
            tasks_btn.scroll_into_view_if_needed()
            tasks_btn.click()
            log("Berhasil klik 'Tasks' di sidebar.")
            page.wait_for_load_state("domcontentloaded")
            human_delay(1.2, 2.0)
        else:
            log("Menu 'Tasks' di sidebar tidak ditemukan.")
            save_debug_snapshot(page, "sidebar_tasks_not_found")
    else:
        log("Sudah berada di halaman Tasks.")

    state = handle_task_in_progress_banner(page)
    if state == "resumed_follow":
        return

    # Mode 'all' memprioritaskan OK.ru terlebih dahulu, lalu MAX, Instagram, dan TikTok
    if network_mode == "all":
        for net, label in (("ok", "OK.ru"), ("max", "MAX"), ("instagram", "Instagram"), ("tiktok", "TikTok")):
            cnt = get_network_task_count(page, net)
            if cnt > 0:
                log(f"Prioritas aktif -> memilih {label} ({cnt} tugas tersedia)...")
                if select_network_filter(page, net):
                    return

    select_network_filter(page, network_mode)


def get_right_panel_signature(page: Page) -> str:
    """Ambil identitas unik tugas yang sedang tampil di panel kanan (misal handle/judul) agar tidak mengulang tugas mati."""
    try:
        items = page.locator("h1, h2, h3, h4, b, strong, div, span, p")
        parts: list[str] = []
        count = min(items.count(), 180)
        for i in range(count):
            el = items.nth(i)
            try:
                if not el.is_visible():
                    continue
                box = el.bounding_box()
                if not box or box["x"] < 620 or box["y"] > 340 or box["height"] > 60:
                    continue
                txt = " ".join((el.inner_text(timeout=150) or "").split())
                if txt and len(txt) <= 80 and txt not in parts:
                    parts.append(txt)
                    if len(parts) >= 4:
                        break
            except Exception:
                continue
        return " | ".join(parts).lower()
    except Exception:
        return ""


def _is_signature_dead(item_text: str, dead_signatures: set[str]) -> bool:
    if not dead_signatures:
        return False
    norm = " ".join(item_text.lower().split())
    if norm in dead_signatures:
        return True
    # Cocokkan juga berdasarkan @handle atau angka ID panjang jika ada
    handles = re.findall(r"@[a-z0-9_.-]+|\b\d{6,}\b", norm)
    for sig in dead_signatures:
        if sig and (sig in norm or norm in sig):
            return True
        for h in handles:
            if h in sig:
                return True
    return False


def select_next_fresh_task_in_list(
    page: Page,
    patterns: list[re.Pattern],
    dead_signatures: set[str],
    max_scrolls: int = 8,
) -> bool:
    """
    Pilih item tugas di kolom daftar tengah yang BELUM pernah masuk `dead_signatures`.
    Jika semua item terlihat sudah masuk daftar mati, scroll daftar tengah ke bawah dan cari lagi.
    """
    for scroll_step in range(max_scrolls + 1):
        for pat in patterns:
            loc = page.locator("button, a, [role='button'], li, div").filter(has_text=pat)
            try:
                count = min(loc.count(), 60)
                for i in range(count):
                    el = loc.nth(i)
                    try:
                        if not el.is_visible():
                            continue
                        box = el.bounding_box()
                        # Kolom daftar tugas tengah berada di x ~ 350..850 dan tinggi kartu 40..130px
                        if not box or box["x"] < 300 or box["x"] > 850 or box["height"] < 35 or box["height"] > 140 or box["width"] > 560:
                            continue
                        txt = " ".join((el.inner_text(timeout=250) or "").split())
                        if not txt or _is_signature_dead(txt, dead_signatures):
                            continue
                        el.scroll_into_view_if_needed()
                        el.click()
                        log(f"Memilih tugas baru dari daftar: {txt[:70]}")
                        human_delay(0.7, 1.3)
                        return True
                    except Exception:
                        continue
            except Exception:
                continue

        # Scroll daftar tengah ke bawah untuk memuat/menampilkan tugas berikutnya
        if scroll_step < max_scrolls:
            try:
                page.mouse.move(560, 420)
                page.mouse.wheel(0, 520)
                interruptible_sleep(0.5)
            except Exception:
                break

    return False


def dismiss_broken_link_modal_if_open(pr_page: Page, timeout_ms: int = 1200) -> bool:
    """Jika modal 'Does the link not work?' sedang terbuka, otomatis klik 'Report the link'."""
    report_btn = find_clickable_by_patterns(pr_page, SELECTORS["confirm_broken"], timeout_ms=timeout_ms)
    if not report_btn:
        return False
    try:
        txt = " ".join((report_btn.inner_text(timeout=300) or "").split())
        if re.search(r"keep|batal|no\b", txt, re.IGNORECASE):
            return False
        log(f"Menutup popup 'Does the link not work?' -> klik '{txt or 'Report the link'}'...")
        report_btn.scroll_into_view_if_needed()
        report_btn.click()
        human_delay(0.8, 1.4)
        return True
    except Exception:
        return False


def report_broken_or_cancel_and_next(
    pr_page: Page,
    dead_signatures: set[str],
    current_sig: str,
    network_mode: str,
) -> None:
    """
    Saat akun/halaman target tidak muncul ('This page does not exist on OK'):
    1. Catat signature tugas agar tidak dipilih ulang.
    2. Coba klik 'Link does not work' lalu konfirmasi 'Report the link'.
    3. Jika tidak ada, batalkan tugas aktif ('Cancel task' -> 'Yes, cancel it').
    4. Langsung pindah ke tugas OK.ru / jaringan lain berikutnya yang belum dicoba.
    """
    bring_to_front_cdp(pr_page)
    if current_sig:
        dead_signatures.add(current_sig)

    # Jika popup 'Does the link not work?' kebetulan sudah terbuka, langsung klik 'Report the link'
    if dismiss_broken_link_modal_if_open(pr_page, timeout_ms=800):
        pass
    else:
        # Jika tugas yang sedang aktif tersembunyi di banner atas, klik Continue dulu
        cont_btn = find_clickable_by_patterns(pr_page, SELECTORS["continue_task"], timeout_ms=1000)
        if cont_btn:
            cont_btn.click()
            human_delay(0.8, 1.3)

        # Prioritas 1: klik 'Link does not work' lalu wajib klik 'Report the link' pada popup konfirmasi
        broken_btn = find_clickable_by_patterns(pr_page, SELECTORS["link_broken_btn"], timeout_ms=2000)
        if broken_btn:
            log("Klik 'Link does not work' untuk melewati tugas yang akunnya tidak muncul...")
            broken_btn.scroll_into_view_if_needed()
            broken_btn.click()
            human_delay(0.6, 1.2)

            if not dismiss_broken_link_modal_if_open(pr_page, timeout_ms=4000):
                next_btn = find_clickable_by_patterns(pr_page, SELECTORS["next_task"], timeout_ms=2000)
                if next_btn:
                    next_btn.click()
                    human_delay(0.8, 1.4)
        else:
            # Prioritas 2: batalkan tugas aktif 2 tahap
            cancel_active_task_completely(pr_page)

    # Pastikan langsung memilih tugas baru yang belum ada di dead_signatures
    patterns = SELECTORS["task_ok"] if network_mode in ("ok", "all") else get_follow_item_patterns(network_mode)
    if not select_next_fresh_task_in_list(pr_page, patterns, dead_signatures):
        next_btn = find_clickable_by_patterns(pr_page, SELECTORS["next_task"], timeout_ms=1500)
        if next_btn:
            next_btn.click()
            human_delay(0.8, 1.4)


def try_prioritize_ok_task(page: Page, dead_signatures: Optional[set[str]] = None) -> bool:
    """
    Cek apakah ada tugas OK.ru (Follow/Join atau Like) yang siap dikerjakan & bukan tugas mati.
    Jika ada, langsung pilih tugas OK.ru tersebut dan return True.
    """
    dead = dead_signatures if dead_signatures is not None else set()

    if detect_right_panel_platform(page) == "ok":
        sig_now = get_right_panel_signature(page)
        if not _is_signature_dead(sig_now, dead) and not is_follow_check_cooldown(page) and not is_network_not_linked(page):
            if (
                find_clickable_by_patterns(page, SELECTORS["start_task"], timeout_ms=800)
                or find_clickable_by_patterns(page, SELECTORS["check_follow"], timeout_ms=500)
                or page.locator("input[type='file']").count() > 0
            ):
                return True

    if select_next_fresh_task_in_list(page, SELECTORS["task_ok"], dead, max_scrolls=2):
        if not is_follow_check_cooldown(page) and detect_right_panel_platform(page) == "ok":
            return True

    ok_count = get_network_task_count(page, "ok")
    if ok_count <= 0:
        return False

    log(f"Mengecek prioritas OK.ru ({ok_count} tugas di Networks)...")
    if not select_network_filter(page, "ok"):
        return False

    if is_follow_check_cooldown(page) or has_no_tasks(page):
        log("OK.ru sedang cooldown/kosong. Beralih ke jaringan lain sementara...")
        return False

    if select_next_fresh_task_in_list(page, SELECTORS["task_ok"], dead, max_scrolls=8):
        if not is_follow_check_cooldown(page):
            log("Berhasil memprioritaskan tugas OK.ru baru.")
            return True

    if detect_right_panel_platform(page) == "ok" and find_clickable_by_patterns(page, SELECTORS["start_task"], timeout_ms=1000):
        sig_now = get_right_panel_signature(page)
        if not _is_signature_dead(sig_now, dead):
            return True

    if has_hourly_limit_banner(page):
        log("OK.ru sedang kena batas per jam (Hourly limit). Beralih sementara...")
    else:
        log("Tidak ada tugas OK.ru aktif lainnya di daftar saat ini. Beralih sementara...")
    return False


def handle_cooldown_or_switch_network(page: Page, network_mode: str, poll_seconds: int) -> None:
    if network_mode == "all":
        for alt_net, alt_patterns, alt_label in (
            ("ok", SELECTORS["task_ok"], "OK.ru"),
            ("max", SELECTORS["task_max"], "MAX"),
            ("instagram", SELECTORS["follow_task_instagram"], "Instagram"),
            ("tiktok", SELECTORS["follow_task_tiktok"], "TikTok"),
        ):
            alt_count = get_network_task_count(page, alt_net)
            if alt_count > 0:
                log(f"Mencoba beralih ke {alt_label} ({alt_count} tersedia)...")
                if select_network_filter(page, alt_net):
                    alt_item = find_clickable_by_patterns(page, alt_patterns, timeout_ms=2500)
                    if alt_item:
                        alt_item.click()
                        human_delay(0.8, 1.5)
                        if not is_follow_check_cooldown(page):
                            return

    attempt = 0
    while is_follow_check_cooldown(page) or (
        has_hourly_limit_banner(page)
        and find_clickable_by_patterns(page, get_follow_item_patterns(network_mode), timeout_ms=1200) is None
    ):
        attempt += 1
        log(
            f"Cooldown / batas per jam pr.social aktif. "
            f"Menunggu {poll_seconds} detik sebelum cek ulang (percobaan ke-{attempt})..."
        )
        interruptible_sleep(poll_seconds)
        bring_to_front_cdp(page)
        try:
            page.reload(wait_until="domcontentloaded", timeout=30000)
            human_delay(1.5, 2.5)
            handle_task_in_progress_banner(page)
            select_network_filter(page, network_mode)
        except Exception:
            pass

    log("Cooldown selesai. Melanjutkan pengerjaan tugas...")


def is_link_locked(page: Page) -> bool:
    try:
        return page.get_by_text(SELECTORS["link_locked_hint"]).first.is_visible(timeout=150)
    except Exception:
        return False


def has_no_tasks(page: Page) -> bool:
    try:
        body_text = page.locator("body").inner_text(timeout=1000)
        return bool(SELECTORS["no_tasks"].search(body_text))
    except Exception:
        return False


def get_follow_item_patterns(network_mode: str) -> list[re.Pattern]:
    if network_mode == "instagram":
        return SELECTORS["follow_task_instagram"]
    if network_mode == "tiktok":
        return SELECTORS["follow_task_tiktok"]
    if network_mode == "ok":
        return SELECTORS["task_ok"]
    if network_mode == "max":
        return SELECTORS["task_max"]
    return SELECTORS["follow_task_any"]


def find_open_profile_clickable(page: Page, timeout_ms: int = ACTION_TIMEOUT) -> Optional[Locator]:
    deadline = time.time() + (timeout_ms / 1000.0)

    while True:
        label = page.get_by_text(SELECTORS["open_profile_label"]).first
        try:
            if label.is_visible(timeout=500):
                label_box = label.bounding_box()

                self_link = label.locator("xpath=ancestor-or-self::a").first
                try:
                    if self_link.is_visible(timeout=200):
                        return self_link
                except Exception:
                    pass

                for up_level in (1, 2, 3):
                    xpath_up = "/".join([".."] * up_level)
                    container = label.locator(f"xpath={xpath_up}")

                    ext_link = container.locator(
                        "a[href*='max.ru' i], "
                        "a[href*='instagram.com' i], a[href*='instagr.am' i], "
                        "a[href*='tiktok.com' i], a[href*='ok.ru' i], a[href*='odnoklassniki.ru' i], "
                        "a[target='_blank'], a[href^='http']"
                    ).first
                    try:
                        if ext_link.is_visible(timeout=200):
                            return ext_link
                    except Exception:
                        pass

                    candidates = container.locator("a, button, [role='button'], svg")
                    try:
                        count = candidates.count()
                    except Exception:
                        count = 0

                    right_candidates: list[tuple[float, Locator]] = []
                    any_clickable: list[tuple[float, Locator]] = []

                    for i in range(count):
                        cand = candidates.nth(i)
                        try:
                            if not cand.is_visible():
                                continue
                            box = cand.bounding_box()
                            if not box or box["width"] == 0 or box["height"] == 0:
                                continue

                            tag = (cand.evaluate("el => el.tagName.toLowerCase()") or "").strip()
                            priority = 10000.0 if tag in ("a", "button") else 0.0

                            if label_box:
                                cand_cx = box["x"] + box["width"] / 2.0
                                cand_cy = box["y"] + box["height"] / 2.0
                                label_cy = label_box["y"] + label_box["height"] / 2.0
                                if abs(cand_cy - label_cy) > 80:
                                    continue

                                if cand_cx >= label_box["x"] + label_box["width"] * 0.6:
                                    right_candidates.append((priority + box["x"], cand))
                                elif tag in ("a", "button"):
                                    any_clickable.append((priority + box["x"], cand))
                            else:
                                any_clickable.append((priority + box["x"], cand))
                        except Exception:
                            continue

                    if right_candidates:
                        right_candidates.sort(key=lambda item: item[0], reverse=True)
                        return right_candidates[0][1]

                    if any_clickable:
                        any_clickable.sort(key=lambda item: item[0], reverse=True)
                        return any_clickable[0][1]

                parent_card = label.locator("xpath=../..")
                try:
                    cursor = parent_card.evaluate("el => getComputedStyle(el).cursor")
                    if cursor == "pointer":
                        return parent_card
                except Exception:
                    pass
        except Exception:
            pass

        global_link = page.locator(
            "a[href*='max.ru' i], "
            "a[href*='instagram.com' i], a[href*='instagr.am' i], "
            "a[href*='tiktok.com' i], a[href*='ok.ru' i], a[href*='odnoklassniki.ru' i]"
        ).first
        try:
            if global_link.is_visible(timeout=200):
                return global_link
        except Exception:
            pass

        if time.time() >= deadline:
            return None
        poll_sleep()


def click_and_capture_social_tab(page: Page, target: Locator, context: BrowserContext) -> Optional[Page]:
    pages_before = list(context.pages)
    url_before = page.url

    # Navigasi URL langsung bila href-nya memang domain sosial tujuan.
    # Di HP, mengklik link Instagram/TikTok bisa dibajak membuka aplikasi;
    # goto di tab baru tetap di Chrome. Href redirect pr.social TIDAK
    # dilewati dengan cara ini (klik tetap dilakukan agar tugas tercatat).
    try:
        href = target.get_attribute("href", timeout=800)
    except Exception:
        href = None
    if href and href.startswith("http") and is_social_url(href):
        try:
            social_page = context.new_page()
            social_page.goto(href, wait_until="domcontentloaded", timeout=25000)
            log(f"Membuka target langsung via URL (tanpa klik link): {href}")
            return social_page
        except Exception as exc:
            log(f"Navigasi URL langsung gagal ({exc}); fallback klik link.")
            try:
                social_page.close()
            except Exception:
                pass

    try:
        with context.expect_page(timeout=8000) as new_page_info:
            target.scroll_into_view_if_needed()
            target.click(force=True)
        social_page = new_page_info.value
        try:
            social_page.wait_for_load_state("domcontentloaded", timeout=20000)
        except PlaywrightTimeoutError:
            pass
        return social_page
    except PlaywrightTimeoutError:
        for p in context.pages:
            if p not in pages_before:
                try:
                    p.wait_for_load_state("domcontentloaded", timeout=20000)
                except PlaywrightTimeoutError:
                    pass
                return p

        if is_social_url(page.url) and page.url != url_before:
            return page

        return None


def start_and_open_social_profile(
    pr_page: Page,
    context: BrowserContext,
    network_mode: str,
    cooldown_seconds: int,
    prefer_ok: bool = False,
    dead_signatures: Optional[set[str]] = None,
) -> tuple[str, Optional[Page], str, str, bool]:
    """
    Alur panel kanan untuk Follow/Like OK.ru (prioritas utama), Follow Instagram, dan Follow TikTok:
    Return: (status, social_page, expected_platform, expected_action, ok_temporarily_unavailable)
      status: 'ok' | 'cooldown' | 'taken' | 'failed'
    """
    dead = dead_signatures if dead_signatures is not None else set()
    ok_unavailable_now = False
    banner_state = handle_task_in_progress_banner(pr_page)

    if is_all_places_taken(pr_page):
        log("Slot tugas sudah habis ('All places are taken') -> klik 'Next task'...")
        next_btn = find_clickable_by_patterns(pr_page, SELECTORS["next_task"], timeout_ms=2500)
        if next_btn:
            next_btn.click()
            human_delay(1.0, 1.8)
        return ("taken", None, "unknown", "unknown", ok_unavailable_now)

    # Prioritaskan tugas OK.ru terlebih dahulu jika mode 'all' & tidak sedang melanjutkan task aktif
    if prefer_ok and network_mode == "all" and banner_state != "resumed_follow":
        if not try_prioritize_ok_task(pr_page, dead_signatures=dead):
            ok_unavailable_now = True
            if get_network_task_count(pr_page, "max") > 0:
                select_network_filter(pr_page, "max")
            elif get_network_task_count(pr_page, "instagram") > 0:
                select_network_filter(pr_page, "instagram")
            elif get_network_task_count(pr_page, "tiktok") > 0:
                select_network_filter(pr_page, "tiktok")
    elif network_mode in ("ok", "max") and banner_state != "resumed_follow":
        # Jika panel kanan saat ini adalah tugas mati yang sudah dicatat, langsung pilih tugas baru
        if _is_signature_dead(get_right_panel_signature(pr_page), dead):
            select_next_fresh_task_in_list(pr_page, get_follow_item_patterns(network_mode), dead, max_scrolls=8)

    if is_network_not_linked(pr_page):
        log("Halaman jaringan saat ini belum ditautkan ('Not linked yet'). Mencari jaringan aktif lain...")
        if network_mode == "all":
            for net in ("ok", "max", "instagram", "tiktok"):
                if get_network_task_count(pr_page, net) > 0 and select_network_filter(pr_page, net):
                    return ("taken", None, "unknown", "unknown", ok_unavailable_now)
        return ("failed", None, "unknown", "unknown", ok_unavailable_now)

    if is_follow_check_cooldown(pr_page):
        handle_cooldown_or_switch_network(pr_page, network_mode, cooldown_seconds)
        if is_follow_check_cooldown(pr_page):
            return ("cooldown", None, "unknown", "unknown", True)

    if is_non_follow_panel_active(pr_page):
        log("Panel kanan sedang menampilkan tugas Like IG/TikTok (tidak didukung). Membatalkan / memilih tugas lain...")
        cancel_active_task_completely(pr_page)
        if network_mode in ("instagram", "tiktok"):
            select_follow_type_filter(pr_page)
        follow_item = find_clickable_by_patterns(pr_page, get_follow_item_patterns(network_mode), timeout_ms=3000)
        if follow_item:
            follow_item.click()
            human_delay(0.8, 1.5)
        elif has_hourly_limit_banner(pr_page):
            handle_cooldown_or_switch_network(pr_page, network_mode, cooldown_seconds)
            return ("cooldown", None, "unknown", "unknown", True)

    # Pastikan panel kanan sesuai mode jaringan aktif
    panel_plat, _ = detect_right_panel_task(pr_page)
    if network_mode in ("instagram", "tiktok", "ok", "max") and panel_plat not in (network_mode, "unknown"):
        select_network_filter(pr_page, network_mode)

    start_btn = find_clickable_by_patterns(pr_page, SELECTORS["start_task"], timeout_ms=2500)
    check_btn_already = find_clickable_by_patterns(pr_page, SELECTORS["check_follow"], timeout_ms=600)
    file_input_already = pr_page.locator("input[type='file']").count() > 0 or needs_screenshot_proof(pr_page)

    if not start_btn and not check_btn_already and not file_input_already:
        if network_mode == "all" and prefer_ok and not ok_unavailable_now:
            task_item = find_clickable_by_patterns(pr_page, SELECTORS["task_ok"], timeout_ms=1500)
            if not task_item:
                ok_unavailable_now = True
                task_item = find_clickable_by_patterns(
                    pr_page,
                    SELECTORS["task_max"] + SELECTORS["follow_task_instagram"] + SELECTORS["follow_task_tiktok"],
                    timeout_ms=2500,
                )
        else:
            task_item = find_clickable_by_patterns(pr_page, get_follow_item_patterns(network_mode), timeout_ms=3000)

        if task_item:
            log("Memilih tugas dari daftar...")
            task_item.click()
            human_delay(0.8, 1.5)
            if is_follow_check_cooldown(pr_page):
                handle_cooldown_or_switch_network(pr_page, network_mode, cooldown_seconds)
                return ("cooldown", None, "unknown", "unknown", True)
            start_btn = find_clickable_by_patterns(pr_page, SELECTORS["start_task"], timeout_ms=4000)
        elif has_hourly_limit_banner(pr_page):
            handle_cooldown_or_switch_network(pr_page, network_mode, cooldown_seconds)
            return ("cooldown", None, "unknown", "unknown", True)

    expected_platform, expected_action = detect_right_panel_task(pr_page)

    if start_btn:
        btn_text = ""
        try:
            btn_text = " ".join((start_btn.inner_text(timeout=500) or "").split())
        except Exception:
            pass
        log(f"Klik tombol '{btn_text or 'Start'}' ({expected_platform}/{expected_action})...")
        pages_before = list(context.pages)
        start_btn.scroll_into_view_if_needed()
        start_btn.click()

        deadline = time.time() + 8.0
        while time.time() < deadline:
            for p in context.pages:
                if p not in pages_before and is_social_url(p.url):
                    try:
                        p.wait_for_load_state("domcontentloaded", timeout=20000)
                    except PlaywrightTimeoutError:
                        pass
                    return ("ok", p, expected_platform, expected_action, ok_unavailable_now)
            if is_all_places_taken(pr_page):
                log("Slot tugas keburu diambil ('All places are taken') -> klik 'Next task'...")
                next_btn = find_clickable_by_patterns(pr_page, SELECTORS["next_task"], timeout_ms=2500)
                if next_btn:
                    next_btn.click()
                    human_delay(1.0, 1.8)
                return ("taken", None, expected_platform, expected_action, ok_unavailable_now)
            if is_follow_check_cooldown(pr_page):
                handle_cooldown_or_switch_network(pr_page, network_mode, cooldown_seconds)
                return ("cooldown", None, expected_platform, expected_action, True)
            if not is_link_locked(pr_page):
                break
            poll_sleep()

        human_delay(0.8, 1.5)

    if is_all_places_taken(pr_page):
        next_btn = find_clickable_by_patterns(pr_page, SELECTORS["next_task"], timeout_ms=2500)
        if next_btn:
            next_btn.click()
            human_delay(1.0, 1.8)
        return ("taken", None, expected_platform, expected_action, ok_unavailable_now)

    if is_follow_check_cooldown(pr_page):
        handle_cooldown_or_switch_network(pr_page, network_mode, cooldown_seconds)
        return ("cooldown", None, expected_platform, expected_action, True)

    if is_link_locked(pr_page):
        state = handle_task_in_progress_banner(pr_page)
        if state == "cancelled_non_follow":
            return ("cooldown", None, expected_platform, expected_action, ok_unavailable_now)
        if is_link_locked(pr_page):
            log("Link masih terkunci ('The link opens after you start.').")
            save_debug_snapshot(pr_page, "still_locked_after_start", dump_open_profile_html=True)
            return ("failed", None, expected_platform, expected_action, ok_unavailable_now)

    arrow_target = find_open_profile_clickable(pr_page, timeout_ms=ACTION_TIMEOUT)
    if not arrow_target:
        log("Icon panah / link pada kotak instruksi tidak ditemukan.")
        save_debug_snapshot(pr_page, "arrow_icon_not_found", dump_open_profile_html=True)
        return ("failed", None, expected_platform, expected_action, ok_unavailable_now)

    log("Klik icon panah untuk membuka tab target...")
    social_page = click_and_capture_social_tab(pr_page, arrow_target, context)
    if social_page:
        return ("ok", social_page, expected_platform, expected_action, ok_unavailable_now)

    try:
        href = arrow_target.get_attribute("href")
        if href and (is_social_url(href) or href.startswith("http")):
            social_page = context.new_page()
            social_page.goto(href, wait_until="domcontentloaded", timeout=25000)
            return ("ok", social_page, expected_platform, expected_action, ok_unavailable_now)
    except Exception:
        pass

    try:
        label = pr_page.get_by_text(SELECTORS["open_profile_label"]).first
        if label.is_visible(timeout=500):
            log("Fallback: klik langsung kotak instruksi target...")
            social_page = click_and_capture_social_tab(pr_page, label, context)
            if social_page:
                return ("ok", social_page, expected_platform, expected_action, ok_unavailable_now)
    except Exception:
        pass

    save_debug_snapshot(pr_page, "open_social_failed", dump_open_profile_html=True)
    return ("failed", None, expected_platform, expected_action, ok_unavailable_now)


def save_follow_proof_screenshot(page: Page, take_proof: bool = True) -> Optional[Path]:
    if not take_proof:
        return None
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        page.screenshot(path=str(PROOF_PATH), full_page=False)
        log(f"Screenshot bukti follow disimpan: {PROOF_PATH}")
        return PROOF_PATH
    except Exception as exc:
        log(f"Gagal mengambil screenshot bukti follow: {exc}")
        return None


def check_and_retry_network_error(page: Page, platform: str) -> bool:
    """Cek jika halaman kena 'This site can't be reached' / ERR_NAME_NOT_RESOLVED; coba reload 1x."""
    if not is_browser_network_error(page):
        return False
    log(f"Halaman {platform} gagal dimuat (DNS/koneksi error: This site can't be reached). Mencoba reload...")
    interruptible_sleep(1.5)
    try:
        page.reload(wait_until="domcontentloaded", timeout=20000)
        page_delay()
    except Exception:
        pass
    if is_browser_network_error(page):
        log(f"Reload {platform} tetap gagal (ERR_NAME_NOT_RESOLVED / koneksi terputus).")
        return True
    return False


def is_instagram_action_blocked(ig_page: Page) -> bool:
    try:
        body = ig_page.locator("body").inner_text(timeout=500)
        if SELECTORS["ig_action_blocked"].search(body):
            return True
    except Exception:
        pass
    return False


def follow_instagram_account(ig_page: Page, take_proof: bool = False) -> tuple[str, Optional[Path]]:
    """
    Follow akun di Instagram (langsung poll tombol tanpa sleep kosong di awal).
    Return: ('followed'|'already_following'|'action_blocked'|'network_error'|'unavailable'|'login_required'|'failed', proof_path)
    """
    bring_to_front_cdp(ig_page)
    try:
        ig_page.wait_for_load_state("domcontentloaded", timeout=20000)
    except PlaywrightTimeoutError:
        pass

    if check_and_retry_network_error(ig_page, "instagram"):
        return ("network_error", None)

    if "/accounts/login" in ig_page.url.lower():
        log("Instagram belum login di profil Chrome ini.")
        return ("login_required", None)

    if is_instagram_action_blocked(ig_page):
        log("PERINGATAN: Akun Instagram terkena blokir sementara ('Try Again Later').")
        return ("action_blocked", None)

    try:
        body_text = ig_page.locator("body").inner_text(timeout=1200)
        if SELECTORS["ig_unavailable"].search(body_text):
            log("Profil Instagram tidak tersedia / dihapus.")
            return ("unavailable", None)
    except Exception:
        pass

    follow_btn: Optional[Locator] = None
    deadline = time.time() + 12.0
    while time.time() < deadline:
        if is_instagram_action_blocked(ig_page):
            log("PERINGATAN: Akun Instagram terkena blokir sementara ('Try Again Later').")
            return ("action_blocked", None)

        header_buttons = ig_page.locator("header button")
        try:
            btn_count = header_buttons.count()
        except Exception:
            btn_count = 0

        for i in range(btn_count):
            btn = header_buttons.nth(i)
            try:
                if not btn.is_visible():
                    continue
                text = (btn.inner_text(timeout=300) or "").strip()
                if SELECTORS["ig_following"].match(text):
                    log(f"Akun Instagram sudah di-follow sebelumnya ({text}).")
                    proof = save_follow_proof_screenshot(ig_page, take_proof)
                    return ("already_following", proof)
                if SELECTORS["ig_follow"].match(text):
                    follow_btn = btn
                    break
            except Exception:
                continue

        if follow_btn:
            break

        try:
            fb_following = ig_page.get_by_role("button", name=SELECTORS["ig_following"]).first
            if fb_following.is_visible(timeout=120):
                log("Akun Instagram sudah di-follow sebelumnya.")
                proof = save_follow_proof_screenshot(ig_page, take_proof)
                return ("already_following", proof)
        except Exception:
            pass

        try:
            fb_follow = ig_page.get_by_role("button", name=SELECTORS["ig_follow"]).first
            if fb_follow.is_visible(timeout=120):
                follow_btn = fb_follow
                break
        except Exception:
            pass

        poll_sleep()

    if not follow_btn:
        log("Tombol Follow / Ikuti tidak muncul di Instagram (kemungkinan terkena rate limit loading dari Instagram).")
        save_debug_snapshot(ig_page, "ig_follow_not_found")
        return ("failed", None)

    log("Klik tombol 'Follow' di Instagram...")
    follow_btn.scroll_into_view_if_needed()
    click_delay()
    follow_btn.click()

    deadline = time.time() + 8.0
    while time.time() < deadline:
        if is_instagram_action_blocked(ig_page):
            log("PERINGATAN: Instagram menolak follow dengan popup 'Try Again Later' (akun sedang dilimit Instagram)!")
            save_debug_snapshot(ig_page, "ig_try_again_later")
            try:
                ok_btn = ig_page.get_by_role("button", name=re.compile(r"^\s*ok\s*$", re.IGNORECASE)).first
                if ok_btn.is_visible(timeout=300):
                    ok_btn.click()
            except Exception:
                pass
            return ("action_blocked", None)

        try:
            for i in range(ig_page.locator("header button").count()):
                txt = (ig_page.locator("header button").nth(i).inner_text(timeout=250) or "").strip()
                if SELECTORS["ig_following"].match(txt):
                    log(f"Follow Instagram berhasil dikonfirmasi ({txt}).")
                    click_delay()
                    proof = save_follow_proof_screenshot(ig_page, take_proof)
                    return ("followed", proof)
        except Exception:
            pass
        try:
            fb_following = ig_page.get_by_role("button", name=SELECTORS["ig_following"]).first
            if fb_following.is_visible(timeout=120):
                log("Follow Instagram berhasil dikonfirmasi (Following).")
                click_delay()
                proof = save_follow_proof_screenshot(ig_page, take_proof)
                return ("followed", proof)
        except Exception:
            pass
        poll_sleep()

    if is_instagram_action_blocked(ig_page):
        return ("action_blocked", None)

    log("Tombol Follow Instagram diklik namun status belum berubah ke Following.")
    save_debug_snapshot(ig_page, "ig_follow_unconfirmed")
    return ("failed", None)


def follow_tiktok_account(tt_page: Page, take_proof: bool = True) -> tuple[str, Optional[Path]]:
    """
    Follow akun di halaman profil TikTok (langsung poll tombol tanpa sleep kosong di awal).
    Return: ('followed'|'already_following'|'action_blocked'|'network_error'|'unavailable'|'login_required'|'failed', proof_path)
    """
    bring_to_front_cdp(tt_page)
    try:
        tt_page.wait_for_load_state("domcontentloaded", timeout=25000)
    except PlaywrightTimeoutError:
        pass

    if check_and_retry_network_error(tt_page, "tiktok"):
        return ("network_error", None)

    if "/login" in tt_page.url.lower():
        log("TikTok belum login di profil Chrome ini.")
        return ("login_required", None)

    if "/video/" in tt_page.url.lower():
        log(f"Halaman TikTok berupa video ({tt_page.url}), bukan halaman profil Follow.")
        return ("failed", None)

    try:
        body_text = tt_page.locator("body").inner_text(timeout=1200)
        if SELECTORS["tt_unavailable"].search(body_text):
            log("Profil TikTok tidak tersedia / tidak ditemukan.")
            return ("unavailable", None)
    except Exception:
        pass

    follow_btn: Optional[Locator] = None
    deadline = time.time() + 12.0
    while time.time() < deadline:
        e2e_btn = tt_page.locator("button[data-e2e='follow-button']").first
        try:
            if e2e_btn.is_visible(timeout=150):
                txt = " ".join((e2e_btn.inner_text(timeout=300) or "").split())
                if SELECTORS["tt_following"].match(txt):
                    log(f"Akun TikTok sudah di-follow sebelumnya ({txt}).")
                    proof = save_follow_proof_screenshot(tt_page, take_proof)
                    return ("already_following", proof)
                if SELECTORS["tt_follow"].match(txt) or not txt:
                    follow_btn = e2e_btn
                    break
        except Exception:
            pass

        try:
            if tt_page.locator("[data-e2e='unfollow-icon'], button[aria-label*='Unfollow' i]").first.is_visible(timeout=120):
                log("Akun TikTok sudah di-follow sebelumnya.")
                proof = save_follow_proof_screenshot(tt_page, take_proof)
                return ("already_following", proof)
        except Exception:
            pass

        try:
            fb_following = tt_page.get_by_role("button", name=SELECTORS["tt_following"]).first
            if fb_following.is_visible(timeout=120):
                txt = (fb_following.inner_text(timeout=250) or "").strip()
                log(f"Akun TikTok sudah di-follow sebelumnya ({txt}).")
                proof = save_follow_proof_screenshot(tt_page, take_proof)
                return ("already_following", proof)
        except Exception:
            pass

        try:
            fb_follow = tt_page.get_by_role("button", name=SELECTORS["tt_follow"]).first
            if fb_follow.is_visible(timeout=120):
                follow_btn = fb_follow
                break
        except Exception:
            pass

        poll_sleep()

    if not follow_btn:
        log("Tombol Follow / Ikuti tidak ditemukan di halaman TikTok.")
        save_debug_snapshot(tt_page, "tt_follow_not_found")
        return ("failed", None)

    log("Klik tombol 'Follow' di TikTok...")
    follow_btn.scroll_into_view_if_needed()
    click_delay()
    follow_btn.click()

    deadline = time.time() + 8.0
    while time.time() < deadline:
        try:
            body_now = tt_page.locator("body").inner_text(timeout=300)
            if SELECTORS["tt_action_blocked"].search(body_now):
                log("PERINGATAN: TikTok membatasi follow terlalu cepat ('following too fast').")
                return ("action_blocked", None)
        except Exception:
            pass

        try:
            if "/login" in tt_page.url.lower() or tt_page.locator("#loginContainer, [data-e2e='login-modal']").first.is_visible(timeout=120):
                log("TikTok meminta login saat klik Follow.")
                return ("login_required", None)
        except Exception:
            pass

        try:
            if tt_page.locator("[data-e2e='unfollow-icon'], button[aria-label*='Unfollow' i]").first.is_visible(timeout=120):
                log("Follow TikTok berhasil dikonfirmasi.")
                click_delay()
                proof = save_follow_proof_screenshot(tt_page, take_proof)
                return ("followed", proof)
        except Exception:
            pass

        try:
            btn_now = tt_page.locator("button[data-e2e='follow-button']").first
            if btn_now.is_visible(timeout=120):
                txt = " ".join((btn_now.inner_text(timeout=200) or "").split())
                if SELECTORS["tt_following"].match(txt):
                    log(f"Follow TikTok berhasil dikonfirmasi ({txt}).")
                    click_delay()
                    proof = save_follow_proof_screenshot(tt_page, take_proof)
                    return ("followed", proof)
        except Exception:
            pass

        try:
            if tt_page.get_by_role("button", name=SELECTORS["tt_following"]).first.is_visible(timeout=120):
                log("Follow TikTok berhasil dikonfirmasi.")
                click_delay()
                proof = save_follow_proof_screenshot(tt_page, take_proof)
                return ("followed", proof)
        except Exception:
            pass

        poll_sleep()

    log("Tombol Follow TikTok sudah diklik, lanjut verifikasi di pr.social.")
    page_delay()
    proof = save_follow_proof_screenshot(tt_page, take_proof)
    return ("followed", proof)


def is_ok_login_required(ok_page: Page) -> bool:
    u = ok_page.url.lower()
    if "anonymmain" in u or "/login" in u:
        return True
    try:
        if ok_page.locator("input[name='st.email'], input[name='st.password']").first.is_visible(timeout=150):
            return True
    except Exception:
        pass
    return False


def follow_ok_account(ok_page: Page, take_proof: bool = False) -> tuple[str, Optional[Path]]:
    """
    Follow / Join grup / Subscribe profil di OK.ru (langsung poll cepat tanpa sleep awal).
    Jika halaman 'This page does not exist on OK' atau akun tidak muncul, langsung return 'unavailable'.
    """
    bring_to_front_cdp(ok_page)
    try:
        ok_page.wait_for_load_state("domcontentloaded", timeout=20000)
    except PlaywrightTimeoutError:
        pass

    if check_and_retry_network_error(ok_page, "ok"):
        return ("network_error", None)

    try:
        body_now = ok_page.locator("body").inner_text(timeout=1200)
        if SELECTORS["ok_unavailable"].search(body_now):
            log("Halaman OK.ru tidak ada ('This page does not exist on OK'). Langsung ganti tugas lain...")
            return ("unavailable", None)
    except Exception:
        pass

    if is_ok_login_required(ok_page):
        log("OK.ru belum login di profil Chrome ini.")
        return ("login_required", None)

    follow_btn: Optional[Locator] = None
    deadline = time.time() + 9.0
    while time.time() < deadline:
        try:
            btxt = ok_page.locator("body").inner_text(timeout=300)
            if SELECTORS["ok_unavailable"].search(btxt):
                log("Halaman OK.ru tidak tersedia ('This page does not exist on OK').")
                return ("unavailable", None)
        except Exception:
            pass

        for role in ("button", "link"):
            loc = ok_page.get_by_role(role, name=SELECTORS["ok_following"])
            try:
                for i in range(min(loc.count(), 6)):
                    el = loc.nth(i)
                    if el.is_visible():
                        txt = " ".join((el.inner_text(timeout=250) or "").split())
                        log(f"Akun/grup OK.ru sudah di-follow/join sebelumnya ({txt}).")
                        proof = save_follow_proof_screenshot(ok_page, take_proof)
                        return ("already_following", proof)
            except Exception:
                pass

        for css in (
            "[data-l*='join' i], [data-l*='subscribe' i], [data-l*='addFriend' i], "
            "a.button-pro, button.button-pro, .group-join_btn, button, a"
        ):
            loc = ok_page.locator(css).filter(has_text=SELECTORS["ok_follow"])
            try:
                for i in range(min(loc.count(), 12)):
                    el = loc.nth(i)
                    if el.is_visible():
                        box = el.bounding_box()
                        if box and box["width"] < 420 and box["height"] < 90:
                            follow_btn = el
                            break
            except Exception:
                pass
            if follow_btn:
                break

        if follow_btn:
            break

        for role in ("button", "link"):
            cand = ok_page.get_by_role(role, name=SELECTORS["ok_follow"]).first
            try:
                if cand.is_visible(timeout=120):
                    follow_btn = cand
                    break
            except Exception:
                pass

        if follow_btn:
            break

        poll_sleep()

    if not follow_btn:
        log("Akun / tombol Follow OK.ru tidak muncul. Lewati dan langsung cari tugas OK.ru lain...")
        save_debug_snapshot(ok_page, "ok_follow_not_found")
        return ("unavailable", None)

    btn_txt = ""
    try:
        btn_txt = " ".join((follow_btn.inner_text(timeout=250) or "").split())
    except Exception:
        pass
    log(f"Klik tombol '{btn_txt or 'Join/Follow'}' di OK.ru...")
    follow_btn.scroll_into_view_if_needed()
    click_delay()
    follow_btn.click()

    deadline = time.time() + 7.0
    while time.time() < deadline:
        if is_ok_login_required(ok_page):
            return ("login_required", None)
        for role in ("button", "link"):
            loc = ok_page.get_by_role(role, name=SELECTORS["ok_following"])
            try:
                if loc.count() > 0 and loc.first.is_visible(timeout=120):
                    txt = " ".join((loc.first.inner_text(timeout=200) or "").split())
                    log(f"Follow/Join OK.ru berhasil dikonfirmasi ({txt}).")
                    click_delay()
                    proof = save_follow_proof_screenshot(ok_page, take_proof)
                    return ("followed", proof)
            except Exception:
                pass
        poll_sleep()

    log("Tombol Follow/Join OK.ru sudah diklik, lanjut verifikasi di pr.social.")
    page_delay()
    proof = save_follow_proof_screenshot(ok_page, take_proof)
    return ("followed", proof)


def like_ok_post(ok_page: Page, take_proof: bool = False) -> tuple[str, Optional[Path]]:
    """
    Memberi Like / 'Class!' ('Класс!') pada postingan, foto, atau video di OK.ru (langsung poll cepat).
    Jika halaman tidak ada / tidak muncul, langsung return 'unavailable'.
    """
    bring_to_front_cdp(ok_page)
    try:
        ok_page.wait_for_load_state("domcontentloaded", timeout=20000)
    except PlaywrightTimeoutError:
        pass

    if check_and_retry_network_error(ok_page, "ok"):
        return ("network_error", None)

    try:
        body_now = ok_page.locator("body").inner_text(timeout=1200)
        if SELECTORS["ok_unavailable"].search(body_now):
            log("Halaman postingan OK.ru tidak ada ('This page does not exist on OK'). Langsung ganti tugas...")
            return ("unavailable", None)
    except Exception:
        pass

    if is_ok_login_required(ok_page):
        log("OK.ru belum login di profil Chrome ini.")
        return ("login_required", None)

    def _is_like_active(el: Locator) -> bool:
        try:
            cls = (el.get_attribute("class") or "").lower()
            active_attr = (el.get_attribute("data-active") or "").lower()
            pressed = (el.get_attribute("aria-pressed") or "").lower()
            if active_attr == "true" or pressed == "true":
                return True
            if any(tok in cls for tok in ("__active", "_active", "is-active", "active_")):
                return True
            p_cls = (el.locator("xpath=..").get_attribute("class") or "").lower()
            if any(tok in p_cls for tok in ("__active", "_active", "is-active")):
                return True
        except Exception:
            pass
        return False

    like_selectors = (
        ".widget_cnt.controls-list_lk[data-type='CLASS']",
        "[data-l*='klass' i]",
        "[data-l*='like' i]",
        ".js-klass-action",
        ".klass_btn",
        "button[aria-label*='Class' i]",
        "button[aria-label*='Класс' i]",
        "button[aria-label*='Like' i]",
        "a[aria-label*='Class' i]",
        "a[aria-label*='Класс' i]",
        "a[aria-label*='Like' i]",
    )

    like_btn: Optional[Locator] = None
    deadline = time.time() + 10.0
    while time.time() < deadline:
        for css in like_selectors:
            loc = ok_page.locator(css)
            try:
                count = loc.count()
                for i in range(min(count, 10)):
                    el = loc.nth(i)
                    if not el.is_visible():
                        continue
                    box = el.bounding_box()
                    if not box or box["width"] == 0 or box["height"] == 0:
                        continue
                    if _is_like_active(el):
                        log("Postingan OK.ru sudah di-like ('Class!') sebelumnya.")
                        proof = save_follow_proof_screenshot(ok_page, take_proof)
                        return ("already_liked", proof)
                    like_btn = el
                    break
            except Exception:
                pass
            if like_btn:
                break

        if like_btn:
            break

        for role in ("button", "link"):
            loc = ok_page.get_by_role(role, name=SELECTORS["ok_like"])
            try:
                for i in range(min(loc.count(), 8)):
                    el = loc.nth(i)
                    if el.is_visible():
                        if _is_like_active(el):
                            log("Postingan OK.ru sudah di-like sebelumnya.")
                            proof = save_follow_proof_screenshot(ok_page, take_proof)
                            return ("already_liked", proof)
                        like_btn = el
                        break
            except Exception:
                pass
            if like_btn:
                break

        if like_btn:
            break

        poll_sleep()

    if not like_btn:
        log("Postingan / tombol Like OK.ru tidak muncul. Lewati dan langsung cari tugas OK.ru lain...")
        save_debug_snapshot(ok_page, "ok_like_not_found")
        return ("unavailable", None)

    log("Klik tombol Like / 'Class!' di OK.ru...")
    like_btn.scroll_into_view_if_needed()
    click_delay()
    like_btn.click()

    deadline = time.time() + 5.0
    while time.time() < deadline:
        if is_ok_login_required(ok_page):
            return ("login_required", None)
        if _is_like_active(like_btn):
            log("Like ('Class!') OK.ru berhasil dikonfirmasi.")
            click_delay()
            proof = save_follow_proof_screenshot(ok_page, take_proof)
            return ("liked", proof)
        poll_sleep()

    log("Tombol Like OK.ru sudah diklik, lanjut verifikasi di pr.social.")
    page_delay()
    proof = save_follow_proof_screenshot(ok_page, take_proof)
    return ("liked", proof)


def is_max_login_required(max_page: Page) -> bool:
    u = max_page.url.lower()
    if any(seg in u for seg in ("/login", "/auth", "/signin", "id.vk.com", "id.vk.ru")):
        return True
    try:
        if max_page.locator("input[type='tel'], input[name='phone' i]").first.is_visible(timeout=150):
            return True
        body = max_page.locator("body").inner_text(timeout=350)
        if SELECTORS["max_login_hint"].search(body):
            return True
    except Exception:
        pass
    return False


def is_max_unavailable(max_page: Page) -> bool:
    try:
        body = max_page.locator("body").inner_text(timeout=450)
        return bool(SELECTORS["max_unavailable"].search(body))
    except Exception:
        return False


def _is_disallowed_max_href(href: str) -> bool:
    h = (href or "").strip().lower()
    if not h:
        return False
    return any(
        bad in h
        for bad in (
            "max://",
            "tg://",
            "market://",
            "itms-apps://",
            "apps.apple.com",
            "play.google.com",
            "rustore.ru",
            "appgallery",
            "download",
        )
    )


def _find_max_open_channel_button(max_page: Page) -> Optional[Locator]:
    """Cari tombol 'Buka saluran' / 'Open channel' / 'Открыть канал' / link ke web.max.ru (abaikan link app/download)."""
    # Prioritas 1: tautan web.max.ru langsung jika sedang berada di halaman landing max.ru
    try:
        if "web.max.ru" not in max_page.url.lower():
            web_links = max_page.locator("a[href*='web.max.ru' i]")
            for i in range(min(web_links.count(), 6)):
                el = web_links.nth(i)
                if el.is_visible() and el.is_enabled():
                    return el
    except Exception:
        pass

    # Prioritas 2: tombol/link dengan teks "Open channel" / "Открыть канал" / "Open in web" / "Buka saluran"
    for pat in SELECTORS["max_open_channel"]:
        loc = max_page.locator("button, a, [role='button']").filter(has_text=pat)
        try:
            for i in range(min(loc.count(), 12)):
                el = loc.nth(i)
                if not el.is_visible() or not el.is_enabled():
                    continue
                href = el.get_attribute("href") or ""
                if _is_disallowed_max_href(href):
                    continue
                txt = " ".join((el.inner_text(timeout=200) or "").split())
                if re.search(r"download|скачать|установить|app\s*store|google\s*play|rustore", txt, re.IGNORECASE):
                    continue
                box = el.bounding_box()
                if box and box["width"] > 20 and box["width"] < 520 and box["height"] < 110:
                    return el
        except Exception:
            pass
    return None


def _find_max_join_button(max_page: Page) -> Optional[Locator]:
    """Cari tombol Join / Subscribe / Подписаться / Вступить / Gabung (prioritaskan posisi bawah layar)."""
    candidates: list[tuple[float, Locator]] = []
    loc = max_page.locator("button, a, [role='button']").filter(has_text=SELECTORS["max_join"])
    try:
        for i in range(min(loc.count(), 16)):
            el = loc.nth(i)
            if not el.is_visible() or not el.is_enabled():
                continue
            href = el.get_attribute("href") or ""
            if _is_disallowed_max_href(href):
                continue
            box = el.bounding_box()
            if not box or box["width"] < 30 or box["width"] > 900 or box["height"] > 110:
                continue
            # Prioritaskan tombol di bagian bawah halaman (sesuai posisi tombol Join di web.max.ru)
            score = box["y"] + (1000.0 if box["y"] >= 300 else 0.0)
            candidates.append((score, el))
    except Exception:
        pass

    if not candidates:
        for role in ("button", "link"):
            rloc = max_page.get_by_role(role, name=SELECTORS["max_join"])
            try:
                for i in range(min(rloc.count(), 8)):
                    el = rloc.nth(i)
                    if not el.is_visible() or not el.is_enabled():
                        continue
                    box = el.bounding_box()
                    if box and box["width"] >= 30 and box["height"] <= 110:
                        score = box["y"] + (1000.0 if box["y"] >= 300 else 0.0)
                        candidates.append((score, el))
            except Exception:
                pass

    if candidates:
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]
    return None


def _is_max_already_joined(max_page: Page) -> Optional[str]:
    """Deteksi apakah saluran/grup MAX sudah diikuti (tombol Mute/Subscribed/Отписаться atau kolom chat muncul)."""
    for role in ("button", "link"):
        loc = max_page.get_by_role(role, name=SELECTORS["max_joined"])
        try:
            for i in range(min(loc.count(), 6)):
                el = loc.nth(i)
                if el.is_visible():
                    box = el.bounding_box()
                    if box and box["y"] >= 260:
                        return " ".join((el.inner_text(timeout=200) or "").split()) or "joined"
        except Exception:
            pass

    loc = max_page.locator("button, [role='button']").filter(has_text=SELECTORS["max_joined"])
    try:
        for i in range(min(loc.count(), 8)):
            el = loc.nth(i)
            if el.is_visible():
                box = el.bounding_box()
                if box and box["y"] >= 260 and box["height"] <= 100:
                    return " ".join((el.inner_text(timeout=200) or "").split()) or "joined"
    except Exception:
        pass

    # Cek jika di bagian bawah terdapat kolom tulis pesan (hanya aktif setelah join grup)
    try:
        composer = max_page.locator("[contenteditable='true'], textarea[placeholder*='message' i], textarea[placeholder*='сообщени' i]").first
        if composer.is_visible(timeout=120):
            box = composer.bounding_box()
            if box and box["y"] >= 350 and box["x"] >= 220:
                return "chat_input_visible"
    except Exception:
        pass

    return None


def follow_max_channel(
    max_page: Page,
    context: BrowserContext,
    take_proof: bool = True,
) -> tuple[str, Optional[Path], Page]:
    """
    Alur tugas MAX (web.max.ru / max.ru):
    1. Buka tab MAX -> jika ada tombol 'Buka saluran' / 'Open channel' / 'Открыть канал', klik dulu.
    2. Tunggu tampilan saluran terbuka di web.max.ru, cari tombol 'Join' di bagian bawah lalu klik.
    3. Tunggu status join terkonfirmasi, lalu ambil screenshot bukti telah bergabung.
    Return: (status, proof_path, active_max_page)
    """
    active_page = max_page
    bring_to_front_cdp(active_page)
    try:
        active_page.wait_for_load_state("domcontentloaded", timeout=20000)
    except PlaywrightTimeoutError:
        pass

    if check_and_retry_network_error(active_page, "max"):
        return ("network_error", None, active_page)
    if is_max_login_required(active_page):
        log("MAX (web.max.ru) belum login di profil Chrome ini.")
        return ("login_required", None, active_page)
    if is_max_unavailable(active_page):
        log("Saluran/grup MAX tidak tersedia atau tautan kadaluarsa.")
        return ("unavailable", None, active_page)

    # Tahap 1: Tunggu tombol 'Buka salurannya' (Open channel / Открыть канал) atau langsung tombol Join
    opened_channel_clicks = 0
    join_btn: Optional[Locator] = None
    poll_started_at = time.time()
    deadline = time.time() + 18.0

    while time.time() < deadline:
        if is_max_login_required(active_page):
            return ("login_required", None, active_page)
        if is_max_unavailable(active_page):
            log("Saluran/grup MAX tidak tersedia atau tidak ditemukan.")
            return ("unavailable", None, active_page)

        # Cek tombol "Buka saluran" / "Open channel" / "Открыть канал" terlebih dahulu (maksimal 2x klik)
        if opened_channel_clicks < 2:
            open_btn = _find_max_open_channel_button(active_page)
            if open_btn is not None:
                open_txt = ""
                try:
                    open_txt = " ".join((open_btn.inner_text(timeout=200) or "").split())
                except Exception:
                    pass
                log(f"Klik tombol buka saluran MAX ('{open_txt or 'Open channel'}')...")
                pages_before = list(context.pages)
                safe_click(open_btn, timeout_ms=8000)
                opened_channel_clicks += 1

                # Tunggu apakah membuka tab web.max.ru baru atau navigasi di tab yang sama
                switch_deadline = time.time() + 4.0
                while time.time() < switch_deadline:
                    new_pages = [p for p in context.pages if p not in pages_before]
                    if new_pages:
                        active_page = new_pages[-1]
                        bring_to_front_cdp(active_page)
                        try:
                            active_page.wait_for_load_state("domcontentloaded", timeout=15000)
                        except PlaywrightTimeoutError:
                            pass
                        break
                    poll_sleep()
                page_delay()
                poll_started_at = time.time()
                continue

        # Tahap 2: Cari tombol Join di bagian bawah saluran web.max.ru
        join_btn = _find_max_join_button(active_page)
        if join_btn is not None:
            break

        # Hanya cek 'already_joined' setelah memberi waktu render minimal 1.5 detik agar tombol Join sempat muncul
        if time.time() - poll_started_at >= 1.5:
            joined_state = _is_max_already_joined(active_page)
            if joined_state:
                log(f"Saluran/grup MAX sudah diikuti sebelumnya ({joined_state}). Mengambil screenshot bukti...")
                interruptible_sleep(0.35 if ACTIVE_SPEED_NAME == "fast" else 0.18)
                proof = save_follow_proof_screenshot(active_page, take_proof=True)
                return ("already_following", proof, active_page)

        poll_sleep()

    if not join_btn:
        log("Tombol Join di web.max.ru tidak ditemukan.")
        save_debug_snapshot(active_page, "max_join_not_found")
        return ("unavailable", None, active_page)

    btn_txt = ""
    try:
        btn_txt = " ".join((join_btn.inner_text(timeout=250) or "").split())
    except Exception:
        pass
    log(f"Klik tombol '{btn_txt or 'Join'}' di MAX (web.max.ru)...")
    if not safe_click(join_btn, timeout_ms=8000):
        log("Gagal mengklik tombol Join di MAX.")
        save_debug_snapshot(active_page, "max_join_click_failed")
        return ("unavailable", None, active_page)

    # Tunggu konfirmasi join (tombol Join hilang atau berubah jadi Mute/Leave/Subscribed)
    confirm_deadline = time.time() + 8.0
    confirmed = False
    while time.time() < confirm_deadline:
        if is_max_login_required(active_page):
            return ("login_required", None, active_page)

        joined_state = _is_max_already_joined(active_page)
        if joined_state:
            log(f"Join saluran/grup MAX terkonfirmasi ({joined_state}).")
            confirmed = True
            break

        # Cek apakah tombol Join sudah hilang dari layar
        if _find_max_join_button(active_page) is None:
            log("Tombol Join MAX sudah menghilang (bergabung terkonfirmasi).")
            confirmed = True
            break

        poll_sleep()

    if not confirmed:
        log("Tombol Join MAX sudah diklik, mengambil screenshot bukti...")

    # Tunggu singkat agar tampilan setelah join terekam jelas di screenshot
    interruptible_sleep(0.45 if ACTIVE_SPEED_NAME == "fast" else 0.22)
    proof = save_follow_proof_screenshot(active_page, take_proof=True)
    return ("followed", proof, active_page)


def _paste_image_via_js_clipboard_event(pr_page: Page, proof_path: Path) -> bool:
    """Kirim synthetic ClipboardEvent('paste') berisi file PNG ke area upload / dokumen pr.social."""
    try:
        b64 = base64.b64encode(proof_path.read_bytes()).decode("ascii")
        dispatched = pr_page.evaluate(
            """([b64Data, fileName]) => {
                const bin = atob(b64Data);
                const bytes = new Uint8Array(bin.length);
                for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
                const file = new File([bytes], fileName, { type: 'image/png' });
                const dt = new DataTransfer();
                dt.items.add(file);

                const targets = [];
                const drop = document.querySelector("[class*='upload' i], [class*='drop' i], [class*='screenshot' i], [class*='paste' i]");
                if (drop) targets.push(drop);
                if (document.activeElement) targets.push(document.activeElement);
                targets.push(document);
                targets.push(window);

                let ok = false;
                for (const t of targets) {
                    try {
                        const ev = new ClipboardEvent('paste', {
                            bubbles: true,
                            cancelable: true,
                            clipboardData: dt,
                        });
                        t.dispatchEvent(ev);
                        ok = true;
                    } catch (e) {}
                }
                return ok;
            }""",
            [b64, proof_path.name],
        )
        return bool(dispatched)
    except Exception as exc:
        log(f"Paste sintetis gagal: {exc}")
        return False


def _paste_image_via_windows_ctrl_v(pr_page: Page, proof_path: Path) -> bool:
    """Salin PNG ke clipboard Windows lalu tekan Ctrl+V langsung pada halaman pr.social."""
    if sys.platform != "win32":
        return False
    try:
        escaped = str(proof_path.resolve()).replace("'", "''")
        ps_cmd = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "Add-Type -AssemblyName System.Drawing; "
            f"$img = [System.Drawing.Image]::FromFile('{escaped}'); "
            "[System.Windows.Forms.Clipboard]::SetImage($img); "
            "$img.Dispose()"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Sta", "-Command", ps_cmd],
            capture_output=True,
            timeout=10,
            check=False,
        )
        if res.returncode != 0:
            return False

        bring_to_front_cdp(pr_page)
        # Fokuskan area dropzone screenshot bila terlihat sebelum Ctrl+V
        drop = find_clickable_by_patterns(pr_page, SELECTORS["upload_screenshot_btn"], timeout_ms=800)
        if drop:
            try:
                drop.focus(timeout=1000)
            except Exception:
                pass
        pr_page.keyboard.press("Control+v")
        return True
    except Exception as exc:
        log(f"Paste Ctrl+V via clipboard Windows gagal: {exc}")
        return False


def _proof_file_payload(proof_path: Path) -> dict:
    """Payload upload mode buffer Playwright.

    Bytes dikirim lewat protokol CDP, bukan file temp, jadi jalur ini tetap
    bekerja walau bot jalan di namespace lain dari Chrome (mis. Ubuntu proot
    di Termux vs Chrome Android). Jangan tambahkan isLocal=True di sini.
    Catatan: event change hasil buffer bernilai isTrusted=false.
    """
    return {
        "name": proof_path.name,
        "mimeType": "image/png",
        "buffer": proof_path.read_bytes(),
    }


def upload_screenshot_and_submit(pr_page: Page, proof_path: Path) -> bool:
    """
    Unggah screenshot bukti ke pr.social (dukung input[type=file], file chooser, dan paste Ctrl+V),
    lalu klik tombol 'Send for review' / 'Send for preview'.
    """
    if not proof_path or not proof_path.exists():
        log("File screenshot bukti tidak ditemukan untuk diunggah.")
        return False

    bring_to_front_cdp(pr_page)
    uploaded = False

    # Strategi 1: Langsung set <input type="file">, mode buffer dulu
    # (aman lintas namespace proot/Android), fallback path file biasa.
    try:
        file_inputs = pr_page.locator("input[type='file']")
        if file_inputs.count() > 0:
            log(f"Mengunggah screenshot bukti ({proof_path.name}) via input file (buffer)...")
            try:
                file_inputs.first.set_input_files(_proof_file_payload(proof_path))
            except Exception:
                file_inputs.first.set_input_files(str(proof_path))
            uploaded = True
    except Exception as exc:
        log(f"Gagal set_input_files langsung: {exc}")

    # Strategi 2: Fallback klik tombol upload via file chooser
    if not uploaded:
        upload_btn = find_clickable_by_patterns(pr_page, SELECTORS["upload_screenshot_btn"], timeout_ms=2500)
        if upload_btn:
            try:
                with pr_page.expect_file_chooser(timeout=4500) as fc_info:
                    safe_click(upload_btn, timeout_ms=5000)
                try:
                    fc_info.value.set_files(_proof_file_payload(proof_path))
                except Exception:
                    fc_info.value.set_files(str(proof_path))
                log(f"Berhasil unggah screenshot bukti ({proof_path.name}) via file chooser.")
                uploaded = True
            except Exception as exc:
                log(f"Gagal unggah via file chooser: {exc}")

    # Strategi 3: Fallback paste Ctrl+V (synthetic ClipboardEvent lalu Windows clipboard Ctrl+V)
    if not uploaded:
        log(f"Mencoba tempel screenshot ({proof_path.name}) via paste (Ctrl+V)...")
        if _paste_image_via_js_clipboard_event(pr_page, proof_path):
            uploaded = True
        elif _paste_image_via_windows_ctrl_v(pr_page, proof_path):
            uploaded = True

    if not uploaded:
        log("Form upload maupun paste screenshot tidak berhasil di pr.social.")
        save_debug_snapshot(pr_page, "upload_screenshot_failed")
        return False

    human_delay(1.0, 1.8)

    # Tunggu tombol 'Send for review' / 'Send for preview' menjadi aktif (enabled)
    submit_btn = find_clickable_by_patterns(pr_page, SELECTORS["submit_proof"], timeout_ms=5000)
    if not submit_btn:
        # Jika input file sudah diset tetapi tombol Send masih disabled, coba bantu trigger dengan paste Ctrl+V
        log("Tombol 'Send for review/preview' belum aktif -> mencoba paste Ctrl+V sebagai fallback...")
        if not _paste_image_via_js_clipboard_event(pr_page, proof_path):
            _paste_image_via_windows_ctrl_v(pr_page, proof_path)
        else:
            human_delay(0.8, 1.3)
            submit_btn = find_clickable_by_patterns(pr_page, SELECTORS["submit_proof"], timeout_ms=3000)
            if not submit_btn:
                _paste_image_via_windows_ctrl_v(pr_page, proof_path)
        if not submit_btn:
            human_delay(0.8, 1.4)
            submit_btn = find_clickable_by_patterns(pr_page, SELECTORS["submit_proof"], timeout_ms=5000)

    if submit_btn:
        txt = ""
        try:
            txt = " ".join((submit_btn.inner_text(timeout=400) or "").split())
        except Exception:
            pass
        log(f"Klik tombol '{txt or 'Send for review'}' untuk mengirim bukti screenshot...")
        if safe_click(submit_btn, timeout_ms=8000, allow_force=False):
            return True
        log("Gagal mengklik tombol 'Send for review/preview'.")
        save_debug_snapshot(pr_page, "submit_proof_click_failed")
        return False

    log("Tombol 'Send for review/preview' tidak ditemukan atau tetap disabled.")
    save_debug_snapshot(pr_page, "submit_proof_not_found")
    return False


def verify_follow_and_next_task(
    pr_page: Page,
    network_mode: str,
    cooldown_seconds: int,
    proof_path: Optional[Path] = None,
    platform: str = "unknown",
) -> bool:
    bring_to_front_cdp(pr_page)
    click_delay()

    # Untuk tugas MAX (atau tugas lain yang memang memakai bukti screenshot), prioritaskan upload/paste -> Send for review/preview
    prefer_screenshot = (platform == "max") or (proof_path is not None and needs_screenshot_proof(pr_page))

    if prefer_screenshot and proof_path:
        if not upload_screenshot_and_submit(pr_page, proof_path):
            # Fallback jika ternyata tugas menyediakan tombol Check my follow
            check_btn = find_clickable_by_patterns(pr_page, SELECTORS["check_follow"], timeout_ms=2000)
            if check_btn:
                log("Fallback klik 'Check my follow/join'...")
                safe_click(check_btn, timeout_ms=8000)
            else:
                return False
    else:
        check_btn = find_clickable_by_patterns(pr_page, SELECTORS["check_follow"], timeout_ms=3000)
        if not check_btn:
            state = handle_task_in_progress_banner(pr_page)
            if state == "resumed_follow":
                check_btn = find_clickable_by_patterns(pr_page, SELECTORS["check_follow"], timeout_ms=4000)

        if check_btn:
            log("Klik 'Check my follow/like'...")
            safe_click(check_btn, timeout_ms=8000)
        else:
            has_file_input = pr_page.locator("input[type='file']").count() > 0
            has_upload_btn = find_clickable_by_patterns(pr_page, SELECTORS["upload_screenshot_btn"], timeout_ms=1000) is not None
            if (has_file_input or has_upload_btn or needs_screenshot_proof(pr_page)) and proof_path:
                if not upload_screenshot_and_submit(pr_page, proof_path):
                    return False
            else:
                log("Tombol 'Check my follow' maupun form unggah screenshot tidak ditemukan.")
                save_debug_snapshot(pr_page, "check_my_follow_not_found")
                return False

    log("Menunggu tombol 'Next task' muncul...")
    next_btn = find_clickable_by_patterns(pr_page, SELECTORS["next_task"], timeout_ms=VERIFY_TIMEOUT)

    if not next_btn:
        if is_follow_check_cooldown(pr_page):
            log("Tugas terkirim dan masuk antrean pengecekan ('Your follows are being checked').")
            handle_cooldown_or_switch_network(pr_page, network_mode, cooldown_seconds)
            return True

        check_again_btn = find_clickable_by_patterns(pr_page, SELECTORS["check_again"], timeout_ms=800)
        if check_again_btn:
            log("Tombol berubah jadi 'Check again' (belum terdeteksi). Mencoba 1x lagi...")
            page_delay()
            safe_click(check_again_btn, timeout_ms=6000)
            next_btn = find_clickable_by_patterns(pr_page, SELECTORS["next_task"], timeout_ms=10000)

    if next_btn:
        click_delay()
        log("Klik 'Next task'...")
        safe_click(next_btn, timeout_ms=8000)
        page_delay()
        return True

    if is_follow_check_cooldown(pr_page):
        handle_cooldown_or_switch_network(pr_page, network_mode, cooldown_seconds)
        return True

    if has_no_tasks(pr_page):
        log("Semua tugas sudah selesai.")
        return True

    if find_clickable_by_patterns(pr_page, SELECTORS["start_task"], timeout_ms=1200):
        log("Tugas berikutnya sudah siap (tombol 'Start' tampil).")
        return True

    log("Verifikasi belum diterima ('Next task' tidak muncul). Membatalkan tugas ini agar lanjut...")
    save_debug_snapshot(pr_page, "next_task_not_found")
    cancel_active_task_completely(pr_page)
    return False


def try_skip_or_cancel(pr_page: Page) -> bool:
    bring_to_front_cdp(pr_page)
    btn = find_clickable_by_patterns(
        pr_page,
        SELECTORS["next_task"] + SELECTORS["skip_task"],
        timeout_ms=2000,
    )
    if btn:
        log("Klik Next task / Skip untuk lanjut ke tugas berikutnya...")
        btn.click()
        human_delay(1.2, 2.0)
        return True

    return cancel_active_task_completely(pr_page)


def inspect_page(page: Page) -> None:
    log(f"URL aktif: {page.url}")
    items = page.locator("button, a, [role='button']")
    count = items.count()
    log(f"Menemukan {count} elemen tombol/link:")
    for i in range(min(count, 80)):
        el = items.nth(i)
        try:
            if not el.is_visible():
                continue
            txt = " ".join((el.inner_text(timeout=300) or "").split())
            href = el.get_attribute("href") or ""
            if txt or href:
                print(f"  [{i}] text={txt!r} | href={href!r}")
        except Exception:
            continue

    label = page.get_by_text(SELECTORS["open_profile_label"]).first
    try:
        if label.is_visible(timeout=1000):
            html = label.locator("xpath=../../..").evaluate("el => el.outerHTML")
            print("\n--- HTML sekitar 'Open the profile and follow it' ---")
            print(html[:2000])
    except Exception:
        pass


def get_main_browser_port_file(browser_channel: str = "chrome") -> Path:
    """Lokasi file DevToolsActivePort untuk profil browser utama."""
    channel = browser_channel.lower()
    if sys.platform == "win32":
        local_app = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
        mapping = {
            "chrome": local_app / "Google" / "Chrome" / "User Data" / "DevToolsActivePort",
            "brave": local_app / "BraveSoftware" / "Brave-Browser" / "User Data" / "DevToolsActivePort",
            "edge": local_app / "Microsoft" / "Edge" / "User Data" / "DevToolsActivePort",
        }
        return mapping.get(channel, mapping["chrome"])

    if sys.platform == "darwin":
        support = Path.home() / "Library" / "Application Support"
        mapping = {
            "chrome": support / "Google" / "Chrome" / "DevToolsActivePort",
            "brave": support / "BraveSoftware" / "Brave-Browser" / "DevToolsActivePort",
            "edge": support / "Microsoft Edge" / "DevToolsActivePort",
        }
        return mapping.get(channel, mapping["chrome"])

    cfg = Path.home() / ".config"
    mapping = {
        "chrome": cfg / "google-chrome" / "DevToolsActivePort",
        "brave": cfg / "BraveSoftware" / "Brave-Browser" / "DevToolsActivePort",
        "edge": cfg / "microsoft-edge" / "DevToolsActivePort",
    }
    return mapping.get(channel, mapping["chrome"])


def parse_devtools_active_port(content: str) -> list[str]:
    """
    Parse isi file DevToolsActivePort (baris 1: port, baris 2: /devtools/browser/<id>).
    Mengembalikan daftar kandidat endpoint CDP yang dicoba berurutan (ws:// dulu lalu http://).
    """
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    if not lines or not lines[0].isdigit():
        return []
    port = lines[0]
    candidates: list[str] = []
    if len(lines) >= 2 and lines[1].startswith("/"):
        candidates.append(f"ws://127.0.0.1:{port}{lines[1]}")
    candidates.append(f"http://127.0.0.1:{port}")
    return candidates


def resolve_cdp_candidates(cdp_url: str, use_main_chrome: bool, browser_channel: str) -> tuple[list[str], Optional[Path]]:
    """Tentukan daftar endpoint CDP target (baik dari browser utama maupun dari --cdp)."""
    if not use_main_chrome and cdp_url.lower() != "auto":
        return ([cdp_url], None)

    port_file = get_main_browser_port_file(browser_channel)
    if not port_file.exists():
        return ([], port_file)

    try:
        raw = port_file.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ([], port_file)

    return (parse_devtools_active_port(raw), port_file)


def run_bot(
    cdp_url: str,
    use_main_chrome: bool,
    browser_channel: str,
    network_mode: str,
    speed_mode: str,
    max_tasks: int,
    keep_tabs: bool,
    inspect_mode: bool,
    cooldown_seconds: int,
    delay_min: Optional[float],
    delay_max: Optional[float],
) -> None:
    configure_speed(speed_mode)
    eff_delay_min = delay_min if delay_min is not None else ACTIVE_SPEED["task_min"]
    eff_delay_max = delay_max if delay_max is not None else ACTIVE_SPEED["task_max"]
    if eff_delay_max < eff_delay_min:
        eff_delay_max = eff_delay_min

    cdp_candidates, port_file = resolve_cdp_candidates(cdp_url, use_main_chrome, browser_channel)
    if not cdp_candidates:
        log(f"File DevToolsActivePort untuk {browser_channel.upper()} utama belum ditemukan di: {port_file}")
        log("Aktifkan remote debugging di browser utamamu terlebih dahulu:")
        log("  1. Buka tab baru -> ketik: chrome://inspect/#remote-debugging")
        log("  2. Centang 'Allow remote debugging for this browser instance'")
        log("  3. Jalankan ulang bot ini (jika muncul popup izin di browser, klik Allow).")
        sys.exit(1)

    completed = 0
    skipped = 0
    consecutive_errors = 0
    active_network = network_mode
    ok_pause_until = 0.0
    dead_task_signatures: set[str] = set()

    with sync_playwright() as p:
        mode_desc = f"{browser_channel} utama (DevToolsActivePort)" if (use_main_chrome or cdp_url.lower() == "auto") else cdp_candidates[0]
        log(
            f"Menghubungkan ke {mode_desc} "
            f"(mode: {active_network}, speed: {ACTIVE_SPEED_NAME}, jeda tugas: {eff_delay_min:.2f}-{eff_delay_max:.2f} dtk) ..."
        )
        browser: Optional[Browser] = None
        last_exc: Optional[Exception] = None
        for endpoint in cdp_candidates:
            try:
                log(f"Mencoba koneksi CDP: {endpoint}")
                browser = connect_over_cdp_compat(p, endpoint)
                break
            except Exception as exc:
                last_exc = exc
                continue

        if browser is None:
            log(f"Gagal terhubung ke browser DevTools: {last_exc}")
            if use_main_chrome or cdp_url.lower() == "auto":
                log("Pastikan jendela browser utamamu sedang terbuka, toggle chrome://inspect/#remote-debugging aktif, dan klik 'Allow' jika muncul konfirmasi di browser.")
            else:
                log("Pastikan Chrome sudah dijalankan lewat start_chrome.bat dengan --remote-debugging-port=9222.")
            sys.exit(1)

        if not browser.contexts:
            log("Tidak ada context browser aktif di Chrome.")
            sys.exit(1)

        context = browser.contexts[0]
        pr_page = get_or_open_pr_social_page(context)
        ensure_logged_in(pr_page)

        if inspect_mode:
            inspect_page(pr_page)
            return

        open_tasks_and_apply_filter(pr_page, active_network)

        while True:
            if max_tasks > 0 and completed >= max_tasks:
                log(f"Target selesai tercapai: {completed} tugas.")
                break

            dismiss_broken_link_modal_if_open(pr_page, timeout_ms=120)

            breaker = detect_circuit_breaker(pr_page)
            if breaker:
                log(f"CIRCUIT BREAKER di pr.social: {breaker}. Bot berhenti demi keamanan akun.")
                break

            if has_no_tasks(pr_page) or is_network_not_linked(pr_page):
                if active_network == "all":
                    switched = False
                    for check_net in ("ok", "max", "instagram", "tiktok"):
                        if get_network_task_count(pr_page, check_net) > 0:
                            if check_net == "ok":
                                ok_pause_until = 0.0
                            if select_network_filter(pr_page, check_net) and not has_no_tasks(pr_page):
                                switched = True
                                break
                    if switched:
                        continue
                log("Semua tugas sudah habis. Automation selesai.")
                break

            if is_follow_check_cooldown(pr_page):
                handle_cooldown_or_switch_network(pr_page, active_network, cooldown_seconds)
                continue

            prefer_ok = active_network == "all" and time.time() >= ok_pause_until
            log(
                f"--- Tugas #{completed + skipped + 1} "
                f"(Selesai: {completed}, Lewati: {skipped}, Mode: {active_network}, Speed: {ACTIVE_SPEED_NAME}) ---"
            )

            social_page: Optional[Page] = None
            extra_tabs: list[Page] = []
            try:
                pending_next = find_clickable_by_patterns(pr_page, SELECTORS["next_task"], timeout_ms=150)
                if pending_next:
                    log("Klik 'Next task'...")
                    safe_click(pending_next, timeout_ms=6000)
                    page_delay()

                result, social_page, expected_platform, expected_action, ok_unavail = start_and_open_social_profile(
                    pr_page,
                    context,
                    active_network,
                    cooldown_seconds,
                    prefer_ok=prefer_ok,
                    dead_signatures=dead_task_signatures,
                )
                if ok_unavail and active_network == "all":
                    ok_pause_until = time.time() + cooldown_seconds

                if result in ("cooldown", "taken"):
                    consecutive_errors = 0
                    continue

                if result != "ok" or not social_page:
                    if has_no_tasks(pr_page) or is_network_not_linked(pr_page):
                        if active_network == "all":
                            continue
                        log("Tugas sudah habis. Selesai.")
                        break
                    consecutive_errors += 1
                    log(f"Gagal membuka tab profil/post target (error beruntun: {consecutive_errors}).")
                    if not try_skip_or_cancel(pr_page):
                        open_tasks_and_apply_filter(pr_page, active_network)
                    if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                        log("Batas error beruntun tercapai. Berhenti.")
                        break
                    continue

                current_task_sig = get_right_panel_signature(pr_page)
                need_proof = needs_screenshot_proof(pr_page)
                same_tab = social_page == pr_page
                platform = detect_platform(social_page.url, fallback_platform=expected_platform)
                action = expected_action if expected_action != "unknown" else "follow"
                log(f"Target terbuka ({platform}/{action}): {social_page.url}")

                breaker = detect_circuit_breaker(social_page)
                if breaker:
                    log(f"CIRCUIT BREAKER di {platform}: {breaker}. Bot berhenti demi keamanan akun.")
                    cancel_active_task_completely(pr_page)
                    if not same_tab and not keep_tabs:
                        try:
                            if not social_page.is_closed():
                                social_page.close()
                        except Exception:
                            pass
                    break

                if platform == "max":
                    status, proof_path, active_max_page = follow_max_channel(social_page, context, take_proof=True)
                    if active_max_page != social_page and active_max_page != pr_page:
                        extra_tabs.append(active_max_page)
                    if status == "login_required":
                        log("Silakan login ke MAX (web.max.ru) di Chrome, lalu tekan Enter di terminal untuk lanjut...")
                        input()
                        status, proof_path, active_max_page2 = follow_max_channel(active_max_page, context, take_proof=True)
                        if active_max_page2 not in (social_page, pr_page) and active_max_page2 not in extra_tabs:
                            extra_tabs.append(active_max_page2)
                elif platform == "ok":
                    if expected_action == "unknown" and any(
                        seg in social_page.url.lower() for seg in ("/topic/", "/photo/", "/video/", "/statuses/")
                    ):
                        action = "like"
                    if action == "like":
                        status, proof_path = like_ok_post(social_page, take_proof=need_proof)
                        if status == "login_required":
                            log("Silakan login ke OK.ru di Chrome, lalu tekan Enter di terminal untuk lanjut...")
                            input()
                            status, proof_path = like_ok_post(social_page, take_proof=need_proof)
                    else:
                        status, proof_path = follow_ok_account(social_page, take_proof=need_proof)
                        if status == "login_required":
                            log("Silakan login ke OK.ru di Chrome, lalu tekan Enter di terminal untuk lanjut...")
                            input()
                            status, proof_path = follow_ok_account(social_page, take_proof=need_proof)
                elif platform == "tiktok":
                    status, proof_path = follow_tiktok_account(social_page, take_proof=need_proof)
                    if status == "login_required":
                        log("Silakan login ke TikTok di Chrome, lalu tekan Enter di terminal untuk lanjut...")
                        input()
                        status, proof_path = follow_tiktok_account(social_page, take_proof=need_proof)
                else:
                    status, proof_path = follow_instagram_account(social_page, take_proof=need_proof)
                    if status == "login_required":
                        log("Silakan login ke Instagram di Chrome, lalu tekan Enter di terminal untuk lanjut...")
                        input()
                        status, proof_path = follow_instagram_account(social_page, take_proof=need_proof)

                if not same_tab and not keep_tabs:
                    for tab in [social_page, *extra_tabs]:
                        try:
                            if tab and tab != pr_page and not tab.is_closed():
                                tab.close()
                        except Exception:
                            pass
                elif same_tab:
                    pr_page.go_back(wait_until="domcontentloaded")

                if status == "action_blocked":
                    cancel_active_task_completely(pr_page)
                    if platform == "instagram" and active_network == "all":
                        next_alt = "ok" if get_network_task_count(pr_page, "ok") > 0 else (
                            "max" if get_network_task_count(pr_page, "max") > 0 else "tiktok"
                        )
                        log(f"Instagram terkena 'Try Again Later' -> otomatis beralih ke {next_alt} untuk sisa sesi ini.")
                        active_network = next_alt
                        select_network_filter(pr_page, next_alt)
                        consecutive_errors = 0
                        continue
                    if platform == "tiktok" and active_network == "all":
                        next_alt = "ok" if get_network_task_count(pr_page, "ok") > 0 else (
                            "max" if get_network_task_count(pr_page, "max") > 0 else "instagram"
                        )
                        log(f"TikTok terkena batas follow -> otomatis beralih ke {next_alt} untuk sisa sesi ini.")
                        active_network = next_alt
                        select_network_filter(pr_page, next_alt)
                        consecutive_errors = 0
                        continue
                    log(f"Akun {platform} sedang terkena pembatasan aksi. Hentikan bot agar akun aman.")
                    break

                if status == "network_error":
                    cancel_active_task_completely(pr_page)
                    consecutive_errors += 1
                    skipped += 1
                    log(f"Koneksi/DNS ke {platform} gagal (ERR_NAME_NOT_RESOLVED). Cek koneksi internet/DNS Windows.")
                    if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                        log("Koneksi ke target terus gagal. Berhenti.")
                        break
                    interruptible_sleep(3.0)
                    continue

                if status in ("followed", "already_following", "liked", "already_liked"):
                    ok = verify_follow_and_next_task(
                        pr_page, active_network, cooldown_seconds, proof_path, platform=platform
                    )
                    if ok:
                        completed += 1
                        consecutive_errors = 0
                        log(f"Tugas {platform} ({action}) selesai. Total selesai: {completed}")
                    else:
                        consecutive_errors += 1
                        skipped += 1
                elif status == "unavailable":
                    skipped += 1
                    consecutive_errors = 0
                    log(f"Akun/halaman {platform} tidak muncul -> langsung ganti ke tugas {platform} lainnya...")
                    report_broken_or_cancel_and_next(
                        pr_page,
                        dead_task_signatures,
                        current_task_sig,
                        active_network,
                    )
                    skip_delay()
                    continue
                else:
                    consecutive_errors += 1
                    skipped += 1
                    try_skip_or_cancel(pr_page)

                if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                    log("Batas error beruntun tercapai. Berhenti.")
                    break

                human_delay(eff_delay_min, eff_delay_max, raw=True)

            except KeyboardInterrupt:
                log("Dihentikan paksa oleh user (Ctrl+C).")
                break
            except Exception as exc:
                consecutive_errors += 1
                log(f"Error tak terduga: {exc}")
                try:
                    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
                    (DEBUG_DIR / "last_error.txt").write_text(
                        f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {exc}\n\n{traceback.format_exc()}",
                        encoding="utf-8",
                    )
                except Exception:
                    pass
                for tab in [social_page, *extra_tabs]:
                    try:
                        if tab and tab != pr_page and not tab.is_closed():
                            save_debug_snapshot(tab, "unexpected_error_target")
                            if not keep_tabs:
                                tab.close()
                    except Exception:
                        pass
                save_debug_snapshot(pr_page, "unexpected_error", dump_open_profile_html=True)
                if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                    log("Terlalu banyak error beruntun. Berhenti.")
                    break
                page_delay()

        log(f"Ringkasan akhir -> Selesai: {completed} | Dilewati/Gagal: {skipped}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Automation tugas MAX (web.max.ru), OK.ru, Instagram, dan TikTok di pr.social"
    )
    parser.add_argument(
        "--cdp",
        default=CDP_URL,
        help="Endpoint Chrome DevTools (default: http://127.0.0.1:9222, atau 'auto' untuk browser utama)",
    )
    parser.add_argument(
        "--use-main-chrome",
        action="store_true",
        help="Hubungkan ke browser utama lewat DevToolsActivePort (aktifkan dulu chrome://inspect/#remote-debugging)",
    )
    parser.add_argument(
        "--browser",
        choices=("chrome", "brave", "edge"),
        default="chrome",
        help="Browser utama saat --use-main-chrome digunakan (default: chrome)",
    )
    parser.add_argument(
        "--network",
        choices=("all", "max", "ok", "instagram", "tiktok"),
        default="all",
        help="Pilih jaringan: all (prioritas OK.ru -> MAX -> Instagram -> TikTok), max, ok, instagram, atau tiktok (default: all)",
    )
    parser.add_argument(
        "--speed",
        choices=("fast", "turbo"),
        default="fast",
        help="Mode kecepatan: fast (cepat & stabil, default) atau turbo (kecepatan maksimal)",
    )
    parser.add_argument("--max-tasks", type=int, default=0, help="Batas jumlah tugas (0 = sampai habis)")
    parser.add_argument("--keep-tabs", action="store_true", help="Jangan tutup tab target setelah selesai")
    parser.add_argument(
        "--cooldown-wait",
        type=int,
        default=COOLDOWN_POLL_SECONDS,
        help="Detik jeda cek ulang saat cooldown / hourly limit (default: 45)",
    )
    parser.add_argument("--delay-min", type=float, default=None, help="Override jeda minimum antar tugas (detik)")
    parser.add_argument("--delay-max", type=float, default=None, help="Override jeda maksimum antar tugas (detik)")
    parser.add_argument("--inspect", action="store_true", help="Cetak tombol/link & HTML sekitar teks Open the profile")
    args = parser.parse_args()

    run_bot(
        cdp_url=args.cdp,
        use_main_chrome=args.use_main_chrome,
        browser_channel=args.browser,
        network_mode=args.network,
        speed_mode=args.speed,
        max_tasks=args.max_tasks,
        keep_tabs=args.keep_tabs,
        inspect_mode=args.inspect,
        cooldown_seconds=args.cooldown_wait,
        delay_min=args.delay_min,
        delay_max=args.delay_max,
    )


if __name__ == "__main__":
    main()
