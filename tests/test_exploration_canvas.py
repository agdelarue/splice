"""Exercise the shipped provider, HTTP assets and browser. Only the chat SDK callback adapter is simulated."""

from __future__ import annotations

import json
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from test_exploration import BOARD, PERSONAL, TEAM, proposal

from conftest import KIT
from delivery import exploration
from delivery.kit import EXPLORATION_PANEL

ADAPTER = """
export class CanvasError extends Error {}
export const createCanvas = canvas => canvas;
export async function joinSession({canvases}) {
  const [canvas] = canvases;
  const ctx = { session: {sessionId:'chat', log() {}}, instanceId:'panel', workingDirectory:process.cwd(),
                input:{topic:'delivery-attention'} };
  const panel = await canvas.open(ctx);
  if ((await canvas.open(ctx)).url !== panel.url) throw Error('Server not reused');
  for (const change of [{workingDirectory:'..'}, {input:{topic:'../delivery-attention'}}]) {
    const refused = await canvas.open({...ctx,...change}).then(() => false, err => err instanceof CanvasError);
    if (!refused) throw Error('Expected constrained access');
  }
  process.stdout.write(JSON.stringify({...panel, id:canvas.id}) + '\\n');
  process.stdin.on('end', () => canvas.onClose(ctx)).resume();
}
"""


