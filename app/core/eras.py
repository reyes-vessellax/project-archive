"""Era crates: hand-picked doors into house music, from the first Chicago 12"s to now, for Discover.

A STARTER SET, written to be edited by people who know the scene (Reyes, Chris). Each crate names the labels
and artists to dig through; Discover looks each one up on MusicBrainz / Discogs when it's opened, so a name
here only has to be spelled the way Discogs spells it. Order within a list = order shown.

"artists" are the diggers' names; "known" are the ones everybody has. Discover leans underground: a day's draw
is three from "artists" and at most one from "known". A name shared with another act (Gemini, Zip, Lawrence)
is best left out: a search can't tell them apart.
"""
from __future__ import annotations

ERAS = [
    {
        "key": "chicago",
        "name": "Chicago jack",
        "years": "1984–1990",
        "blurb": "Drum machines, a warehouse and a Roland TB-303. Where house got its name.",
        "labels": ["Trax Records", "DJ International Records", "Dance Mania", "Bright Star Records"],
        "artists": ["Virgo Four", "Gherkin Jerks", "K-Alexi Shelby", "Steve Poindexter", "Lidell Townsell",
                    "Jungle Wonz", "Liz Torres", "Chip E.", "Jamie Principle", "Ron Hardy", "Jesse Saunders",
                    "Fast Eddie", "Adonis"],
        "known": ["Frankie Knuckles", "Marshall Jefferson", "Larry Heard", "Farley \"Jackmaster\" Funk",
                  "Steve \"Silk\" Hurley", "Lil Louis"],
    },
    {
        "key": "acid",
        "name": "Acid",
        "years": "1987–1992",
        "blurb": "The 303 squelch, from Phuture's Acid Tracks to the Dutch and UK records that followed.",
        "labels": ["Trax Records", "Djax-Up-Beats", "Warehouse Records"],
        "artists": ["Armando", "Sleezy D", "Mike Dunn", "Tyree", "Steve Poindexter", "Robert Armani", "Mike Dearborn",
                    "DJ Skull", "Laurent X", "Bobby Konders", "Miss Djax"],
        "known": ["Phuture", "DJ Pierre", "Bam Bam"],
    },
    {
        "key": "detroit",
        "name": "Detroit deep",
        "years": "1988–2005",
        "blurb": "Soul and machines: from the Belleville three to Moodymann's and Theo Parrish's slow burners.",
        "labels": ["KMS", "Transmat", "Planet E", "KDJ", "Sound Signature", "Mahogani Music", "Metroplex"],
        "artists": ["Mike Huckaby", "Rick Wilhite", "Marcellus Pittman", "Patrice Scott", "Norm Talley",
                    "Delano Smith", "Keith Worthy", "Scott Grooves", "Reggie Dokes", "Big Strick", "Kyle Hall",
                    "Rick Wade", "Alton Miller", "Terrence Parker"],
        "known": ["Kevin Saunderson", "Derrick May", "Carl Craig", "Moodymann", "Theo Parrish", "Chez Damier"],
    },
    {
        "key": "nyc",
        "name": "New York & Jersey garage",
        "years": "1987–1998",
        "blurb": "Paradise Garage soul: gospel vocals, organ stabs, and the producers who built them.",
        "labels": ["Nu Groove Records", "Strictly Rhythm", "Nervous Records", "King Street Sounds", "Movin' Records",
                   "Henry Street Music", "Emotive Records"],
        "artists": ["Jovonn", "Victor Simonelli", "Wayne Gardiner", "Pal Joey", "Romanthony", "DJ Duke",
                    "Dreamer G", "Bobby Konders", "Mood II Swing", "Joe Claussell",
                    "Tony Humphries"],
        "known": ["Kerri Chandler", "Masters At Work", "Todd Terry", "Kenny Dope", "Louie Vega", "Larry Levan",
                  "Blaze"],
    },
    {
        "key": "ghetto",
        "name": "Ghetto house",
        "years": "1992–2000",
        "blurb": "Dance Mania at full speed: raw, rude and made for the footwork circle.",
        "labels": ["Dance Mania", "Relief Records", "Cajual Records"],
        "artists": ["DJ Deeon", "Jammin Gerald", "Parris Mitchell", "DJ Milton", "Traxman", "DJ Slugo", "Wax Master",
                    "Houz' Mon", "Robert Armani"],
        "known": ["DJ Funk", "Paul Johnson", "Cajmere", "Green Velvet"],
    },
    {
        "key": "deep90s",
        "name": "Deep '90s",
        "years": "1992–2000",
        "blurb": "Chicago's second wave of deep: jazz chords, long fades, records built for the last hour.",
        "labels": ["Prescription", "Guidance Recordings", "Large Records", "Cajual Records", "Clairaudience"],
        "artists": ["Glenn Underground", "Anthony Nicholson", "Boo Williams", "Jerome Sydenham", "Kevin Yost",
                    "Iz & Diz", "Roy Davis Jr.", "Chez Damier"],
        "known": ["Ron Trent", "Larry Heard"],
    },
    {
        "key": "french",
        "name": "French filter",
        "years": "1996–2002",
        "blurb": "Disco loops through a filter sweep: the Paris sound that took house to the charts.",
        "labels": ["Roulé", "Crydamoure", "Versatile Records", "Yellow Productions"],
        "artists": ["Pépé Bradock", "Château Flight", "Trankilou", "I:Cube", "Motorbass", "Le Knight Club"],
        "known": ["Daft Punk", "Thomas Bangalter", "Alan Braxe", "DJ Falcon", "Cassius", "Étienne de Crécy"],
    },
    {
        "key": "disco",
        "name": "Disco roots",
        "years": "1976–1985",
        "blurb": "Before house: the 12\" mixes the Warehouse and the Garage were built on.",
        "labels": ["West End Records", "Salsoul Records", "Prelude Records", "SAM Records"],
        "artists": ["Walter Gibbons", "Patrick Adams", "Leroy Burgess", "Boris Midney", "Tee Scott", "John Morales",
                    "Dinosaur L"],
        "known": ["Larry Levan", "François Kevorkian", "Tom Moulton", "Arthur Russell"],
    },
]


