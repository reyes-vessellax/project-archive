"""Settings → online lookup: the switch the README and the website's Privacy page promise really exists and is saved."""


def test_online_lookup_switch_loads_and_saves(service):
    from PySide6.QtWidgets import QApplication
    from app.ui.settings_page import SettingsPage
    app = QApplication.instance() or QApplication([])
    assert service.settings.online_lookup                       # on by default
    page = SettingsPage(service)
    page.reload()
    assert page.online_lookup.isChecked()

    page.online_lookup.setChecked(False)
    page._save_settings()
    assert service.settings.online_lookup is False

    page.reload()
    assert not page.online_lookup.isChecked()
