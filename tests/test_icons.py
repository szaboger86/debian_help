"""Az ikonmodul (sugo/icons.py) és az ikonok bekötésének tesztjei."""
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolButton  # noqa: E402

app = QApplication.instance() or QApplication([])

from sugo import icons  # noqa: E402
from sugo.main_window import MainWindow  # noqa: E402
from sugo.topic_tree import KIND_ROLE  # noqa: E402
from tests.test_gui import GuiTestCase  # noqa: E402


def make_theme(root: Path, name: str, files: dict[str, str]) -> None:
    """Kis teszt-ikontéma: files = {ikonnév: szín}, mindegyik 16x16-os egyszínű PNG."""
    theme = root / name
    (theme / "16x16" / "actions").mkdir(parents=True)
    (theme / "index.theme").write_text(
        "[Icon Theme]\nName=Teszt\nDirectories=16x16/actions\n\n[16x16/actions]\nSize=16\nType=Fixed\n",
        encoding="utf-8")
    for icon_name, color in files.items():
        img = QImage(16, 16, QImage.Format.Format_ARGB32)
        img.fill(QColor(color))
        img.save(str(theme / "16x16" / "actions" / f"{icon_name}.png"))


def center_color(icon: QIcon, size=16) -> str:
    return icon.pixmap(QSize(size, size)).toImage().pixelColor(size // 2, size // 2).name()


class IconStateCase(unittest.TestCase):
    """A QIcon globális állapotát (téma, keresési útvonalak) minden teszt után visszaállítja."""

    def setUp(self):
        self._saved = (QIcon.themeName(), QIcon.themeSearchPaths(), QIcon.fallbackThemeName())
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        QIcon.setThemeName(self._saved[0])
        QIcon.setThemeSearchPaths(self._saved[1])
        QIcon.setFallbackThemeName(self._saved[2])
        self._tmp.cleanup()


class TestPickAndTint(IconStateCase):
    def use_theme(self, files):
        make_theme(self.dir, "teszt", files)
        QIcon.setThemeSearchPaths([str(self.dir)])
        QIcon.setThemeName("teszt")

    def test_falls_back_to_qt_icon_when_the_theme_has_none_of_the_names(self):
        QIcon.setThemeName("")
        icon = icons.pick_icon(("nincs-ilyen", "nincs-ilyen-symbolic"), icons.SP.SP_DirIcon)
        self.assertFalse(icon.isNull())
        self.assertFalse(icon.pixmap(QSize(16, 16)).isNull())

    def test_first_existing_candidate_wins_in_order(self):
        self.use_theme({"masodik": "#ff0000", "elso": "#00ff00"})
        icon = icons.pick_icon(("elso", "masodik"), icons.SP.SP_DirIcon)
        self.assertEqual(center_color(icon), "#00ff00")
        icon = icons.pick_icon(("hianyzik", "masodik", "elso"), icons.SP.SP_DirIcon)
        self.assertEqual(center_color(icon), "#ff0000")

    def test_symbolic_variant_is_used_when_only_that_exists(self):
        """Adwaita: csak a -symbolic nevek vannak meg."""
        self.use_theme({"document-save-symbolic": "#0000ff"})
        icon = icons.pick_icon(("document-save", "document-save-symbolic"), icons.SP.SP_DialogSaveButton)
        self.assertEqual(center_color(icon), "#0000ff")

    def test_tint_keeps_alpha_and_recolors(self):
        img = QImage(16, 16, QImage.Format.Format_ARGB32)
        img.fill(QColor(0, 0, 0, 0))
        for x in range(8):
            for y in range(16):
                img.setPixelColor(x, y, QColor(10, 20, 30, 255))                # bal fele opak
        src = QIcon(QPixmap.fromImage(img))
        tinted = icons.tint_icon(src, "#ffffff", sizes=(16,))
        out = tinted.pixmap(QSize(16, 16)).toImage()
        self.assertEqual(out.pixelColor(2, 8).name(), "#ffffff")
        self.assertEqual(out.pixelColor(2, 8).alpha(), 255)
        self.assertEqual(out.pixelColor(12, 8).alpha(), 0)                      # az átlátszó rész az maradt

    def test_tint_of_null_icon_returns_it_unchanged(self):
        null = QIcon()
        self.assertTrue(icons.tint_icon(null, "#ffffff").isNull())

    def test_action_icon_is_tinted_only_in_dark_mode(self):
        self.use_theme({"document-save": "#202020"})
        light = icons.action_icon("action_save", dark=False)
        dark = icons.action_icon("action_save", dark=True)
        self.assertEqual(center_color(light), "#202020")
        self.assertEqual(center_color(dark), QColor(icons.DARK_ICON_COLOR).name())

    def test_tree_icons_follow_the_same_rules(self):
        self.use_theme({"folder": "#303030", "text-x-generic": "#404040"})
        self.assertEqual(center_color(icons.tree_icon(True, False)), "#303030")
        self.assertEqual(center_color(icons.tree_icon(False, False)), "#404040")
        self.assertEqual(center_color(icons.tree_icon(True, True)), QColor(icons.DARK_ICON_COLOR).name())
        self.assertFalse(icons.tree_icon(False, False).isNull())


class TestThemeDetection(IconStateCase):
    def setUp(self):
        super().setUp()
        self.home = self.dir / "home"
        self.icons_dir = self.dir / "usr" / "share" / "icons"
        (self.home / ".config" / "gtk-3.0").mkdir(parents=True)
        self.icons_dir.mkdir(parents=True)
        self.env = {"XDG_CURRENT_DESKTOP": "KDE", "XDG_CONFIG_HOME": str(self.home / ".config"),
                    "XDG_DATA_HOME": str(self.dir / "nincs"), "XDG_DATA_DIRS": str(self.icons_dir.parent)}
        self.paths = [str(self.icons_dir)]
        self.no_gsettings = mock.Mock(side_effect=FileNotFoundError)

    def install(self, *names):
        for n in names:
            make_theme(self.icons_dir, n, {})

    def kde(self, theme):
        (self.home / ".config" / "kdeglobals").write_text(f"[General]\nx=1\n\n[Icons]\nTheme={theme}\n", encoding="utf-8")

    def gtk(self, theme):
        (self.home / ".config" / "gtk-3.0" / "settings.ini").write_text(
            f"[Settings]\ngtk-icon-theme-name={theme}\ngtk-application-prefer-dark-theme=false\n", encoding="utf-8")

    def detect(self, **kw):
        return icons.detect_theme_name(self.paths, self.env, self.home, runner=self.no_gsettings, **kw)

    def test_kde_setting_wins_on_kde(self):
        self.install("breeze", "Papirus", "Adwaita")
        self.kde("Papirus")
        self.gtk("Adwaita")
        self.assertEqual(self.detect(), "Papirus")

    def test_gtk_setting_wins_on_other_desktops(self):
        self.env["XDG_CURRENT_DESKTOP"] = "GNOME"
        self.install("breeze", "Papirus", "Adwaita")
        self.kde("Papirus")
        self.gtk("Adwaita")
        self.assertEqual(self.detect(), "Adwaita")

    def test_uninstalled_theme_in_settings_is_skipped(self):
        self.install("Adwaita")
        self.kde("Nincs-Telepitve")
        self.gtk("Adwaita")
        self.assertEqual(self.detect(), "Adwaita")

    def test_gtk_value_with_quotes_and_gsettings_fallback(self):
        self.install("Yaru")
        runner = mock.Mock(return_value=types.SimpleNamespace(stdout="'Yaru'\n", returncode=0))
        self.assertEqual(icons.detect_theme_name(self.paths, self.env, self.home, runner=runner), "Yaru")
        runner.assert_called_once()
        self.assertEqual(runner.call_args[0][0][:3], ["gsettings", "get", "org.gnome.desktop.interface"])

    def test_gsettings_failure_is_handled(self):
        self.install("Adwaita")
        bad = mock.Mock(return_value=types.SimpleNamespace(stdout="", returncode=1))
        self.assertEqual(icons.detect_theme_name(self.paths, self.env, self.home, runner=bad), "Adwaita")

    def test_fallback_order_is_breeze_then_adwaita_then_hicolor(self):
        self.install("hicolor", "Adwaita", "breeze")
        self.assertEqual(self.detect(), "breeze")
        (self.icons_dir / "breeze" / "index.theme").unlink()
        self.assertEqual(self.detect(), "Adwaita")
        (self.icons_dir / "Adwaita" / "index.theme").unlink()
        self.assertEqual(self.detect(), "hicolor")
        (self.icons_dir / "hicolor" / "index.theme").unlink()
        self.assertIsNone(self.detect())

    def test_broken_config_files_are_tolerated(self):
        self.install("breeze")
        (self.home / ".config" / "kdeglobals").write_bytes(b"\xff\xfe nem ini \x00 [Icons")
        (self.home / ".config" / "gtk-3.0" / "settings.ini").write_text("[Settings\nrossz", encoding="utf-8")
        self.assertEqual(self.detect(), "breeze")

    def test_search_paths_only_existing_dirs_deduplicated_with_builtin_last(self):
        (self.home / ".icons").mkdir()
        env = {"XDG_DATA_HOME": str(self.dir / "nincs"), "XDG_DATA_DIRS": f"{self.icons_dir.parent}:{self.icons_dir.parent}:/nincs/ilyen"}
        paths = icons.icon_search_paths(env, self.home)
        self.assertEqual(paths, [str(self.home / ".icons"), str(self.icons_dir), ":/icons"])

    def test_search_paths_default_to_standard_xdg_dirs(self):
        paths = icons.icon_search_paths({}, self.home)
        self.assertEqual(paths[-1], ":/icons")
        self.assertTrue(all(Path(p).is_dir() for p in paths[:-1]))

    def test_setup_sets_qt_icon_state_and_returns_the_name(self):
        self.install("breeze")
        with mock.patch.object(icons, "detect_theme_name", wraps=icons.detect_theme_name):
            name = icons.setup_icon_theme(self.env, self.home)
        self.assertEqual(name, "breeze")
        self.assertEqual(QIcon.themeName(), "breeze")
        self.assertIn(str(self.icons_dir), QIcon.themeSearchPaths())
        self.assertEqual(QIcon.fallbackThemeName(), "hicolor")

    def test_setup_without_any_theme_returns_none_and_keeps_qt_fallback_working(self):
        env = {**self.env, "XDG_DATA_DIRS": str(self.dir / "ures")}
        with mock.patch.object(icons.subprocess, "run", side_effect=FileNotFoundError):
            self.assertIsNone(icons.setup_icon_theme(env, self.home))
        self.assertFalse(icons.pick_icon(("document-save",), icons.SP.SP_DialogSaveButton).isNull())


class TestMapping(IconStateCase):
    def test_every_mapped_attribute_is_a_qaction_of_the_main_window(self):
        from tests.test_gui import Store, populate_sample
        store = Store.create(self.dir / "m.db")
        populate_sample(store)
        win = MainWindow(store)
        try:
            for attr in icons.ACTION_ICONS:
                self.assertIsInstance(getattr(win, attr, None), QAction, attr)
        finally:
            win.close()
            store.close()

    def test_every_candidate_list_has_plain_and_symbolic_names_for_gtk_and_kde(self):
        for attr, (names, fallback) in icons.ACTION_ICONS.items():
            self.assertTrue(any(n.endswith("-symbolic") for n in names), f"{attr}: nincs -symbolic jelölt (Adwaita)")
            self.assertTrue(names, attr)
            self.assertIsNotNone(fallback, attr)

    def test_installed_system_themes_cover_every_action(self):
        """Ha a gépen van Breeze / Adwaita, minden művelethez legyen benne ikon (a GTK-kompatibilitás őre)."""
        checked = 0
        for theme in ("breeze", "Adwaita"):
            if not Path("/usr/share/icons", theme, "index.theme").is_file():
                continue
            QIcon.setThemeSearchPaths(["/usr/share/icons"])
            QIcon.setThemeName(theme)
            missing = [a for a, (names, _f) in {**icons.ACTION_ICONS, **icons.TREE_ICONS}.items()
                       if not any(QIcon.hasThemeIcon(n) for n in names)]
            self.assertEqual(missing, [], f"{theme}: nincs ikon ezekhez")
            checked += 1
        if not checked:
            self.skipTest("sem a Breeze, sem az Adwaita nincs telepítve")


class TestIconsInTheMainWindow(GuiTestCase):
    def menu_actions(self):
        return [a for top in self.win.menuBar().actions() for a in top.menu().actions()
                if a.menu() is None and a.text()]

    def test_every_menu_command_has_an_icon_even_without_a_theme(self):
        QIcon.setThemeName("")
        icons.apply_action_icons(self.win, False)
        recent = {a for a in self.win.recent_menu.actions()}
        missing = [a.text() for a in self.menu_actions() if a not in recent and a.icon().isNull()]
        self.assertEqual(missing, [])

    def test_ribbon_buttons_and_classic_toolbar_show_icons(self):
        buttons = [b for i in range(self.win.ribbon.stack.count())
                   for b in self.win.ribbon.stack.widget(i).findChildren(QToolButton)]
        self.assertTrue(buttons)
        for b in buttons:
            self.assertFalse(b.icon().isNull(), b.text())
            self.assertEqual(b.iconSize(), QSize(self.win.ribbon.ICON_SIZE, self.win.ribbon.ICON_SIZE))
        home = self.win.classic_toolbar.widgetForAction(self.win.action_home)
        self.assertFalse(home.icon().isNull())
        self.assertLessEqual(self.win.classic_toolbar.iconSize().height(), 20)

    def test_theme_switch_retints_actions_and_tree(self):
        light_key = self.win.action_save.icon().cacheKey()
        folder_item = next(i for i in self.t._iter_items() if i.data(0, KIND_ROLE) == "folder")
        light_folder = folder_item.icon(0).cacheKey()
        self.win.set_theme("dark")
        self.assertNotEqual(self.win.action_save.icon().cacheKey(), light_key)
        self.assertNotEqual(folder_item.icon(0).cacheKey(), light_folder)
        dark_px = folder_item.icon(0).pixmap(QSize(16, 16)).toImage()
        lum = max(dark_px.pixelColor(x, y).lightness() for x in range(16) for y in range(16)
                  if dark_px.pixelColor(x, y).alpha() > 200)
        self.assertGreater(lum, 180)                                             # sötét háttéren világos ikon
        self.win.set_theme("light")
        self.assertNotEqual(folder_item.icon(0).cacheKey(), dark_px.cacheKey())

    def test_new_tree_items_get_icons_in_the_current_mode(self):
        self.win.set_theme("dark")
        node = self.t.create_page("Sötét módban létrehozott")
        icon = self.t.item_for(node).icon(0)
        self.assertFalse(icon.isNull())
        img = icon.pixmap(QSize(16, 16)).toImage()
        self.assertTrue(any(img.pixelColor(x, y).alpha() > 200 and img.pixelColor(x, y).lightness() > 180
                            for x in range(16) for y in range(16)))
        self.win.set_theme("light")

    def test_trash_dialog_items_have_icons(self):
        from sugo.dialogs import TrashDialog
        self.t.select_node(self.page_id("Billentyűparancsok"))
        self.t.delete_selected(confirm=False)
        dialog = TrashDialog(self.win.store, self.win)
        self.assertFalse(dialog.list.item(0).icon().isNull())

    def test_effective_dark_follows_the_selected_theme(self):
        from sugo.theme import effective_dark
        self.win.set_theme("dark")
        self.assertTrue(effective_dark())
        self.win.set_theme("light")
        self.assertFalse(effective_dark())


if __name__ == "__main__":
    unittest.main()
