"""What Discover offers: names as a person would write them, each song once, and variety. The names here are real
ones the network returned on 2026-12-29."""
from __future__ import annotations

from types import SimpleNamespace as N

from app.core import crates as C
from app.core import rows as R
from tests.test_crates import FakeSvc, cand
from tests.test_rows import FakeEngine


def t(artist, title, mix="", folder="", ext="flac", alts=1):
    return N(artist=artist, title=title, mix=mix, folder=folder, best=N(extension=ext), alts=[0] * alts)


def test_names_are_cleaned():
    n = C.clean_names
    assert n("mr lee", "come to my house - 689 kbps") == ("mr lee", "come to my house")
    assert n("Wax Master Maurice", "06 Get Em Girl") == ("Wax Master Maurice", "Get Em Girl")
    assert n("Blawan", "Peaches - 04 Peaches") == ("Blawan", "Peaches")
    assert n("Lil' Louis", "I Called U - Blackout - 02C2 - I Called U") == ("Lil' Louis", "I Called U")
    assert n("0113", "Ulooklykicecreaminthesummertyme", "Moodymann - Album - 2014 - Moodymann")[0] == "Moodymann"
    assert n("1801", "Ezel - You Got Worked (feat. Mateo Senolia)") == ("Ezel", "You Got Worked (feat. Mateo Senolia)")


def test_a_file_that_doesnt_say_what_it_is_is_left_out():
    assert C.clean_names("0113", "Desire", "VA - Detroit House") == ("", "")
    assert C.clean_names("0113", "Desire", "music") == ("", "")
    assert C.clean_names("Armand Van Helden", "Original Version") == ("", "")


def test_real_names_are_left_alone():
    for a, title in [("808 State", "Pacific"), ("Adonis", "The Poke"), ("X", "7 Days"), ("X", "1999"),
                     ("Kerri Chandler", "Syntax Error - EQ2"), ("X", "Song - 12 Inch Mix"), ("X", "100% Pure Love")]:
        assert C.clean_names(a, title) == (a, title)


def test_a_lossless_file_named_as_an_mp3_is_left_out():
    out = C.build([cand("a", "Alen - Scars (original mix)-320kb_s_MP3", "wav"), cand("b", "Alen - Other", "wav")])
    assert [x.title for x in out] == ["Other"]


def test_one_song_named_several_ways_is_shown_once():
    nw = "The Night Writers"
    rows = [t(nw, "Let The Music", "Use You Original 12 Mix"), t("The night writers", "Let the music use you"),
            t(nw, "14 Let the Music", "Use You club mix"),
            t(*C.clean_names("the night writers feat. ricky dillard (vocals)",
                             "let the music (use you), \u00a91987 danica 12'' dan-1610"))]
    for order in (rows, rows[::-1], rows[1:] + rows[:1]):
        assert len(R.tidy(order)) == 1
    assert len(R.tidy([t("Jesse Saunders", "On & On", "2004 Vocal Remix"), t("Jesse Saunders", "on and on")])) == 1
    assert len(R.tidy([t("ralphi rosario featuring xavier gold", "u used to hold me"),
                       t("Ralphi Rosario", "You Used to Hold Me")])) == 1


def test_different_songs_stay_apart():
    assert len(R.tidy([t("X", "Move Your Body"), t("X", "Move Your Body Tonight"), t("X", "Move")])) == 3
    assert len(R.tidy([t("X", "Rain", "original mix"), t("X", "Rainfall")])) == 2


def test_one_compilation_cannot_fill_the_front_of_a_row():
    rows = [t(f"A{i}", f"s{i}", folder="Deep House Dreams 6") for i in range(5)] + \
           [t("B", "x", folder="one"), t("C", "y", folder="two"), t("D", "z", folder="three", ext="mp3")]
    out = R.spread(rows)
    assert [x.artist for x in out[:3]] == ["A0", "B", "C"] and len(out) == 8
    assert out[-1].artist == "D"                               # lossless still ahead of MP3


def test_an_artist_row_looks_through_the_whole_search():
    others = [cand(f"u{i}", f"Dixon Fan {i} - Song {i}", folder=f"f{i}") for i in range(60)]
    mine = [cand(f"m{i}", f"Dixon - Tune {chr(97 + i) * 3}", folder=f"g{i}") for i in range(5)]
    assert len(R.artist_crate(FakeSvc(others + mine), "Dixon")) == 5


