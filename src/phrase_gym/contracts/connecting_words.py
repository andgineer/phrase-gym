from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.sentence_gaps import WORD
from phrase_gym.contracts.word_text import folded, marks_as_letters

ENGLISH = """
a an the and or but nor so if than then that this these those as not no yes
some any each both either
to of for with in on at by from about into onto over under up down out off
through after before since until without between
i me my you your he him his she her it its we us our they them their
who whom whose which what when where why how there here
am is are was were be been being do does did done have has had having
can could may might must shall should will would
i'm i've i'd i'll you're you've you'd you'll he's she's it's we're we've we'll
they're they've that's there's what's isn't aren't wasn't weren't don't doesn't
didn't haven't hasn't hadn't can't couldn't won't wouldn't shouldn't
"""
# "sein" is listed as the verb and the possessive.
GERMAN = """
der die das den dem des ein eine einen einem einer eines
kein keine keinen keinem keiner keines
und oder aber denn dass ob weil wenn als wie so nicht noch ja nein
dieser diese dieses diesen diesem
mein meine meinen meinem meiner dein deine deinen deinem deiner
sein seine seinen seinem seiner ihr ihre ihren ihrem ihrer
unser unsere unseren unserem euer eure euren eurem
zu von mit auf für in an im am ins ans aus bei bis durch gegen nach ohne über um
unter vor zum zur beim vom hinter neben zwischen
ich du er sie es wir mich dich ihn ihm ihnen mir dir uns euch sich man
wer was wo wohin woher wann warum da hier
bin bist ist sind seid war waren gewesen
habe hast hat haben hatte hatten werde wirst wird werden wurde wurden
"""
# Grammatical words that recur in any text. Words such as "take" or "arm" carry the meaning of a
# target, however short they are.
CONNECTING_WORDS: dict[LearningLanguage, frozenset[str]] = {
    "en": frozenset(ENGLISH.split()),
    "de": frozenset(GERMAN.split()),
}
# A language without a list falls back to the length of a word.
CONNECTING_LETTERS = 3


def carries_meaning(wording: str, language: LearningLanguage) -> bool:
    """Whether any word of the wording is more than a grammatical connection."""
    listed = CONNECTING_WORDS.get(language)
    comparable = folded(wording).replace("’", "'")
    found = (
        comparable[slice(*word.span())] for word in WORD.finditer(marks_as_letters(comparable))
    )
    return any(
        len(word) > CONNECTING_LETTERS if listed is None else word not in listed for word in found
    )
