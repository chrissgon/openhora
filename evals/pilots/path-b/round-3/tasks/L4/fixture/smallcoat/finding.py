"""Finding a family without its number: a lost card, a name that somebody spells differently.

Only the desk uses this, and only when somebody stands there. It says as little as it can:
number, name and room, and nothing about children, so that the desk has to ask for a first
name before it opens the entry.
"""

import unicodedata

#: Letters that people exchange when they hear a name.
SAME_SOUND = (("ph", "f"), ("ck", "k"), ("dt", "t"), ("th", "t"), ("y", "i"), ("c", "k"), ("z", "s"), ("w", "v"))

LEAST_LETTERS = 3
MOST_RESULTS = 8


def plain(name):
    """Lower case, without accents, hyphens and spaces."""
    text = unicodedata.normalize("NFKD", name.replace("ß", "ss").replace("ø", "o").replace("æ", "ae"))
    return "".join(letter for letter in text.lower() if letter.isalpha())


def sound(name):
    """A rough form in which names that sound alike are the same. Double letters become one."""
    text = plain(name)
    for written, heard in SAME_SOUND:
        text = text.replace(written, heard)
    out = []
    for letter in text:
        if not out or out[-1] != letter:
            out.append(letter)
    return "".join(out)


def search(data, text):
    """Families whose name begins with the text, then those that contain it, then those that sound like it.

    Fewer than three letters find nothing: that would be a list of everybody.
    """
    wanted = plain(text)
    if len(wanted) < LEAST_LETTERS:
        return []
    begins, contains, sounds = [], [], []
    for family in data["families"]:
        name = plain(family["name"])
        if name.startswith(wanted):
            begins.append(family)
        elif wanted in name:
            contains.append(family)
        elif sound(family["name"]).startswith(sound(text)):
            sounds.append(family)
    found = begins + contains + sounds
    return [{"family": f["id"], "name": f["name"], "room": f["room"]} for f in found[:MOST_RESULTS]]


def is_child(data, family_id, first_name):
    """The question at the desk: 'What is the name of one of your children?' Yes or no, never the right answer."""
    wanted = plain(first_name)
    for family in data["families"]:
        if family["id"] == family_id:
            return any(plain(child["first_name"]) == wanted for child in family["children"])
    return False