def test_a_style_row_picks_from_the_whole_search():
    same = [cand(f"u{i}", f"Comp Artist{chr(97 + i % 26) * (1 + i // 26)} - Song {i}", folder="Deep House Dreams 6") for i in range(40)]
    more = [cand(f"m{i}", f"Other{chr(97 + i)} - Tune {i}", folder=f"Deep House {i}") for i in range(10)]
    out = R.style_row(FakeSvc(same + more), FakeEngine({}), "Deep house", deezer=lambda a: ["Dance"])
    assert sum(x.artist.startswith("Other") for x in out) == 10


def test_records_from_another_time_go_last_in_an_era():
    eng = FakeEngine({})
    for title in ("French Kiss", "No Way Back"):
        R._remember(eng, R._year_key("X", title), 1989)
    rank = lambda title, mix="": R.era_rank(eng, t("X", title, mix), 1984, 1990)
    assert rank("No Way Back", "Club 12 Mix") == 0
    assert rank("French Kiss", "Paul Woolford Edit") == 1 and rank("Unknown") == 1
    assert rank("On & On", "2004 Vocal Remix") == 2 and rank("It's O.K. '97") == 2


def test_well_known_artists_go_last_and_only_a_couple_stay():
    db = FakeEngine({}).db
    fans = {"Fisher": 89000, "Moodymann": 23000, "Omar-S": 3400}
    rows = [t("Fisher", "a"), t("Omar-S", "b"), t("Moodymann feat. X", "c"), t("Fisher", "d"), t("Nobody", "e")]
    out = R.underground(db, rows, lambda a: fans.get(a, 0))
    assert [x.title for x in out] == ["b", "e", "a", "c"]
    assert len(R.underground(FakeEngine({}).db, rows, lambda a: None)) == 5      # no answer: nobody is dropped


def test_fans_are_remembered_but_no_answer_is_not():
    db = FakeEngine({}).db
    assert C.artist_fans(db, "X", lambda a: None) is None
    assert C.artist_fans(db, "X", lambda a: 7) == 7 and C.artist_fans(db, "X", lambda a: 99) == 7


def test_era_draws_lean_underground():
    from app.core.eras import ERAS, draw
    for e in ERAS:
        assert len(set(e["artists"]) | set(e["known"])) == len(e["artists"]) + len(e["known"])
        for day in range(30):
            got = draw(e, 4, day)
            assert len(got) == 4 and sum(a in e["known"] for a in got) <= 1 and got[0] in e["artists"]
    assert len({tuple(draw(ERAS[0], 4, d)) for d in range(10)}) > 5


def test_every_era_artist_is_recognised_in_a_file_name_with_or_without_accents():
    import unicodedata

    from app.core.eras import ERAS
    for e in ERAS:
        for a in e["artists"] + e["known"]:
            plain = "".join(c for c in unicodedata.normalize("NFKD", a) if not unicodedata.combining(c))
            for spelt in (a, plain):
                assert R.by_artist([t(spelt, "x")], a), spelt


def test_house_only():
    from app.core.eras import ERAS, GENRES, STYLES
    from tests.test_rows import mb_artist
    assert not [n for n in STYLES + [e["name"] for e in ERAS] + [g["name"] for g in GENRES] if "disco" in n.lower()]
    assert all(g["styles"] and all(k in {e["key"] for e in ERAS} for k in g["eras"]) for g in GENRES)
    eng = FakeEngine({"Ken%20Laszlo": mb_artist("Ken Laszlo", "italo-disco"),
                      "Barbara%20Tucker": mb_artist("Barbara Tucker", "soul"),
                      "Some%20Producer": mb_artist("Some Producer", "disco", "deep house")})
    assert R.only_disco(eng, "Ken Laszlo")
    assert not R.only_disco(eng, "Barbara Tucker") and not R.only_disco(eng, "Some Producer") and not R.only_disco(eng, "Nobody")
    svc = FakeSvc([cand("a", "Ken Laszlo - Tonight", folder="Deep House"), cand("b", "Barbara Tucker - Stay", folder="Deep House")])
    out = R.style_row(svc, eng, "Deep house", deezer=lambda a: ["Dance", "Disco"])
    assert [x.artist for x in out] == ["Barbara Tucker"]