ERAS += [
    {
        "key": "deep00s",
        "name": "Deep & soulful 2000s",
        "years": "2000–2009",
        "blurb": "Detroit soul, Berlin minimal-deep and London's warm side: the decade house went quietly deep.",
        "labels": ["Mahogani Music", "Freerange Records", "Innervisions", "Get Physical Music", "Mojuba", "Moods & Grooves"],
        "artists": ["Omar-S", "Fred P.", "DJ Jus-Ed", "DJ Qu", "Levon Vincent", "Move D", "Kai Alcé", "Soulphiction",
                    "Anton Zap", "Christopher Rau", "Smallpeople"],
        "known": ["Jimpster", "Âme", "Dixon", "Henrik Schwarz", "Osunlade", "Kerri Chandler", "Moodymann"],
    },
    {
        "key": "lofi",
        "name": "Lo-fi & outsider",
        "years": "2010–2018",
        "blurb": "Tape hiss, drum machines through cheap mixers, and a new generation digging the old way.",
        "labels": ["L.I.E.S.", "Lobster Theremin", "Rhythm Section International", "Shall Not Fade", "Local Talk",
                   "Running Back"],
        "artists": ["Terekke", "Florian Kupfer", "Delroy Edwards", "DJ Sotofett", "Willie Burns", "Marcos Cabral",
                    "Borrowed Identity", "Hidden Spheres", "Kassem Mosse", "Legowelt"],
        "known": ["DJ Seinfeld", "Ross From Friends", "Palms Trax", "Mall Grab", "Chaos In The CBD",
                  "Floating Points"],
    },
    {
        "key": "tech",
        "name": "Minimal & after-hours",
        "years": "2000–now",
        "blurb": "Berlin and Bucharest at 8 a.m.: long, stripped-back rollers, mostly on small vinyl runs.",
        "labels": ["Perlon", "Ifach", "[a:rpia:r]", "Sunday Church"],
        "artists": ["Baby Ford", "Margaret Dygas", "Nicolas Lutz", "Onur Özer", "Rhadoo", "Petre Inspirescu", "Priku",
                    "Barac", "Spacetravel", "Melchior Productions Ltd", "Fumiya Tanaka", "Evan Baggs"],
        "known": [],
    },
]


ERAS += [
    {
        "key": "london",
        "name": "London tech house",
        "years": "1994–2004",
        "blurb": "Wiggle, Swag Records and south London basements: tech house while it was still a secret.",
        "labels": ["Wiggle", "Eukahouse", "Pagan", "Plastic City"],
        "artists": ["Terry Francis", "Eddie Richards", "Nathan Coles", "Asad Rizvi", "Pure Science",
                    "Housey Doingz"],
        "known": [],
    },
]


