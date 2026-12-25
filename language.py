"""Which language a question is in, so an answer about a document in another language still comes back in the reader's own."""
import re

_SCRIPTS = (("Japanese", r"[\u3040-\u30ff]"), ("Korean", r"[\uac00-\ud7af]"), ("Chinese", r"[\u4e00-\u9fff]"), ("Thai", r"[\u0e00-\u0e7f]"),
            ("Arabic", r"[\u0600-\u06ff]"), ("Russian", r"[\u0400-\u04ff]"), ("Hindi", r"[\u0900-\u097f]"))
_WORDS = {
    "English": "the is are we do does can what when who how much many our my of to and it if for in have there which where why will would may may must you your i be on from with get pay",
    "French": "le la les des du est sont que qui quoi quand comment combien nous vous notre mon ma mes et pour dans avec peut peut-on puis-je si où pourquoi quel quelle au aux un une ce il elle je on",
    "Spanish": "el la los las es son que qué quién cuándo cuánto cuánta cómo dónde podemos puedo nuestro mi y para en con si una un del al hay cuál por se tenemos",
    "Portuguese": "o os as é são que quem quando quanto como onde podemos posso nosso nossa meu minha e para em com se uma um do da dos das não há qual no na nos",
    "German": "der die das ist sind was wer wann wie viel wir können kann unser unsere mein und für mit wenn ein eine den dem zu wo warum welche ich es im nicht auf",
    "Italian": "il lo la gli è sono che chi quando quanto come dove possiamo posso nostro mio e per in con se una un del della dei c'è quale di non si",
    "Dutch": "de het is zijn wat wie wanneer hoe veel we kunnen kan onze mijn en voor met als een van te waar waarom welke ik niet op",
    "Indonesian": "apa siapa kapan berapa bagaimana di mana kami kita bisa saya dan untuk dengan jika yang ini itu ada dari ke tidak adalah boleh apakah",
}
_SETS = {name: set(words.split()) for name, words in _WORDS.items()}


def of(text: str) -> str:
    """The language's English name, or an empty string when it isn't clear."""
    for name, pattern in _SCRIPTS:
        if re.search(pattern, text):
            return name
    words = re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", text.lower())
    score = sorted(((sum(w in known for w in words), name) for name, known in _SETS.items()), reverse=True)
    best = [name for n, name in score if n == score[0][0]]
    if not score[0][0]:
        return ""
    return best[0] if len(best) == 1 else "English" if "English" in best else ""


def rule(text: str) -> str:
    """A closing line for a prompt. Models follow it better at the end than among other rules."""
    name = of(text)
    return f"Write in {name}, the language of the question. Keep quotes in their own language." if name else "Write in the same language as the question. Keep quotes in their own language."
