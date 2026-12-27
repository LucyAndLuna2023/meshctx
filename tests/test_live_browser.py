"""30 offline tasks × 3 repetitions with a real browser, no network or personal tabs."""
import pytest
from src.browser_tool import BrowserTool
from src.core.browser_safety import BrowserSafetyGate


@pytest.mark.ui
@pytest.mark.asyncio
async def test_verified_browser_tasks():
    tool = BrowserTool()
    gate = BrowserSafetyGate(tool=tool)
    await gate.authorize()
    try:
        assert tool._page is not None
        await tool._page.route("**/*", lambda route: route.abort())
        for run in range(3):
            for task in range(30):
                text = f"draft-{run}-{task}"
                delay = (0, 20, 100)[task % 3]
                await tool._page.set_content(f"""
                    <textarea id="draft"></textarea><button onclick="setTimeout(
                      ()=>document.querySelector('output').textContent=draft.value,{delay})">
                      Preview</button><output></output>""")
                await tool.snapshot()
                ref = await tool._page.locator("button").get_attribute("data-ref")
                stale = await gate.execute({"type":"click","ref":ref})
                await tool._page.evaluate("document.body.prepend(document.createElement('button'))")
                await tool.snapshot()
                assert not (await gate.confirm(stale["action_id"],True))["ok"]
                assert not await tool._page.locator('[data-ref="'+ref+'"]').count()
                write = await gate.execute({"type":"type","ref":"#draft","text":text})
                assert (await gate.confirm(write["action_id"],True))["verified"]
                ref = await tool._page.locator("button").last.get_attribute("data-ref")
                job = await gate.execute({"type":"click", "ref":ref,
                                          "expected":{"selector":"output","text":text}})
                assert await tool._page.locator("output").inner_text() == ""
                assert (await gate.confirm(job["action_id"],True))["verified"]
                assert await tool._page.locator("output").inner_text() == text
                assert not (await gate.confirm(job["action_id"],True))["ok"]
    finally:
        await gate.revoke()
