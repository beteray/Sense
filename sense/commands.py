"""Small deterministic grammar. Only a complete, explicit command can change the desktop."""

import ast
import operator
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache


@dataclass(frozen=True)
class Intent:
    kind: str
    arg: str
    lang: str


def language_of(text, default):
    """Choose a voice for free-form turns. Explicit commands carry their own language."""
    if re.search("[ąćęłńóśźż]", text.lower()):
        return "pl"
    words = set(normalize(text).split())
    en = len(
        words.intersection(
            [
                "a",
                "and",
                "are",
                "can",
                "could",
                "describe",
                "explain",
                "for",
                "from",
                "how",
                "i",
                "is",
                "it",
                "me",
                "my",
                "of",
                "please",
                "tell",
                "that",
                "the",
                "this",
                "to",
                "what",
                "when",
                "where",
                "why",
                "with",
                "you",
                "your",
            ]
        )
    )
    pl = len(
        words.intersection(
            [
                "co",
                "czy",
                "dla",
                "do",
                "dlaczego",
                "i",
                "jak",
                "jaka",
                "jakie",
                "jest",
                "mam",
                "mi",
                "mnie",
                "na",
                "od",
                "po",
                "polsku",
                "powiedz",
                "przez",
                "to",
                "w",
                "z",
                "za",
            ]
        )
    )
    return "en" if en > pl else "pl" if pl > en else default


def normalize(text):
    lower = text.lower().replace("ł", "l")
    plain = "".join(c for c in unicodedata.normalize("NFD", lower) if not unicodedata.combining(c))
    return " ".join(plain.split()).strip(" .?!,")


