from mittig.settings import Settings, load, save


def test_speichern_und_laden(tmp_path):
    path = tmp_path / "Jörg" / "settings.json"
    save(Settings(camera="\\\\?\\usb#1", calm=0.8, mirror=True), path)
    assert load(path) == Settings(camera="\\\\?\\usb#1", calm=0.8, mirror=True)


def test_fehlende_oder_kaputte_datei_ergibt_vorgaben(tmp_path):
    path = tmp_path / "settings.json"
    assert load(path) == Settings()
    for text in ("{kaputt", "[]", "null", ""):
        path.write_text(text, encoding="utf-8")
        assert load(path) == Settings()


def test_ungueltige_werte_fallen_einzeln_zurueck():
    s = Settings.from_dict(
        {"calm": 7, "max_zoom": "viel", "mode": "alle", "mirror": 1, "brightness": 20, "output_size": "1080p", "neu": 1}
    )
    assert s == Settings(brightness=20, output_size="1080p")
