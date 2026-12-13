import tempfile
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

from studio_x.command_center import make_server


class FactoryBrowserTest(unittest.TestCase):
    def test_setup_guidance_visible_without_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = make_server(Path(tmp) / "private", Path(__file__).resolve().parents[1], port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch()
                    try:
                        page = browser.new_page(viewport={"width": 1440, "height": 900})
                        page.goto(f"http://127.0.0.1:{server.server_address[1]}")
                        expect(page.get_by_role("heading", name="Environment readiness")).to_be_visible()
                        expect(page.get_by_text("Factory not enabled", exact=True)).to_be_visible()
                        expect(page.get_by_text("Godot fixture validation — Not verified here")).to_be_visible()
                        page.get_by_text("Setup and validation commands", exact=True).click()
                        expect(page.get_by_text("GODOT_IMAGE_ID=$(docker image inspect", exact=False)).to_be_visible()
                        page.set_viewport_size({"width": 390, "height": 844})
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
                    finally:
                        browser.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()

    def test_native_upload_and_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "private"
            server = make_server(root, Path(__file__).resolve().parents[1], port=0)
            server.app.store.create_project("alpha", "Alpha", "godot")
            release = threading.Event()
            entered = threading.Event()
            def adapter(stage, request, output):
                if stage == "design":
                    entered.set()
                    if not release.wait(20):
                        raise RuntimeError("fixture timeout")
                (output / "evidence.txt").write_text("fixture")
                return {"status": "succeeded", "artifacts": ["evidence.txt"]}
            server.app.enable_factory(adapter, "Fixture provider")
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{server.server_address[1]}"
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch()
                    try:
                        page = browser.new_page(viewport={"width": 1440, "height": 900})
                        page.goto(url + "/?project=alpha")
                        page.get_by_role("link", name="Open autonomous factory").click()
                        page.get_by_label("Game idea").fill("Survive waves")
                        page.get_by_label("Base assets (optional)").set_input_files({
                            "name": "hero.png", "mimeType": "image/png", "buffer": b"fixture"})
                        page.get_by_role("checkbox").check()
                        page.get_by_role("button", name="Start autonomous build").click()
                        self.assertTrue(entered.wait(5))
                        expect(page.locator("#factory-status")).to_have_text("Build active")
                        expect(page.locator("#factory-stage-design")).to_contain_text("Active")
                        page.set_viewport_size({"width": 390, "height": 844})
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
                        release.set()
                        expect(page.locator("#factory-status")).to_have_text("Pipeline stages complete", timeout=15000)
                        expect(page.locator("#factory-stage-package")).to_have_text("Complete")
                        expect(page.get_by_role("link", name="Download Godot source ZIP")).to_have_count(0)
                    finally:
                        browser.close()
            finally:
                release.set()
                server.app.factory_panel.join()
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()
