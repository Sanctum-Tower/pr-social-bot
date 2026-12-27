#!/usr/bin/env python3
"""Tes asap jembatan Android: Playwright (Ubuntu proot) -> Chrome HP via CDP.

Tidak mengerjakan tugas pr.social apa pun. Hanya memeriksa operasi yang
dipakai bot, di tab tes sementara yang ditutup lagi setelahnya:

  1. connect_over_cdp (no_defaults=True bila Playwright mendukungnya)
  2. contexts[0] tersedia
  3. new_page + set_content
  4. screenshot menghasilkan bytes PNG
  5. keyboard.press / locator.fill
  6. set_input_files mode buffer (tanpa file temp) + nilai isTrusted event-nya
  7. CDP Page.bringToFront

Jalankan lewat:  bash android/run-smoke-test.sh
Hasil PASS/FAIL per item dicetak; tempelkan keluaran mentahnya bila melapor.
"""

import os
import sys
import time

CDP_URL = os.environ.get("CDP_URL", "http://127.0.0.1:9222")

results = []


def record(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def mem_info():
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return line.strip()
    except OSError:
        pass
    return "MemAvailable tidak terbaca"


def rss_info():
    try:
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return line.strip()
    except OSError:
        pass
    return "VmRSS tidak terbaca"


def main():
    print(f"CDP: {CDP_URL}")
    print(mem_info())

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        record("import playwright", False, str(exc))
        return 1

    with sync_playwright() as pw:
        started = time.time()
        browser = None
        try:
            # no_defaults=True mencegah Playwright mengubah pengaturan
            # download/viewport bawaan browser yang sudah login.
            # Playwright lama belum punya parameter ini -> fallback.
            try:
                browser = pw.chromium.connect_over_cdp(
                    CDP_URL, no_defaults=True, timeout=15000
                )
                record("connect_over_cdp(no_defaults=True)", True,
                       f"{time.time() - started:.1f}s")
            except TypeError:
                browser = pw.chromium.connect_over_cdp(CDP_URL, timeout=15000)
                record("connect_over_cdp (tanpa no_defaults, Playwright lama)",
                       True, f"{time.time() - started:.1f}s")
        except Exception as exc:  # noqa: BLE001 - laporkan apa adanya
            record("connect_over_cdp", False, repr(exc))
            return 1

        try:
            contexts = browser.contexts
            record("browser.contexts[0]", bool(contexts),
                   f"{len(contexts)} context")
            if not contexts:
                return 1
            context = contexts[0]

            page = None
            try:
                page = context.new_page()
                record("context.new_page()", True)
            except Exception as exc:  # noqa: BLE001
                record("context.new_page()", False, repr(exc))
                return 1

            try:
                page.set_content(
                    "<title>smoke</title>"
                    "<input id='t' type='text'>"
                    "<input id='f' type='file'>"
                    "<script>"
                    "window.__trusted=null;window.__files=0;"
                    "document.getElementById('f').addEventListener('change',"
                    "function(e){window.__trusted=e.isTrusted;"
                    "window.__files=e.target.files.length;});"
                    "</script>"
                )
                record("page.set_content()", True)
            except Exception as exc:  # noqa: BLE001
                record("page.set_content()", False, repr(exc))

            try:
                shot = page.screenshot()
                record("page.screenshot()", shot[:8] == b"\x89PNG\r\n\x1a\n",
                       f"{len(shot)} bytes")
            except Exception as exc:  # noqa: BLE001
                record("page.screenshot()", False, repr(exc))
                shot = b""

            try:
                page.locator("#t").fill("halo")
                value = page.locator("#t").input_value()
                record("locator.fill()", value == "halo", repr(value))
            except Exception as exc:  # noqa: BLE001
                record("locator.fill()", False, repr(exc))

            try:
                page.locator("#t").press("End")
                page.keyboard.press("!")
                value = page.locator("#t").input_value()
                record("keyboard.press()", value.endswith("!"), repr(value))
            except Exception as exc:  # noqa: BLE001
                record("keyboard.press()", False, repr(exc))

            # Upload bukti: mode buffer dikirim lewat protokol, jadi tidak
            # ada file temp dan namespace proot/Android tidak relevan.
            # JANGAN pakai isLocal=True di sini (namespace berbeda).
            # Catatan: event change-nya isTrusted=false; apakah pr.social
            # menerimanya hanya bisa dibuktikan di lapangan.
            try:
                png = shot or (
                    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
                    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
                    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
                    b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
                )
                page.locator("#f").set_input_files(
                    {"name": "proof.png", "mimeType": "image/png", "buffer": png}
                )
                page.wait_for_timeout(500)
                trusted = page.evaluate("window.__trusted")
                files = page.evaluate("window.__files")
                record("set_input_files(buffer)", files == 1,
                       f"files={files}, event isTrusted={trusted}")
            except Exception as exc:  # noqa: BLE001
                record("set_input_files(buffer)", False, repr(exc))

            try:
                session = context.new_cdp_session(page)
                session.send("Page.bringToFront")
                record("CDP Page.bringToFront", True,
                       "tab dibawa ke depan; aplikasi Chrome tetap harus "
                       "di foreground (layar menyala)")
            except Exception as exc:  # noqa: BLE001
                record("CDP Page.bringToFront", False, repr(exc))

            print(rss_info())
            print(mem_info())

            try:
                page.close()
                record("page.close() tab tes", True)
            except Exception as exc:  # noqa: BLE001
                record("page.close() tab tes", False, repr(exc))
        finally:
            # Jangan browser.close(): itu bisa menutup Chrome HP pengguna.
            pass

    failed = [name for name, ok, _ in results if not ok]
    print()
    print(f"Ringkasan: {len(results) - len(failed)}/{len(results)} PASS")
    if failed:
        print("Gagal: " + ", ".join(failed))
        return 1
    print("Jembatan CDP sehat. Lanjut tes 1 tugas dengan jeda santai.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