@contextmanager
def provider(root: Path, label: str):
    shutil.copytree(KIT / EXPLORATION_PANEL, root / EXPLORATION_PANEL)
    sdk = root / "node_modules/@github/copilot-sdk"
    sdk.mkdir(parents=True)
    (sdk / "package.json").write_text('{"exports":{"./extension":"./adapter.mjs"}}\n')
    (sdk / "adapter.mjs").write_text(ADAPTER)
    files = proposal()
    files[BOARD] = (
        files[BOARD]
        .replace("Delivery attention", label)
        .replace("## Open questions", "Extra background.\n\n" * 30 + "## Open questions")
    )
    files[TEAM] += "[Costs](#costs)\n\n" + "Details.\n\n" * 30 + "## Costs\n\nOriginal finding\n"
    files[BOARD] = files[BOARD].replace("[Team](design-team.md)", "[Team][team-design]")
    files[BOARD] += (
        "[The goal](thinking.md) [Research](https://example.org/report) "
        "[Detail](design-team.md#costs)\n\n[team-design]: design-team.md\n"
    )
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text)
    with subprocess.Popen(
        ["node", f"{EXPLORATION_PANEL}/extension.mjs"],
        cwd=root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            panel = json.loads(process.stdout.readline())
            assert panel["id"] == "splice-exploration" and label in panel["title"]
            yield panel["url"]
        finally:
            process.stdin.close()
            process.wait(timeout=10)
            assert process.returncode == 0


@pytest.fixture
def browser():
    options = webdriver.ChromeOptions()
    # Hosted runners pair ChromeDriver with stable Chrome, not their separate Chromium snapshot.
    options.binary_location = shutil.which("google-chrome") or shutil.which("chromium")
    options.add_argument("--headless=new")
    options.add_argument("--window-size=740,550")
    options.add_argument("--disable-background-networking")
    options.add_argument("--disable-sync")
    service = Service(shutil.which("chromedriver"), log_output=subprocess.STDOUT)
    with webdriver.Chrome(service=service, options=options) as driver:
        yield driver


@pytest.mark.spec("EXI-PANEL-2", "EXI-PANEL-4", "EXP-VIEW-3", "EXP-END-6")
def test_isolated_provider_reads_only_the_bound_copy_and_linked_designs(tmp_path: Path, browser) -> None:
    first, second = tmp_path / "one", tmp_path / "two"
    wait = WebDriverWait(browser, 5)
    with provider(first, "First copy") as one, provider(second, "Second copy") as two:
        browser.get(one)
        wait.until(lambda d: "First copy" in d.find_element(By.ID, "board").text)
        browser.find_element(By.CSS_SELECTOR, "summary").click()
        original = browser.current_window_handle
        browser.switch_to.new_window("tab")
        browser.get(two)
        wait.until(lambda d: "Second copy" in d.find_element(By.ID, "board").text)
        wait.until(lambda d: d.find_element(By.CSS_SELECTOR, "#board button")).click()
        assert "Team" in browser.find_element(By.ID, "design").text
        (first / BOARD).write_text((first / BOARD).read_text().replace("First copy", "Changed first"))
        browser.switch_to.window(original)
        wait.until(lambda d: "Changed first" in d.find_element(By.ID, "board").text)
        assert browser.find_element(By.CSS_SELECTOR, "details").get_property("open")
        (first / TEAM).unlink()
        (first / TEAM).symlink_to(second / PERSONAL)
        wait.until(lambda d: "unavailable" in d.find_element(By.ID, "status").text)
        assert "Second copy" not in browser.find_element(By.TAG_NAME, "body").text
        browser.close()
        browser.switch_to.window(browser.window_handles[0])
        assert "Team" in browser.find_element(By.ID, "design").text
        browser.find_element(By.ID, "back").click()
        assert "Second copy" in browser.find_element(By.ID, "board").text
        assert not browser.find_element(By.CSS_SELECTOR, "details").get_property("open")


@pytest.mark.spec("EXI-FILE-3", "EXI-PANEL-2", "EXP-VIEW-1", "EXP-VIEW-2")
def test_single_section_entry_and_escaped_links_agree_across_checker_and_panel(tmp_path: Path, browser) -> None:
    with provider(tmp_path, "Check links") as url:
        board = tmp_path / BOARD
        text = board.read_text().replace("[Team][team-design]", "[Team](./design-team.md#costs)")
        text = text.replace("[Detail](design-team.md#costs)", "")
        files = {path: (tmp_path / path).read_text() for path in (TEAM, PERSONAL)}

        def save(content: str) -> list[str]:
            board.write_text(content)
            return exploration.topic_errors("delivery-attention", {**files, BOARD: content}, {}, [BOARD])

        assert not save(text)
        browser.get(url)
        wait = WebDriverWait(browser, 5)
        wait.until(lambda d: d.find_element(By.XPATH, "//button[.='Team']")).click()
        assert browser.find_element(By.ID, "design").get_property("scrollTop") > 0
        browser.find_element(By.ID, "back").click()
        assert any("anchor" in error for error in save(text.replace("#costs", "#missing")))
        assert any("out-of-topic" in error for error in save(text.replace("./design-team", "../other/design-team")))
        wait.until(lambda d: "unavailable" in d.find_element(By.ID, "status").text)
        assert not save(text)
        wait.until(lambda d: d.find_element(By.ID, "status").text == "Live board")


@pytest.mark.spec("EXI-PANEL-3", "EXP-VIEW-1", "EXP-VIEW-2", "EXP-VIEW-5", "EXP-VIEW-6", "EXP-BOARD-7")
def test_live_board_preserves_place_and_frozen_design_until_show_latest(tmp_path: Path, browser) -> None:
    wait = WebDriverWait(browser, 5)

    def element(selector):
        return browser.find_element(By.CSS_SELECTOR, selector)

    def offset():
        return browser.execute_script("return document.querySelector('summary').getBoundingClientRect().top")

    with provider(tmp_path, "Shared") as url:
        browser.get(url)
        wait.until(lambda d: element("#status").text == "Live board")
        element("summary").click()
        browser.execute_script("document.querySelector('summary').scrollIntoView()")
        original = offset()
        board = tmp_path / BOARD
        board.write_text(board.read_text().replace("## Goal", "## Goal\n\nAdditional goal.\n\n"))
        wait.until(lambda d: "Additional goal" in element("#board").text)
        assert offset() == pytest.approx(original, abs=1)
        assert element("details").get_property("open")
        browser.execute_script("document.querySelector('#board button').scrollIntoView({block:'nearest'})")
        opened_at = offset()
        element("#board button").click()
        original_text = element("#design").text
        (tmp_path / PERSONAL).write_text("# Unrelated change\n")
        board.write_text(board.read_text().replace("Additional goal.", "New background.\n\n" * 12))
        wait.until(lambda d: "New background" in element("#board").get_property("textContent"))
        assert not element("#latest").is_displayed() and element("#design").text == original_text
        team = tmp_path / TEAM
        team.write_text(team.read_text().replace("Original finding", "Interim finding"))
        wait.until(lambda d: element("#latest").is_displayed())
        element("#design button:last-child").click()
        assert element("#design").text == original_text and element("#design").get_property("scrollTop") > 0
        team.write_text(team.read_text().replace("Interim finding", "Latest finding"))
        board.write_text(board.read_text().replace("New background.", "Latest background."))
        wait.until(lambda d: "Latest background" in element("#board").get_property("textContent"))
        assert "Original finding" in element("#design").text
        element("#latest").click()
        assert "Latest finding" in element("#design").text and not element("#latest").is_displayed()
        element("#back").click()
        assert element("details").get_property("open")
        assert offset() == pytest.approx(opened_at, abs=1)
        browser.find_element(By.XPATH, "//button[.='Detail']").click()
        assert element("#design").get_property("scrollTop") > 0