def draw(era: dict, n: int, day: int) -> list[str]:
    """Today's artists for an era: underground names, plus at most one everybody knows (last, when n > 1)."""
    import random
    rnd = random.Random(f"{day}:{era['key']}")
    deep, known = list(era["artists"]), list(era.get("known") or [])
    rnd.shuffle(deep); rnd.shuffle(known)
    famous = known[:1] if n > 1 else []
    return deep[:n - len(famous)] + famous


def era(key: str) -> dict | None:
    return next((e for e in ERAS if e["key"] == key), None)


# Essential labels for Discover: old and new cornerstones, whatever is in the user's library. (name, city · era)
ESSENTIAL_LABELS = [
    ("Trax Records", "Chicago · 1980s"), ("Strictly Rhythm", "New York · 1990s"), ("KMS", "Detroit · 1980s"),
    ("Dance Mania", "Chicago · 1980s"), ("Nu Groove Records", "New York · 1980s"), ("Prescription", "Chicago · 1990s"),
    ("Relief Records", "Chicago · 1990s"), ("Defected", "London · 1999–"), ("Mahogani Music", "Detroit · 2000s–"),
    ("Freerange Records", "London · 1990s–"), ("Innervisions", "Berlin · 2005–"), ("Classic Music Company", "Chicago/London · 1990s–"),
    ("Dirtybird", "San Francisco · 2005–"), ("L.I.E.S.", "New York · 2010–"), ("Lobster Theremin", "London · 2013–"),
    ("Rhythm Section International", "London · 2014–"),
]


def label_of_the_day(day_ordinal: int) -> str:
    """Today's dig rotates through the essential labels, one a day."""
    return ESSENTIAL_LABELS[day_ordinal % len(ESSENTIAL_LABELS)][0]


# Discover's daily rotation: a wide pool of labels, every era. 8 rows a day (Label of the day + 7), different each day.
LABEL_POOL = [
    # Chicago
    "Trax Records", "DJ International Records", "Dance Mania", "Relief Records", "Cajual Records", "Prescription",
    "Guidance Recordings", "Undaground Therapy Muzik", "Chiwax",
    # New York & New Jersey
    "Strictly Rhythm", "Nu Groove Records", "Nervous Records", "King Street Sounds", "Henry Street Music",
    "Movin' Records", "Emotive Records", "Easy Street Records", "Ibadan Records", "Spiritual Life Music",
    "MAW Records", "Madhouse Records",
    # Detroit
    "KMS", "Transmat", "Planet E", "KDJ", "Sound Signature", "Mahogani Music", "Metroplex", "Moods & Grooves",
    "430 West", "Underground Resistance", "FXHE Records",
    # UK & Europe
    "Defected", "Glitterbox Recordings", "Freerange Records", "Glasgow Underground", "Paper Recordings",
    "Peacefrog Records", "Classic Music Company", "Innervisions", "Get Physical Music", "Mojuba", "Running Back",
    "Dirt Crew Recordings", "Clone Records", "Rush Hour", "Phonica Records",
    # France
    "Roulé", "Crydamoure", "Versatile Records", "Yellow Productions",
    # 2010s and now
    "L.I.E.S.", "Lobster Theremin", "Rhythm Section International", "Shall Not Fade", "Local Talk",
    "Dirtybird", "Hot Creations", "Toolroom", "Solid Grooves Records", "Crosstown Rebels", "Repopulate Mars",
    "Snatch! Records",
    # Disco roots and edits
    "West End Records", "Salsoul Records", "Prelude Records", "Razor-N-Tape",
]

# One line per style for Discover's editorial headers: what it sounds like, in a DJ's words.
STYLE_NOTES = {
    "Deep house": "Long fades and jazz chords for the last hour.",
    "Chicago house": "Drum machines, bass and a voice: the jack that started it.",
    "Acid house": "The 303 squelch, from Chicago to the UK.",
    "Garage house": "New York and Jersey soul: gospel vocals, organ stabs, swing.",
    "Detroit house": "Soul through machines: slow, dusty, heavy.",
    "Soulful house": "Big vocals and warm keys for the peak of the night.",
    "Disco edit": "Old disco, re-cut for the floor: longer intros, harder kicks.",
    "Tech house": "Tight grooves and rolling bass, built to mix for hours.",
    "Ghetto house": "Dance Mania at full speed, built for the footwork circle.",
    "Lo-fi house": "Dusty, tape-warm, a little broken on purpose.",
    "French house": "Filtered disco loops and that Paris pump.",
    "Minimal house": "Less is more: clicks, space and a groove that won't quit.",
    "Italo disco": "Synths, drum machines and big Euro melodies.",
}

