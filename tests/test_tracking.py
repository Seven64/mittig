import math

import pytest

from mittig.tracking import Face, Framer, FramingOptions, Selector

ASPECT = 16 / 9


def face(cx=0.5, cy=0.4, h=0.2, score=0.9):
    w = h * 0.75 / ASPECT
    return Face(cx - w / 2, cy - h / 2, w, h, score)


def run(framer, target, seconds, fps=30, options=None):
    options = options or FramingOptions()
    view = None
    for _ in range(round(seconds * fps)):
        view = framer.update(target, 1 / fps, options)
    return view


# ---- Ausschnitt


def test_ohne_gesicht_bleibt_das_ganze_bild():
    view = run(Framer(), None, 3)
    assert (view.cx, view.cy, view.zoom) == (0.5, 0.5, 1.0)


def test_gesicht_erreicht_die_gewuenschte_groesse():
    o = FramingOptions(face_height=0.4, max_zoom=3)
    view = run(Framer(), face(h=0.2), 6, options=o)
    assert view.zoom == pytest.approx(2.0, rel=0.09)


def test_zoom_bleibt_in_den_grenzen():
    o = FramingOptions(face_height=0.5, max_zoom=2.5)
    assert run(Framer(), face(h=0.05), 8, options=o).zoom <= 2.5 + 1e-6
    assert run(Framer(), face(h=0.9), 8, options=o).zoom >= 1.0


@pytest.mark.parametrize("cx,cy", [(0.02, 0.05), (0.98, 0.95), (0.5, 0.02)])
def test_ausschnitt_verlaesst_das_bild_nie(cx, cy):
    framer = Framer()
    for _ in range(300):
        v = framer.update(face(cx, cy, 0.1), 1 / 30, FramingOptions())
        half = 0.5 / v.zoom
        assert half - 1e-9 <= v.cx <= 1 - half + 1e-9
        assert half - 1e-9 <= v.cy <= 1 - half + 1e-9


def test_bewegung_haengt_nicht_an_der_bildrate():
    """In 1.x lief die Kamera bei 60 Bildern/s doppelt so schnell wie bei 30."""
    slow = run(Framer(), face(0.7), 0.6, fps=15)
    fast = run(Framer(), face(0.7), 0.6, fps=60)
    assert slow.cx == pytest.approx(fast.cx, abs=0.02)
    assert slow.zoom == pytest.approx(fast.zoom, abs=0.06)


def test_kleines_wackeln_bewegt_die_kamera_nicht():
    framer = Framer()
    before = run(framer, face(0.6), 6)
    for i in range(90):
        view = framer.update(face(0.6 + 0.004 * math.sin(i)), 1 / 30, FramingOptions())
    assert view.cx == pytest.approx(before.cx, abs=0.002)


def test_kurz_verlorenes_gesicht_haelt_die_kamera():
    """In 1.x sprang das Ziel sofort zur Bildmitte."""
    framer = Framer()
    before = run(framer, face(0.7), 6)
    view = run(framer, None, 1.0)
    assert view.cx == pytest.approx(before.cx, abs=0.01)
    assert view.zoom == pytest.approx(before.zoom, abs=0.05)


def test_lange_verloren_faehrt_zurueck_zum_ganzen_bild():
    framer = Framer()
    run(framer, face(0.7), 6)
    view = run(framer, None, 10)
    assert view.zoom == pytest.approx(1.0, abs=0.01)
    assert view.cx == pytest.approx(0.5, abs=0.01)


def test_langer_aussetzer_sprengt_die_bewegung_nicht():
    framer = Framer()
    run(framer, face(0.3), 2)
    view = framer.update(face(0.7), 30.0, FramingOptions())
    assert 0 <= view.cx <= 1 and math.isfinite(view.zoom)


# ---- Auswahl


def test_groesstes_gesicht_zuerst():
    big, small = face(0.3, h=0.3), face(0.7, h=0.1)
    assert Selector().pick([small, big], 0.0) == big


def test_bleibt_bei_der_person_auch_wenn_jemand_groesser_ins_bild_kommt():
    s = Selector()
    me = face(0.3, h=0.2)
    s.pick([me], 0.0)
    assert s.pick([face(0.8, h=0.4), me], 0.1) == me


def test_wechselt_wenn_die_person_laenger_weg_ist():
    s = Selector()
    s.pick([face(0.2, h=0.2)], 0.0)
    other = face(0.8, h=0.2)
    assert s.pick([other], 0.5) is None
    assert s.pick([other], 5.0) == other


def test_folgt_der_person_bei_schneller_bewegung():
    s = Selector()
    for i in range(10):
        me = face(0.2 + 0.05 * i)
        assert s.pick([face(0.9, 0.8, 0.12), me], i * 0.1) == me


def test_gruppe_umfasst_alle():
    group = Selector(group=True).pick([face(0.2), face(0.8)], 0.0)
    assert group.x < 0.2 and group.x + group.w > 0.8


def test_gruppe_passt_ganz_ins_bild():
    group = Selector(group=True).pick([face(0.3), face(0.7)], 0.0)
    view = run(Framer(), group, 8)
    assert view.cx - 0.5 / view.zoom <= group.x
    assert view.cx + 0.5 / view.zoom >= group.x + group.w


def test_kopf_bleibt_auch_bei_einer_4_zu_3_kamera_im_bild():
    framer = Framer()
    framer.set_aspect(4 / 3, 16 / 9)
    high = face(0.5, 0.15, 0.25)
    view = run(framer, high, 6, options=FramingOptions(face_height=0.3))
    assert view.cy - 0.5 * 0.75 / view.zoom <= high.y
