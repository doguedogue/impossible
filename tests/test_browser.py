import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class PuzzleBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cls.port = sock.getsockname()[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(cls.port),
            ],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(50):
            try:
                urllib.request.urlopen(cls.base_url, timeout=0.2)
                break
            except (urllib.error.URLError, TimeoutError):
                if cls.server.poll() is not None:
                    raise RuntimeError("El servidor de pruebas no pudo iniciar.")
                time.sleep(0.1)
        else:
            raise RuntimeError("El servidor de pruebas no respondió.")

        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.terminate()
        cls.server.wait(timeout=5)

    def setUp(self):
        self.page = self.browser.new_page()
        self.page.set_viewport_size({"width": 1177, "height": 700})
        self.page.set_default_timeout(15000)
        self.page.goto(self.base_url)

    def tearDown(self):
        self.page.close()

    def test_four_by_four_board_colors_manual_move_and_solver_playback(self):
        viewport_height = self.page.evaluate("window.innerHeight")
        self.assertTrue(self.page.locator("#goal-select").is_visible())
        self.assertEqual(self.page.locator("#goal-select option").count(), 6)
        self.assertEqual(self.page.locator("#selected-goal-name").inner_text(), "Horizontal")
        self.assertEqual(self.page.locator("#goal-preview [role='gridcell']").count(), 16)
        game_panel_box = self.page.locator(".game-panel").bounding_box()
        goal_select_box = self.page.locator("#goal-select").bounding_box()
        goal_preview_box = self.page.locator("#goal-preview").bounding_box()
        self.assertGreater(
            goal_select_box["x"],
            game_panel_box["x"] + game_panel_box["width"],
        )
        self.assertLessEqual(
            goal_preview_box["y"] + goal_preview_box["height"],
            viewport_height,
        )

        intro_box = self.page.locator(".intro").bounding_box()
        title_box = self.page.locator(".intro h1").bounding_box()
        lead_box = self.page.locator(".intro .lead").bounding_box()
        self.assertLessEqual(intro_box["height"], 60)
        self.assertLess(abs(title_box["y"] - lead_box["y"]), 30)

        for button_name in ("Resolver", "Reproducir", "Reiniciar"):
            button_box = self.page.get_by_role("button", name=button_name).bounding_box()
            self.assertLessEqual(button_box["y"] + button_box["height"], viewport_height)
        limit_box = self.page.locator("#max-steps").bounding_box()
        self.assertLessEqual(limit_box["y"] + limit_box["height"], viewport_height)

        self.assertEqual(self.page.locator("#max-steps").get_attribute("max"), "100")
        self.assertEqual(self.page.locator("#max-steps").input_value(), "100")
        self.assertEqual(self.page.locator(".tile").count(), 15)
        self.assertEqual(self.page.locator(".board .tile-red").count(), 7)
        self.assertEqual(self.page.locator(".board .tile-light").count(), 8)

        initial_board = self.page.locator("#board").evaluate(
            "(board) => Array.from(board.children, (tile) => "
            "tile.classList.contains('tile-empty') ? 0 : Number(tile.textContent))"
        )
        self.page.locator("#board .tile:not([disabled])").first.click()
        self.assertEqual(self.page.locator("#step-counter").inner_text(), "1 movimiento")

        self.page.get_by_role("button", name="Reiniciar").click()
        reset_board = self.page.locator("#board").evaluate(
            "(board) => Array.from(board.children, (tile) => "
            "tile.classList.contains('tile-empty') ? 0 : Number(tile.textContent))"
        )
        self.assertNotEqual(initial_board, reset_board)
        self.page.locator("#max-steps").fill("100")
        self.page.evaluate("window.scrollTo(0, 0)")
        board_box = self.page.locator("#board").bounding_box()
        solve_box = self.page.get_by_role("button", name="Resolver").bounding_box()

        self.page.get_by_role("button", name="Resolver").click()
        expect(self.page.locator("#search-result")).to_contain_text("· óptima", timeout=30000)
        expect(self.page.locator("#status")).to_have_text(
            "Ruta lista hacia Horizontal. Pulsa Reproducir para verla."
        )
        self.assertGreater(int(self.page.locator("#graph-count").inner_text()), 0)
        self.assertEqual(self.page.locator(".node-frame").first.get_attribute("width"), "150")
        self.assertAlmostEqual(
            float(self.page.locator(".mini-red").first.get_attribute("width")),
            30,
            delta=0.1,
        )
        self.assertAlmostEqual(
            float(self.page.locator(".mini-red").first.get_attribute("height")),
            25,
            delta=0.1,
        )
        self.assertAlmostEqual(
            float(
                self.page.locator(".mini-tile-label").first.evaluate(
                    "(label) => getComputedStyle(label).fontSize"
                ).removesuffix("px")
            ),
            10,
            delta=0.1,
        )
        self.assertEqual(self.page.locator("#graph-scale-value").inner_text(), "1.0× · 100%")
        self.assertGreaterEqual(
            self.page.locator(".graph-scroll").bounding_box()["height"],
            420,
        )

        self.page.get_by_role("button", name="Reducir tamaño de miniaturas").click()
        expect(self.page.locator("#graph-scale-value")).to_have_text("0.9× · 90%")
        self.assertAlmostEqual(
            float(self.page.locator(".node-frame").first.get_attribute("width")),
            150 * 0.9,
            delta=0.1,
        )
        self.page.get_by_role("button", name="Aumentar tamaño de miniaturas").click()
        expect(self.page.locator("#graph-scale-value")).to_have_text("1.0× · 100%")

        self.page.evaluate("window.scrollTo(0, 0)")
        final_board_box = self.page.locator("#board").bounding_box()
        final_solve_box = self.page.get_by_role("button", name="Resolver").bounding_box()
        game_panel_box = self.page.locator(".game-panel").bounding_box()
        search_panel_box = self.page.locator("#search-panel").bounding_box()
        self.assertAlmostEqual(board_box["x"], final_board_box["x"], delta=1)
        self.assertAlmostEqual(board_box["y"], final_board_box["y"], delta=1)
        self.assertAlmostEqual(solve_box["x"], final_solve_box["x"], delta=1)
        self.assertAlmostEqual(solve_box["y"], final_solve_box["y"], delta=1)
        self.assertAlmostEqual(game_panel_box["height"], search_panel_box["height"], delta=1)
        self.assertTrue(
            self.page.locator(".graph-scroll").evaluate(
                "(graph) => graph.scrollWidth > graph.clientWidth"
            )
        )
        self.assertEqual(
            self.page.locator(".graph-scroll").evaluate(
                "(graph) => getComputedStyle(graph).overflowX"
            ),
            "auto",
        )
        root_y = self.page.locator('.graph-node[data-depth="0"]').first.bounding_box()["y"]
        deepest = self.page.locator(".graph-node").evaluate_all(
            "(nodes) => Math.max(...nodes.map((node) => Number(node.dataset.depth)))"
        )
        deepest_y = self.page.locator(f'.graph-node[data-depth="{deepest}"]').first.bounding_box()["y"]
        self.assertGreater(deepest_y, root_y)

        started = time.monotonic()
        self.page.get_by_role("button", name="Reproducir").click()
        expect(self.page.locator("#step-counter")).to_have_text("1 movimiento", timeout=5000)
        self.assertGreaterEqual(time.monotonic() - started, 0.45)

    def test_configured_limit_is_reported(self):
        self.page.locator("#max-steps").fill("0")
        self.page.get_by_role("button", name="Resolver").click()
        self.page.get_by_text(
            "No se encontró una ruta hacia Horizontal dentro del límite de 0 pasos.",
            exact=True,
        ).wait_for(timeout=15000)

    def test_selects_configuration_and_reports_impossible_target(self):
        self.page.locator("#goal-select").select_option("imposible")
        expect(self.page.locator("#selected-goal-name")).to_have_text("Imposible")
        expect(self.page.locator("#goal-preview")).to_have_attribute(
            "aria-label", "Configuración objetivo Imposible"
        )
        self.assertGreater(
            self.page.locator("#goal-preview [role='gridcell']").count(),
            0,
        )

        self.page.get_by_role("button", name="Resolver").click()

        expect(self.page.locator("#search-goal-name")).to_have_text("Imposible")
        expect(self.page.locator("#search-result")).to_have_text("Sin solución")
        expect(self.page.locator("#status")).to_have_text(
            "La posición actual no puede alcanzar la configuración Imposible."
        )

    def test_vertical_target_starts_with_a_nearby_board_and_solves(self):
        self.page.locator("#goal-select").select_option("vertical")
        expect(self.page.locator("#step-counter")).to_have_text("0 movimientos")
        expect(self.page.locator("#status")).to_contain_text(
            "tablero mezclado para ese objetivo"
        )

        self.page.get_by_role("button", name="Resolver").click()

        expect(self.page.locator("#status")).to_contain_text(
            "Ruta lista hacia Vertical", timeout=30000
        )
        self.assertLessEqual(
            int(self.page.locator("#search-result").inner_text().split()[0]),
            28,
        )


if __name__ == "__main__":
    unittest.main()
