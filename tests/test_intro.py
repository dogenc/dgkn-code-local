"""Start-Intro: rendert in allen Größen, endet von selbst und lässt sich per Taste überspringen."""
import asyncio

from textual.app import App

from dgkn_code import intro
from dgkn_code.intro import IntroScreen, MatrixRain, logo_rows


def test_logo_rows_have_equal_width():
    rows = logo_rows()
    assert len(rows) == 5 and len({len(r) for r in rows}) == 1


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def render_at(t, w=100, h=30):
    class Sized(MatrixRain):  # feste Größe ohne laufende App
        @property
        def size(self):
            return type("S", (), {"width": w, "height": h})()

    clock = FakeClock()
    rain = Sized(seed=1, clock=clock)
    clock.now = t
    return rain.render().plain


def test_logo_and_texts_appear_over_time():
    early, late = render_at(0.1), render_at(intro.T_COPY + 0.3)
    assert "█" not in early
    assert "█" in late and intro.NAME in late and intro.COPYRIGHT in late


def test_tiny_terminal_falls_back_to_text():
    frame = render_at(3.0, w=30, h=8)
    assert "dgkn Code" in frame
    assert "© DGKN@Labs" in frame


def test_splash_brand():
    assert intro.LOGO_TEXT == "dgkn Code"
    assert intro.COPYRIGHT == "© DGKN@Labs"


def test_blue_wordmark_stays_lit_at_four_second_cut():
    assert intro.T_END == 4.0
    logo = logo_rows()
    frame = render_at(intro.T_END - 0.01).splitlines()
    x, y = (100 - len(logo[0])) // 2, 30 // 2 - 5
    for row, line in enumerate(logo):
        assert all(frame[y + row][x + col] == char for col, char in enumerate(line) if char != " ")
    assert all(int(color[5:7], 16) > int(color[1:3], 16) for color in intro.BLUES)


class Host(App):
    def __init__(self):
        super().__init__()
        self.closed = False

    def on_mount(self):
        self.push_screen(IntroScreen(), lambda _r: setattr(self, "closed", True))


def test_key_skips_intro():
    async def run():
        app = Host()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            assert isinstance(app.screen, IntroScreen)
            await pilot.press("space")
            await pilot.pause(0.1)
            return app.closed
    assert asyncio.run(run())


def test_intro_ends_by_itself(monkeypatch):
    monkeypatch.setattr(intro, "T_END", 0.3)

    async def run():
        app = Host()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.6)
            return app.closed
    assert asyncio.run(run())
