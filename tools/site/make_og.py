"""OUTIL DU SITE : refait site/og.png (aperçu des liens partagés) depuis tools/site/og.html, avec Playwright + Chrome.
    python tools/site/make_og.py [--chrome /usr/bin/google-chrome]
La forme d'onde vient de la piste de la platine (tools/site/deck_track.py, fichier wf.json à côté)."""
import argparse, json, pathlib, tempfile, asyncio
ROOT = pathlib.Path(__file__).resolve().parents[2]

async def main(chrome):
    from playwright.async_api import async_playwright
    html = (ROOT / "tools/site/og.html").read_text("utf-8").replace("WFDATA", (ROOT / "tools/site/wf.json").read_text("utf-8"))
    tmp = ROOT / "tools/site/_og.html"; tmp.write_text(html, "utf-8")
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=chrome) if chrome else await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1280, "height": 640})
        await pg.goto(tmp.as_uri()); await pg.wait_for_timeout(800)
        await pg.screenshot(path=str(ROOT / "site/og.png")); await b.close()
    tmp.unlink()

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--chrome", default=None)
    asyncio.run(main(ap.parse_args().chrome))
