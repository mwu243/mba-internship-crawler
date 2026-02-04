LOCATION_RULES = {
    "remote": ["remote", "anywhere", "work from home", "distributed"],
    "nyc": ["new york", "nyc", "manhattan", "brooklyn"],
    "sf_bay": ["san francisco", "sf", "bay area", "palo alto", "menlo park",
               "mountain view", "sunnyvale", "santa clara", "cupertino", "san jose",
               "redwood city"],
    "boston": ["boston", "cambridge, ma", "cambridge ma"],
    "la": ["los angeles", "la", "santa monica", "west hollywood", "culver city"],
}

INDUSTRY_RULES = {
    "vc": ["venture capital", "vc ", "vc,", "venture partner", "venture associate",
           "venture fellow", "investment team", "investment analyst",
           "investment intern", "investment banking", "private equity"],
    "corporate_vc": ["corporate venture", "cvc", "strategic investment",
                     "corporate development"],
    "pm": ["product manag", "product intern", "product market", "product strat",
           "product ops", "product analys", "product design", "product owner",
           "apm", "associate product"],
}

INTERNSHIP_KEYWORDS = [
    "intern", "internship", "summer associate", "summer analyst",
    "co-op", "coop", "apprentice", "summer program", "rotational program",
    "new grad", "early career", "student",
]

FELLOWSHIP_KEYWORDS = [
    "fellow", "fellowship",
]

SENIOR_KEYWORDS = [
    "senior", "staff", "lead", "director", "principal", "vp ",
    "vice president", "head of", "chief", "manager ii", "manager iii",
    "sr ", "sr.", "executive",
]

# Sources where ALL listings are internships by definition
INTERNSHIP_SOURCES = {"simplify", "internlist", "builtin", "gannon"}


def classify_location(raw_location: str | None) -> str:
    if not raw_location:
        return "other"
    text = raw_location.lower()
    for tag, keywords in LOCATION_RULES.items():
        if any(kw in text for kw in keywords):
            return tag
    return "other"


def classify_industry(title: str, description: str = "", source: str = "") -> str:
    """Classify based on the ROLE itself, not the company or source."""
    text = f"{title} {description}".lower()
    if any(kw in text for kw in INDUSTRY_RULES["corporate_vc"]):
        return "corporate_vc"
    if any(kw in text for kw in INDUSTRY_RULES["vc"]):
        return "vc"
    if any(kw in text for kw in INDUSTRY_RULES["pm"]):
        return "pm"
    return "other"


def classify_job_type(title: str, description: str = "", source: str = "") -> str:
    text = f"{title} {description}".lower()

    # Sources that are internship-only repos/boards
    if source in INTERNSHIP_SOURCES:
        return "internship"

    is_intern = any(kw in text for kw in INTERNSHIP_KEYWORDS)
    is_fellowship = any(kw in text for kw in FELLOWSHIP_KEYWORDS)

    if is_intern:
        return "internship"
    if is_fellowship:
        return "fellowship"

    # Everything else from a general career board is full-time
    return "full_time"