STYLES = ["Deep house", "Chicago house", "Acid house", "Garage house", "Detroit house", "Soulful house", "Disco edit",
          "Tech house", "Ghetto house", "Lo-fi house", "French house", "Minimal house", "Italo disco"]


def todays_labels(day_ordinal: int, n: int = 8) -> list[str]:
    """n labels for today: a different slice of the pool each day, so the page changes daily."""
    import random
    pool = list(LABEL_POOL)
    random.Random(day_ordinal).shuffle(pool)
    return pool[:n]


# Discover's genre pills: each fills the page with its era crates and its style rows. "labels" stays for
# reference only; Discover no longer shows label rows (they let in whatever someone filed under the name).
GENRES = [
    {"key": "deep", "eras": ["deep90s", "deep00s"], "name": "Deep", "dot": "#2f6fed", "styles": ["Deep house"],
     "labels": ["Prescription", "Guidance Recordings", "Mahogani Music", "Freerange Records", "Sound Signature",
                "Moods & Grooves", "Large Records"]},
    {"key": "chicago", "eras": ["chicago"], "name": "Chicago", "dot": "#dc143c", "styles": ["Chicago house", "Jackin house"],
     "labels": ["Trax Records", "DJ International Records", "Dance Mania", "Relief Records", "Cajual Records", "Chiwax"]},
    {"key": "detroit", "eras": ["detroit"], "name": "Detroit", "dot": "#7a7a7a", "styles": ["Detroit house"],
     "labels": ["KMS", "Transmat", "Planet E", "KDJ", "Metroplex", "Underground Resistance", "FXHE Records"]},
    {"key": "garage", "eras": ["nyc"], "name": "Garage & NY", "dot": "#9b51e0", "styles": ["Garage house"],
     "labels": ["Nu Groove Records", "Strictly Rhythm", "King Street Sounds", "Nervous Records", "Henry Street Music",
                "Movin' Records"]},
    {"key": "soulful", "eras": ["deep00s"], "name": "Soulful", "dot": "#f2994a", "styles": ["Soulful house"],
     "labels": ["Defected", "King Street Sounds", "Spiritual Life Music", "Ibadan Records", "Glitterbox Recordings"]},
    {"key": "disco", "eras": ["disco"], "name": "Disco & edits", "dot": "#ff4fa3", "styles": ["Disco edit", "Nu disco"],
     "labels": ["Salsoul Records", "West End Records", "Prelude Records", "Glitterbox Recordings", "Razor-N-Tape"]},
    {"key": "acid", "eras": ["acid"], "name": "Acid", "dot": "#b5e61d", "styles": ["Acid house"],
     "labels": ["Trax Records", "Djax-Up-Beats", "Warehouse Records"]},
    {"key": "ghetto", "eras": ["ghetto"], "name": "Ghetto & juke", "dot": "#ff6b2c", "styles": ["Ghetto house", "Juke"],
     "labels": ["Dance Mania", "Relief Records"]},
    {"key": "tech", "eras": ["london"], "name": "Tech house", "dot": "#00b3a4", "styles": ["Tech house"],
     "labels": ["Dirtybird", "Hot Creations", "Toolroom", "Solid Grooves Records", "Repopulate Mars", "Snatch! Records"]},
    {"key": "lofi", "eras": ["lofi"], "name": "Lo-fi", "dot": "#a1887f", "styles": ["Lo-fi house", "Outsider house"],
     "labels": ["L.I.E.S.", "Lobster Theremin", "Shall Not Fade", "Rhythm Section International", "Local Talk"]},
    {"key": "french", "eras": ["french"], "name": "French filter", "dot": "#3b82f6", "styles": ["French house", "Filter house"],
     "labels": ["Roulé", "Crydamoure", "Versatile Records", "Yellow Productions"]},
    {"key": "minimal", "eras": ["tech"], "name": "Minimal", "dot": "#9e9e9e", "styles": ["Minimal house", "Microhouse"],
     "labels": ["Perlon", "Mojuba"]},
    {"key": "italo", "eras": ["disco"], "name": "Italo & cosmic", "dot": "#e040fb", "styles": ["Italo disco", "Cosmic disco"], "labels": []},
    {"key": "balearic", "eras": [], "name": "Balearic", "dot": "#26c6da", "styles": ["Balearic"], "labels": ["Running Back"]},
]


def genre(key: str) -> dict | None:
    return next((g for g in GENRES if g["key"] == key), None)
