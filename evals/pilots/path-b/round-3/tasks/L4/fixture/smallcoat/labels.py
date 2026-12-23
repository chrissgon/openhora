"""Labels to print: one for each piece. 40 characters wide, for the small printer."""

from .kinds import CONDITION_TEXT

WIDTH = 40


def label(item, fault=""):
    """Kind, size, season, condition, buttons and number. Never who brought it (decision 0005)."""
    title = f"{item['kind']}  {item['size']}"
    lines = [
        title.upper().center(WIDTH).rstrip(),
        _season(item["season"]).center(WIDTH).rstrip(),
        "",
        f"Condition {item['condition']}: {CONDITION_TEXT[item['condition']]}",
    ]
    if item["condition"] == "C" and fault:
        lines += _wrap("Fault: " + fault)
    buttons = "1 button" if item["worth"] == 1 else f"{item['worth']} buttons"
    lines += ["", f"{buttons}{item['id'].rjust(WIDTH - len(buttons))}"]
    return "\n".join(line if len(line) <= WIDTH else line[: WIDTH - 1] + "." for line in lines)


def _season(season):
    return {"winter": "for winter", "summer": "for summer", "all-year": "for the whole year"}[season]


def _wrap(text):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > WIDTH:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def sheet(items_with_faults):
    """Several labels under each other, with a line to cut along."""
    return ("\n" + "- " * (WIDTH // 2) + "\n").join(label(item, fault) for item, fault in items_with_faults) + "\n"