# Bounded arithmetic with no Python evaluation, exponentiation, names or function calls.
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def calculate(expr):
    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) in (float, int):
            n = node.value
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            n = OPS[type(node.op)](value(node.left), value(node.right))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            n = value(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        else:
            raise ValueError
        if abs(n) > 10**15:
            raise ValueError
        return n

    if len(expr) > 120 or not re.fullmatch(r"[0-9+*/(). \-]+", expr):
        raise ValueError
    return f"{value(ast.parse(expr, mode='eval').body):.12g}"


APPS = {
    "kalkulator": "calc",
    "calculator": "calc",
    "notatnik": "notepad",
    "notepad": "notepad",
    "paint": "mspaint",
    "file explorer": "explorer",
    "explorer": "explorer",
    "eksplorator plikow": "explorer",
    "menedzer zadan": "taskmgr",
    "task manager": "taskmgr",
}
PHRASES = {
    "time": (
        "ktora godzina|ktora jest godzina|ktora jest teraz godzina|ktora jest|podaj godzine|jaka jest godzina|godzina",
        "what time is it|what's the time|what is the time|time|tell me the time|what time is it now",
    ),
    "date": (
        "data|jaka jest data|jaka jest dzis data|jaki dzis dzien|jaki jest dzisiaj dzien|podaj date",
        "date|what day is it|what's the date|what is the date today|what is today's date",
    ),
    "help": ("pomoc|co potrafisz|co umiesz|pokaz polecenia", "help|what can you do|show commands"),
    "cancel": (
        "anuluj minutnik|wylacz minutnik|zatrzymaj minutnik",
        "cancel timer|cancel the timer|stop timer",
    ),
    "screen": (
        "co widzisz na ekranie|opisz ekran|co jest na ekranie|pokaz ekran",
        "describe my screen|what's on my screen|what is on my screen|look at my screen",
    ),
    "controls": ("pokaz przyciski|pokaz elementy okna", "show controls|show buttons"),
    "up": ("glosniej|zwieksz glosnosc|podglos", "volume up|turn up the volume|louder"),
    "down": ("ciszej|zmniejsz glosnosc|scisz", "volume down|turn down the volume|quieter"),
    "mute": ("przelacz wyciszenie|przelacz dzwiek", "toggle mute"),
    "play": (
        "pauza|wznow muzyke|odtworz muzyke|zatrzymaj muzyke",
        "pause music|play music|play pause",
    ),
    "next": ("nastepny utwor|nastepna piosenka", "next song|next track"),
    "previous": ("poprzedni utwor", "previous song|previous track"),
    "hello": ("czesc|hej|dzien dobry|witaj", "hi|hello|hey|good morning"),
}
FIXED = {
    p: Intent(kind, "", lang)
    for kind, phrases in PHRASES.items()
    for lang, group in zip(("pl", "en"), phrases)
    for p in group.split("|")
}

NUMBERS = {"jedna": 1, "jedno": 1, "dwie": 2}
for digits, tens in [
    (
        "zero jeden dwa trzy cztery piec szesc siedem osiem dziewiec dziesiec jedenascie dwanascie trzynascie czternascie pietnascie szesnascie siedemnascie osiemnascie dziewietnascie",
        "dwadziescia trzydziesci czterdziesci piecdziesiat szescdziesiat siedemdziesiat osiemdziesiat dziewiecdziesiat",
    ),
    (
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen",
        "twenty thirty forty fifty sixty seventy eighty ninety",
    ),
]:
    NUMBERS.update({word: i for i, word in enumerate(digits.split())})
    for i, word in enumerate(tens.split(), 2):
        NUMBERS[word] = i * 10
        for n, unit in enumerate(digits.split()[1:10], 1):
            NUMBERS[word + " " + unit] = 10 * i + n
NUMBER = re.compile(r"\b(?:" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")\b")


def with_digits(text):
    return NUMBER.sub(lambda m: str(NUMBERS[m[0]]), text)


TIMER = re.compile(
    r"(?:(?:ustaw |wlacz |start |set )?(?:a )?(?:minutnik|timer)(?: na| for)? )?(\w{1,8}) (sekund[aye]?|seconds?|minut[aye]?|minutes?|godzin[aye]?|hours?)( timer)?"
)


@lru_cache(maxsize=256)
def parse(text, default="pl"):
    q = normalize(text)
    q = re.sub(r"^(?:(?:hej |hey )?sense|sens)[, ]+", "", q)
    q = re.sub(r"^(?:please|prosze|powiedz mi|can you|could you|czy mozesz)[, ]+", "", q)
    q = re.sub(r"[, ]+(?:please|prosze)$", "", q)
    if q in FIXED:
        return FIXED[q]
    match = re.fullmatch(r"(otworz|uruchom|wlacz|open|launch|start) (?:the )?(.+)", q)
    if match and match[2] in APPS:
        return Intent(
            "open", APPS[match[2]], "en" if match[1] in ("open", "launch", "start") else "pl"
        )
    match = re.fullmatch(
        r"(pokaz|wskaz|kliknij|show|point to|click) (?:przycisk |the |button )?(.{1,75})", q
    )
    if match:
        lang = "pl" if match[1] in ("pokaz", "wskaz", "kliknij") else "en"
        return Intent(
            "click" if match[1] in ("kliknij", "click") else "point", match[2].strip('“”"„'), lang
        )
    match = TIMER.fullmatch(with_digits(q))
    if match and ("minutnik" in q or "timer" in q):
        count = NUMBERS.get(
            match[1], int(match[1]) if match[1].isascii() and match[1].isdecimal() else 0
        )
        factor = (
            3600
            if match[2].startswith(("godz", "hour"))
            else 60
            if match[2].startswith("min")
            else 1
        )
        lang = "en" if "timer" in q else "pl"
        if 0 < count * factor <= 86400:
            return Intent("timer", str(count * factor), lang)
        return Intent("invalid_timer", "", lang)
    expr = re.sub(r"^(?:ile (?:to|jest|wynosi)|oblicz|calculate|what is|what's) ", "", q)
    expr = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", with_digits(expr))
    for word, symbol in (
        ("plus", "+"),
        ("minus", "-"),
        ("razy", "*"),
        ("times", "*"),
        ("divided by", "/"),
        ("podzielone przez", "/"),
        ("×", "*"),
        ("÷", "/"),
        (",", "."),
    ):
        expr = expr.replace(word, symbol)
    if len(expr) <= 120 and re.fullmatch(r"[0-9+*/(). \-]+", expr) and re.search(r"[+*/\-]", expr):
        lang = (
            "en"
            if q.startswith(("what", "calculate"))
            else "pl"
            if q.startswith(("ile", "oblicz"))
            else default
        )
        try:
            return Intent("math", calculate(expr), lang)
        except (ValueError, SyntaxError, ArithmeticError):
            return Intent("invalid_math", "", lang)
    return None


def answer(intent):
    kind = intent.kind
    if kind == "math":
        return intent.arg.replace(".", ",") if intent.lang == "pl" else intent.arg
    if kind == "time":
        return datetime.now().strftime("%H:%M")
    if kind == "date":
        now = datetime.now()
        day = (
            ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]
            if intent.lang == "pl"
            else ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        )[now.weekday()]
        return f"{day.capitalize()}, {now:%d.%m.%Y}"
    return {
        "hello": ("Cześć! W czym mogę Ci pomóc?", "Hello! How can I help?"),
        "invalid_math": ("Sprawdź działanie i dzielnik.", "Check the expression and divisor."),
        "invalid_timer": (
            "Wybierz czas od 1 sekundy do 24 godzin.",
            "Choose 1 second to 24 hours.",
        ),
        "help": (
            "Spróbuj „Oblicz 42 razy 8”, „Ustaw minutnik na 5 minut” albo „Otwórz notatnik”. W Windows mogę też wskazać przycisk, np. „Wskaż Zapisz”. Z ikoną ekranu dołączysz obraz okna do pytania.",
            "Try “Calculate 42 times 8”, “Set a timer for 5 minutes” or “Open Notepad”. On Windows, try “Point to Save”. Use the screen icon to attach a window to your question.",
        ),
    }.get(kind, (None, None))[intent.lang == "en"]
