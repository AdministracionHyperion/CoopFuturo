import asyncio
import os
import sys
import urllib.parse

from dotenv import load_dotenv
from playwright.async_api import async_playwright

load_dotenv()

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def mask_phone(value: str) -> str:
    digits = "".join(filter(str.isdigit, value))
    if len(digits) < 4:
        return "***"
    return f"***{digits[-4:]}"


async def send_whatsapp_rpa(phone_number: str, message: str):
    if not enabled("ENABLE_WHATSAPP_RPA") or not enabled("WHATSAPP_RPA_CONFIRM_SEND"):
        print("Blocked: WhatsApp RPA send requires ENABLE_WHATSAPP_RPA=true and WHATSAPP_RPA_CONFIRM_SEND=true.")
        return {"status": "blocked", "reason": "rpa_send_disabled"}

    phone_clean = "".join(filter(str.isdigit, phone_number))
    if not phone_clean:
        return {"status": "blocked", "reason": "invalid_phone"}

    encoded_message = urllib.parse.quote(message)
    url = f"https://web.whatsapp.com/send?phone={phone_clean}&text={encoded_message}"
    user_data_dir = os.getenv("WHATSAPP_RPA_SESSION_DIR", ".local/whatsapp_session")

    print(f"[RPA] Opening WhatsApp Web for {mask_phone(phone_number)}...")

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch_persistent_context(
                user_data_dir,
                headless=False,
            )
            pages = browser.pages
            page = pages[0] if pages else await browser.new_page()
            await page.goto(url, wait_until="domcontentloaded")

            input_box = page.locator(
                'div[contenteditable="true"][data-tab="10"], div[contenteditable="true"][role="textbox"]'
            ).last

            await input_box.wait_for(state="visible", timeout=120000)
            await input_box.focus()
            await page.keyboard.press("Enter")
            await asyncio.sleep(3)
            await browser.close()
            print(f"[RPA] Message sent to {mask_phone(phone_number)}.")
            return {"status": "sent"}
    except Exception as exc:
        print(f"[RPA] Send failed: {exc}")
        return {"status": "error", "detail": str(exc)}


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        test_phone = sys.argv[1]
        test_msg = " ".join(sys.argv[2:])
        asyncio.run(send_whatsapp_rpa(test_phone, test_msg))
    else:
        print("Usage: python whatsapp_rpa.py <phone_with_country_code> <message>")
