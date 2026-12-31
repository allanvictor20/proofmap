"""Understand what a headline says about an outbreak of a disease."""

import re

DISEASES = {
    # Some viruses are named after places. "Bundibugyo virus" is not a story
    # about Bundibugyo town, and "Sudan virus" is not a story about Sudan.
    "Ebola": r"\bebola(?:[- ](?:bundibugyo|sudan|zaire))?(?:[- ]virus)?(?:[- ]disease)?\b|"
             r"\b(?:bundibugyo|sudan|zaire)(?:[- ]ebola)?[- ](?:virus|strain|ebolavirus)(?:[- ]disease)?\b|"
             r"\bbundibugyo(?= (?:outbreak|ebola))",
    "Marburg": r"\bmarburg(?:[- ]virus)?(?:[- ]disease)?\b",
    "Crimean-Congo fever": r"\bcrimean[- ]congo(?: ha?emorrhagic)?(?: fever)?\b|\bcchf\b",
    "Rift Valley fever": r"\brift valley fever\b",
    "West Nile virus": r"\bwest nile (?:virus|fever)\b",
    "yellow fever": r"\byellow fever\b",
    "cholera": r"\bcholera\b",
    "measles": r"\bmeasles\b",
    "mpox": r"\bmpox\b|\bmonkeypox\b",
    "polio": r"\bpolio(?:virus|myelitis)?\b",
    "dengue": r"\bdengue\b",
    "chikungunya": r"\bchikungunya\b",
    "anthrax": r"\banthrax\b",
    "meningitis": r"\bmeningitis\b",
    "diphtheria": r"\bdiphtheria\b",
    "typhoid": r"\btyphoid\b",
    "plague": r"\b(?:bubonic|pneumonic) plague\b|\bplague outbreak\b",
    "bird flu": r"\b(?:bird flu|avian (?:influenza|flu)|h5n1)\b",
}
HAPPENING = re.compile(
    r"\b(?:outbreaks?|epidemic|cases?|confirms?|confirmed|infect\w*|deaths?|dead|die[sd]?|"
    r"kill(?:s|ed)?|toll|spread(?:s|ing)?|hits?|surges?|patients?|quarantine[sd]?|detected|tally|claims|crisis|sweeps?|swept|spikes?|ravages?)\b",
    re.IGNORECASE)
OVER = re.compile(
    r"\b(?:outbreak|epidemic)\b[^.]{0,30}\bover\b(?=\s*(?:$|[,.;:!]|after|as\b|says?|in\b))|"
    r"\b(?:ends?|ended|ending)\b|\bend of\b|\w-free\b|\bfree (?:of|from)\b", re.IGNORECASE)
# Stories about fear, planning, travel or money, or that deny an outbreak.
NOT_AN_OUTBREAK = re.compile(
    r"\b(?:alert|borders?|screen(?:s|ed|ing)?|fears?|feared|risk|braces?|preparedness|prepares?|"
    r"prevent\w*|vaccin\w*|jabs?|campaign|drill|simulation|travel\w*|restrictions?|ban|funds?|"
    r"funding|donat\w+|trial|study|research\w*|scientists?|survivors?|remember\w*|anniversary|"
    r"years? (?:after|ago|since)|lessons|how|why|rules? out|ruled out|negative|den(?:y|ies|ied)|"
    r"dismiss\w*|lift(?:s|ed)|fake|jailed|hoax|rumou?rs?|not ebola|no ebola|no cholera|no outbreak|court|petition)\b",
    re.IGNORECASE)


def disease_in(text: str) -> str | None:
    return next((name for name, pattern in DISEASES.items()
                 if re.search(pattern, text, re.IGNORECASE)), None)


def without_diseases(text: str) -> str:
    """The text without disease names, so their places are not mistaken for places."""
    for pattern in DISEASES.values():
        text = re.sub(pattern, " ", text, flags=re.IGNORECASE)
    return text


def outbreak_in(title: str) -> tuple[str, str] | None:
    """The disease, and "over" or "" for one that goes on. None if not about an outbreak."""
    disease = disease_in(title)
    if disease is None or NOT_AN_OUTBREAK.search(title):
        return None
    if OVER.search(title):
        return disease, "over"
    # "plague outbreak" is both the name and the sign that it is happening.
    return (disease, "") if HAPPENING.search(title) else None
