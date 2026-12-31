"""Общее для build, check и read: формат карточек, сборка content.xml, ключи ответов.

Пак — папка: pack.yaml (о паке), раунды по порядку имён, media/ (файлы), solve/ (переборы для задач).
Раунд — одно из двух:
  r01.yaml          весь раунд одним файлом (образец — packs/proba, переборы — в solve/ пака);
  r01/              round.yaml (о раунде) и темы t1.yaml, t2.yaml… — чтобы темы писали параллельно, каждый в свой файл;
                    переборы — в r01/solve/. Пока тем нет, раунд пропускается.
Номер раунда — из имени: от него зависят цены и число особых. Все поля карточки — в QUESTION ниже.
"""
import csv
import difflib
import io
import re
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

import yaml
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
XSD = Path(__file__).resolve().parent / "siq_5.xsd"
INDEX = ROOT / "index" / "answers.csv"
INDEX_COLUMNS = ["answer", "aliases", "pack", "round", "theme", "price", "note"]
NS = "https://github.com/VladimirKhil/SI/blob/master/assets/siq_5.xsd"

FOLDERS = {"image": "Images", "audio": "Audio", "video": "Video", "html": "Html"}
CONTENT_KINDS = ["text", *FOLDERS, "say"]  # порядок показа в краткой записи; say — устный текст ведущего
QUESTION_TYPES = ["simple", "withButton", "stake", "stakeAll", "secret", "secretPublicPrice", "secretNoQuestion",
                  "noRisk", "forYourself", "forAll", "custom"]
ROUND_TYPES = ["standart", "table", "final", "themeList"]
ANSWER_TYPES = ["text", "number", "point", "select", "client"]

INFO = {"authors": list, "sources": list, "comment": str, "showman": str}
PACK = {"name": str, "id": str, "date": str, "language": str, "difficulty": int, "publisher": str,
        "restriction": str, "contact": str, "logo": str, "tags": list, "imported": str, "rounds": int, **INFO}
ROUND = {"name": str, "type": str, "price_step": int, "themes": list, **INFO}
THEME = {"name": str, "mechanic": int, "questions": list, **INFO}
QUESTION = {
    # уходит в .siq
    "price": int, "type": str, **{kind: str for kind in CONTENT_KINDS}, "content": list,
    "answer": str, "accept": list, "wrong": list, "answer_content": list,
    "answer_type": str, "deviation": str, "options": dict, "duration": int, "secret": dict, **INFO,
    # служебное: только для check
    "checked": str, "false_at": list, "structure": dict, "solver": str, "allow": dict,
}
ITEM = {**{kind: str for kind in CONTENT_KINDS}, "placement": str, "duration": str, "wait": str}
SECRET = {"theme": str, "price": list, "to": str}
STRUCTURE = {"unit": str, "take": str, "gives": str}


class PackError(Exception):
    """Пак нельзя прочитать или собрать; текст — «файл: что не так: что сделать»."""


# --- чтение yaml -----------------------------------------------------------------------------------------------

class _Loader(yaml.BaseLoader):
    """Всё — строки: «Да», 1945 и 12:30 остаются как написаны. Повтор ключа — ошибка, а не тихая потеря."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key, _ in node.value:
            if key.value in seen:
                raise yaml.constructor.ConstructorError(None, None, f"поле «{key.value}» записано дважды", key.start_mark)
            seen.add(key.value)
        return super().construct_mapping(node, deep)


def _load_yaml(path, shown):
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=_Loader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        line = f", строка {mark.line + 1}" if mark else ""
        raise PackError(f"{shown}{line}: не читается как yaml ({getattr(e, 'problem', None) or e}): "
                        "поправь отступы и кавычки") from None
    except UnicodeDecodeError:
        raise PackError(f"{shown}: файл не в UTF-8: сохрани в UTF-8") from None
    return data


def _clean(value):
    return value.replace("\r\n", "\n").replace("\r", "\n").strip("\n").rstrip()


def _shape(data, schema, where):
    """Сверяет имена и вид полей, пустые поля убирает. Опечатка в имени поля — ошибка."""
    if not isinstance(data, dict):
        raise PackError(f"{where}: ожидались поля «имя: значение»: сверь с packs/proba")
    out = {}
    for key, value in data.items():
        if key not in schema:
            near = difflib.get_close_matches(key, schema, 1)
            raise PackError(f"{where}: незнакомое поле «{key}»: " +
                            (f"похоже на «{near[0]}»" if near else f"есть только {', '.join(schema)}"))
        kind = schema[key]
        if value == "" or value == [] or value == {}:
            continue
        if kind is list and isinstance(value, str):
            value = [value]
        if kind is int:
            if not isinstance(value, str) or not re.fullmatch(r"-?\d+", value):
                raise PackError(f"{where}: «{key}» — не целое число: запиши цифрами")
            value = int(value)
        elif not isinstance(value, kind):
            names = {str: "строка", list: "список", dict: "поля «имя: значение»"}
            raise PackError(f"{where}: «{key}» — нужна {names[kind]}" if kind is str else
                            f"{where}: «{key}» — нужны {names[kind]}" if kind is dict else
                            f"{where}: «{key}» — нужен {names[kind]}")
        out[key] = _clean(value) if isinstance(value, str) else value
    return out


def _strings(values, where, key):
    if not all(isinstance(v, str) for v in values):
        raise PackError(f"{where}: в списке «{key}» не строка: возьми значение в кавычки")
    return [_clean(v) for v in values]


def _content(values, where, key):
    if isinstance(values, str):
        return [{"text": _clean(values)}]
    if not isinstance(values, list):
        raise PackError(f"{where}: «{key}» — нужен список кусков «- text: …»")
    items = [_shape(v, ITEM, f"{where}, {key}") for v in values]
    for item in items:
        if sum(kind in item for kind in CONTENT_KINDS) != 1:
            raise PackError(f"{where}: в куске «{key}» должно быть ровно одно из {', '.join(CONTENT_KINDS)}: "
                            "раздели на отдельные куски")
    return items


def _one_of(value, allowed, where, key):
    if value is not None and value not in allowed:
        raise PackError(f"{where}: «{key}: {value}» не бывает: выбери из {', '.join(allowed)}")


@dataclass
class Round:
    file: str
    data: dict
    number: int
    dir: Path  # здесь лежит solve/ раунда
    theme_files: list = field(default_factory=list)  # пусто, если раунд — один файл


@dataclass
class Pack:
    dir: Path
    shown: str
    meta: dict
    rounds: list = field(default_factory=list)
    skipped: list = field(default_factory=list)  # чего ещё нет или что не прочиталось — строками для человека

    def questions(self):
        """Все вопросы: (раунд, тема, вопрос, место для сообщения)."""
        for rnd in self.rounds:
            for t, theme in enumerate(rnd.data["themes"], 1):
                for question in theme["questions"]:
                    yield rnd, theme, question, place(rnd, t, theme, question)


def place(rnd, t, theme, question=None):
    name = f"«{theme.get('name', '')}»"
    where = f"{rnd.theme_files[t - 1]}, {name}" if rnd.theme_files else f"{rnd.file}, тема {t} {name}"
    return where if question is None else f"{where}, {question.get('price', '?')}"


def load(directory, only=None):
    """only — «r02/t3»: пишется одна тема, соседние файлы могут быть недописаны; нечитаемый сосед — в skipped."""
    directory = Path(directory)
    shown = directory.as_posix()
    if not (directory / "pack.yaml").is_file():
        raise PackError(f"{shown}/pack.yaml: файла нет: создай по образцу packs/proba/pack.yaml")
    where = f"{shown}/pack.yaml"
    meta = _shape(_load_yaml(directory / "pack.yaml", where), PACK, where)
    _info_lists(meta, where)
    if "name" not in meta:
        raise PackError(f"{where}: нет названия пака: добавь name")
    pack = Pack(directory, shown, meta)
    known = sorted([p.name for p in directory.glob("*.y*ml")] +
                   [p.name for p in directory.iterdir() if p.is_dir() and list(p.glob("*.y*ml"))])
    for name in known:
        if name == "pack.yaml":
            continue
        if not re.fullmatch(r"r\d\d(\.yaml)?", name):
            raise PackError(f"{shown}/{name}: лишний файл: раунды называй r01.yaml или папкой r01/, дальше r02…")
        if f"{name}.yaml" in known:
            raise PackError(f"{shown}/{name}: раунд записан дважды, папкой и файлом: оставь одно")
        where, number = f"{shown}/{name}", int(name[1:3])
        if name.endswith(".yaml"):
            pack.rounds.append(Round(where, _load_round(directory / name, where), number, directory))
            continue
        rnd = _load_round_dir(pack, name, where, number, only)
        if rnd.data["themes"]:
            pack.rounds.append(rnd)
        else:
            pack.skipped.append(f"{where}: тем ещё нет, раунд пропущен")
    if only and not any(f"{shown}/{only}.yaml" in rnd.theme_files for rnd in pack.rounds):
        raise PackError(f"{shown}/{only}.yaml: такой темы нет: назови её как r02/t3")
    if not pack.rounds:
        raise PackError(f"{shown}: нет ни одного раунда: создай r01.yaml")
    return pack


def _load_round_dir(pack, name, where, number, only):
    """Раунд-папка: round.yaml без тем и по файлу на тему."""
    directory = pack.dir / name
    files = {p.name for p in directory.glob("*.y*ml")}
    if "round.yaml" not in files:
        raise PackError(f"{where}/round.yaml: файла нет: создай и впиши name")
    themes = sorted(files - {"round.yaml"})
    for extra in themes:
        if not re.fullmatch(r"t[1-9]\.yaml", extra):
            raise PackError(f"{where}/{extra}: лишний файл: темы называй t1.yaml, t2.yaml…")
    head = _load_yaml(directory / "round.yaml", f"{where}/round.yaml")
    if isinstance(head, dict) and "themes" in head:
        raise PackError(f"{where}/round.yaml: темы лежат отдельными файлами: убери themes")
    rnd = Round(f"{where}/round.yaml", _load_round(directory / "round.yaml", f"{where}/round.yaml"), number, directory)
    for file in themes:
        shown = f"{where}/{file}"
        try:
            theme = _load_theme(_load_yaml(directory / file, shown), shown)
        except PackError as e:
            if not only or shown == f"{pack.shown}/{only}.yaml":
                raise
            pack.skipped.append(f"соседняя тема пока не читается — {e}")
            continue
        rnd.data["themes"].append(theme)
        rnd.theme_files.append(shown)
    return rnd


def _info_lists(data, where):
    for key in ("authors", "sources", "tags"):
        if key in data:
            data[key] = _strings(data[key], where, key)


def _load_round(path, where):
    data = _shape(_load_yaml(path, where), ROUND, where)
    _info_lists(data, where)
    if "name" not in data:
        raise PackError(f"{where}: нет названия раунда: добавь name")
    _one_of(data.get("type"), ROUND_TYPES, where, "type")
    themes = []
    for t, raw in enumerate(data.get("themes", []), 1):
        themes.append(_load_theme(raw, f"{where}, тема {t}"))
    data["themes"] = themes
    return data


def _load_theme(raw, where):
    theme = _shape(raw, THEME, where)
    if "name" not in theme:
        raise PackError(f"{where}: нет названия темы: добавь name")
    _info_lists(theme, where)
    theme["questions"] = [_load_question(q, f"{where} «{theme['name']}», вопрос {n}")
                          for n, q in enumerate(theme.get("questions", []), 1)]
    return theme


def _load_question(raw, where):
    q = _shape(raw, QUESTION, where)
    if "price" not in q:
        raise PackError(f"{where}: нет цены: добавь price")
    _info_lists(q, where)
    for key in ("accept", "wrong", "false_at"):
        if key in q:
            q[key] = _strings(q[key], where, key)
    if "false_at" in q:
        if not all(re.fullmatch(r"\d+", v) for v in q["false_at"]):
            raise PackError(f"{where}: false_at — не номер пункта: запиши цифрами")
        q["false_at"] = [int(v) for v in q["false_at"]]
    _one_of(q.get("type"), QUESTION_TYPES, where, "type")
    _one_of(q.get("answer_type"), ANSWER_TYPES, where, "answer_type")
    if "content" in q and any(kind in q for kind in CONTENT_KINDS):
        raise PackError(f"{where}: и content, и отдельные text/image/say: оставь что-то одно")
    for key in ("content", "answer_content"):
        if key in q:
            q[key] = _content(q[key], where, key)
    if "options" in q:
        q["options"] = {k: _content(v, where, "options") for k, v in q["options"].items()}
    if "secret" in q:
        secret = q["secret"] = _shape(q["secret"], SECRET, f"{where}, secret")
        if "price" in secret:
            values = _strings(secret["price"], where, "secret.price")
            if len(values) not in (1, 3) or not all(re.fullmatch(r"\d+", v) for v in values):
                raise PackError(f"{where}: secret.price — нужно число или [от, до, шаг]")
            secret["price"] = [int(v) for v in values]
    if "structure" in q:
        q["structure"] = _shape(q["structure"], STRUCTURE, f"{where}, structure")
        if set(q["structure"]) != set(STRUCTURE):
            raise PackError(f"{where}: в structure нужны все три поля: unit, take, gives")
        _one_of(q["structure"]["unit"], UNITS, where, "unit")
        _one_of(q["structure"]["take"], TAKES, where, "take")
    if "allow" in q and not all(isinstance(v, str) for v in q["allow"].values()):
        raise PackError(f"{where}: allow — нужны пары «правило: причина»")
    return q


# --- содержание вопроса ----------------------------------------------------------------------------------------

def question_items(q):
    """Куски вопроса по порядку показа. Краткая запись text + image + say разворачивается в список:
    всё, кроме последнего куска на экране, идёт с wait: false — тогда текст и картинка видны вместе."""
    if "content" in q:
        return q["content"]
    items = [{kind: q[kind]} for kind in CONTENT_KINDS if kind in q]
    on_screen = [i for i in items if "say" not in i]
    return [{**i, "wait": "false"} if i in on_screen[:-1] else i for i in items]


def item_kind(item):
    return next(kind for kind in CONTENT_KINDS if kind in item)


def is_external(value):
    return "://" in value


def media_items(pack):
    """Все ссылки на файлы: (вид, имя, место)."""
    if "logo" in pack.meta:
        yield "image", pack.meta["logo"], f"{pack.shown}/pack.yaml"
    for _, _, q, where in pack.questions():
        groups = [question_items(q), q.get("answer_content", []), *q.get("options", {}).values()]
        for item in (i for group in groups for i in group):
            if item_kind(item) in FOLDERS:
                yield item_kind(item), item[item_kind(item)], where


def question_text(q):
    """Всё, что игрок читает и слышит в вопросе, без вариантов ответа."""
    return "\n".join(i.get("text", i.get("say", "")) for i in question_items(q) if "text" in i or "say" in i)


UNITS = ["words", "sentences", "lines", "paragraphs"]
TAKES = ["first_letters", "first_words", "word_counts"]


def words(text):
    return re.findall(r"\w+(?:[-’']\w+)*", text)


def structure_of(text, unit, take):
    split = {"words": r"\s+", "sentences": r"(?<=[.!?…])[»”\")]*\s+", "lines": r"\n", "paragraphs": r"\n\s*\n"}[unit]
    parts = [w for w in (words(p) for p in re.split(split, text)) if w]
    if take == "first_letters":
        return "".join(p[0][0] for p in parts)
    return " ".join(p[0] if take == "first_words" else str(len(p)) for p in parts)


# --- ключи ответов ---------------------------------------------------------------------------------------------

def normalize(text):
    return " ".join(re.findall(r"\w+", text.lower().replace("ё", "е")))


def answer_keys(*answers):
    """Ключи для поиска повтора: ответ целиком, без скобок, текст в кавычках.
    Регистр, «ё», знаки не важны; голое число или буква варианта ключом не бывает."""
    keys = set()
    for answer in answers:
        bare = re.sub(r"\([^)]*\)", " ", answer)
        for variant in (answer, bare, *re.findall(r"«([^«»]+)»", bare)):
            key = normalize(variant)
            if len(key) > 1 and not key.replace(" ", "").isdigit():
                keys.add(key)
    return keys


def spoken_answers(q):
    """Ответы словами: у вопроса с вариантами вместо буквы — текст варианта."""
    if "options" in q:
        return [i["text"] for i in q["options"].get(q.get("answer"), []) if "text" in i]
    return [a for a in [q.get("answer"), *q.get("accept", [])] if a]


def index_rows(pack):
    for rnd, theme, q, _ in pack.questions():
        answers = spoken_answers(q)
        if answers:
            yield {"answer": answers[0], "aliases": "|".join(answers[1:]), "pack": pack.meta["name"],
                   "round": rnd.data["name"], "theme": theme["name"], "price": str(q["price"]), "note": ""}


def load_index(path):
    path = Path(path)
    if not path.is_file():
        raise PackError(f"{path}: индекса ответов нет: повторы не с чем сверить, верни файл или укажи --index")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != INDEX_COLUMNS:
            raise PackError(f"{path}: колонки не те: нужны {','.join(INDEX_COLUMNS)}")
        rows = list(reader)
    for n, row in enumerate(rows, 1):
        if None in row or None in row.values():
            raise PackError(f"{path}, запись {n}: число колонок не {len(INDEX_COLUMNS)}: "
                            "возьми ответ с запятой в кавычки")
    return rows


def rows_to_csv(rows, header=True):
    out = io.StringIO()
    writer = csv.DictWriter(out, INDEX_COLUMNS, lineterminator="\n")
    if header:
        writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


# --- сборка ----------------------------------------------------------------------------------------------------

def _el(parent, tag, text=None, **attrs):
    element = etree.SubElement(parent, f"{{{NS}}}{tag}", **attrs)
    if text is not None:
        element.text = text
    return element


def _add_info(parent, data):
    if not any(key in data for key in INFO):
        return
    info = _el(parent, "info")
    for key, one in (("authors", "author"), ("sources", "source")):
        if key in data:
            box = _el(info, key)
            for value in data[key]:
                _el(box, one, value)
    if "comment" in data:
        _el(info, "comments", data["comment"])
    if "showman" in data:
        _el(info, "showmanComments", data["showman"])


def _add_content(params, name, items):
    param = _el(params, "param", name=name, type="content")
    for item in items:
        kind = item_kind(item)
        attrs = {}
        if kind in FOLDERS:
            attrs["type"] = kind
            if not is_external(item[kind]):
                attrs["isRef"] = "True"
        placement = item.get("placement", {"say": "replic", "audio": "background"}.get(kind, "screen"))
        if placement != "screen":
            attrs["placement"] = placement
        if "duration" in item:
            attrs["duration"] = item["duration"]
        if item.get("wait", "").lower() == "false":
            attrs["waitForFinish"] = "False"
        _el(param, "item", item[kind], **attrs)


def _add_question(parent, q):
    element = _el(parent, "question", price=str(q["price"]), **({"type": q["type"]} if "type" in q else {}))
    _add_info(element, q)
    params = _el(element, "params")
    if q.get("type", "").startswith("secret"):
        secret = q.get("secret", {})
        if "theme" in secret:
            _el(params, "param", secret["theme"], name="theme")
        if "price" in secret:
            low, high, step = secret["price"] if len(secret["price"]) == 3 else (*secret["price"] * 2, 0)
            _el(_el(params, "param", name="price", type="numberSet"), "numberSet",
                minimum=str(low), maximum=str(high), step=str(step))
        _el(params, "param", secret.get("to", "exceptCurrent"), name="selectionMode")
    items = question_items(q)
    if items:
        _add_content(params, "question", items)
    answer_type = q.get("answer_type", "select" if "options" in q else None)
    if answer_type:
        _el(params, "param", answer_type, name="answerType")
    if "options" in q:
        group = _el(params, "param", name="answerOptions", type="group")
        for key, option in q["options"].items():
            _add_content(group, key, option)
    if "deviation" in q:
        _el(params, "param", q["deviation"], name="answerDeviation")
    if "duration" in q:
        _el(params, "param", str(q["duration"]), name="answerDuration")
    if "answer_content" in q:
        _add_content(params, "answer", q["answer_content"])
    right = _el(element, "right")
    for value in [q.get("answer", ""), *q.get("accept", [])]:
        _el(right, "answer", value)
    if "wrong" in q:
        wrong = _el(element, "wrong")
        for value in q["wrong"]:
            _el(wrong, "answer", value)
    if not len(params):  # пустой params схема не пускает
        element.remove(params)


def to_xml(pack):
    """content.xml пака, проверенный схемой siq_5.xsd."""
    meta = pack.meta
    attrs = {"name": meta["name"], "version": "5", "id": meta.get("id", str(uuid.uuid5(uuid.NAMESPACE_URL, meta["name"])))}
    for key, attr in (("restriction",) * 2, ("date",) * 2, ("publisher",) * 2, ("contact", "contactUri"),
                      ("difficulty",) * 2, ("language",) * 2):
        if key in meta:
            attrs[attr] = str(meta[key])
    if "logo" in meta:
        attrs["logo"] = "@" + meta["logo"]
    try:
        root = etree.Element(f"{{{NS}}}package", nsmap={None: NS}, **attrs)
        if "tags" in meta:
            tags = _el(root, "tags")
            for tag in meta["tags"]:
                _el(tags, "tag", tag)
        _add_info(root, meta)
        rounds = _el(root, "rounds")
        for rnd in pack.rounds:
            data = rnd.data
            round_el = _el(rounds, "round", name=data["name"], **({"type": data["type"]} if "type" in data else {}))
            _add_info(round_el, data)
            themes = _el(round_el, "themes")
            for theme in data["themes"]:
                theme_el = _el(themes, "theme", name=theme["name"])
                _add_info(theme_el, theme)
                questions = _el(theme_el, "questions")
                for question in theme["questions"]:
                    _add_question(questions, question)
    except ValueError as e:
        raise PackError(f"{pack.shown}: в тексте знак, которого не бывает в XML ({e}): "
                        "найди и удали невидимый символ") from None
    schema = etree.XMLSchema(etree.parse(str(XSD)))
    if not schema.validate(root):
        error = schema.error_log.last_error
        raise PackError(f"{pack.shown}: не проходит схему siq_5.xsd ({error.message}): поправь названное поле")
    return etree.tostring(root, xml_declaration=True, encoding="utf-8")


def media_problem(pack, kind, name):
    """Что не так со ссылкой на файл: (что не так, что сделать) или None."""
    extensions = {"image": ["png", "jpg", "jpeg", "gif", "webp"], "audio": ["mp3", "ogg", "wav", "m4a", "opus"],
                  "video": ["mp4", "webm"], "html": ["html"]}[kind]
    if is_external(name):
        return f"внешняя ссылка {name}", "она протухнет — скачай файл в media/"
    if "/" in name or "\\" in name or name.startswith("."):
        return f"путь вместо имени файла: {name}", "положи файл прямо в media/ и напиши одно имя"
    path = pack.dir / "media" / name
    if not path.is_file() or name not in {p.name for p in path.parent.iterdir()}:  # регистр имени важен
        return f"нет файла media/{name}", "положи файл или поправь имя (регистр важен)"
    if path.stat().st_size == 0:
        return f"файл media/{name} пустой", "положи настоящий файл"
    if path.suffix.lower().lstrip(".") not in extensions:
        return f"{name} — не {kind}", f"нужно расширение {', '.join(extensions)}"
    return None


def pack_zip(pack):
    """Готовый .siq в памяти. Один и тот же пак всегда даёт одни и те же байты."""
    files = {"content.xml": to_xml(pack)}
    types = {"xml": "si/xml"}
    for kind, name, where in media_items(pack):
        if is_external(name):
            continue
        problem = media_problem(pack, kind, name)
        if problem and not (pack.meta.get("imported") and (pack.dir / "media" / name).is_file()):
            raise PackError(f"{where}: {problem[0]}: {problem[1]}")
        # библиотека игры раскодирует имена сама (ZipSIPackageContainer), поэтому кириллица — в %XX
        files[f"{FOLDERS[kind]}/{quote(name)}"] = (pack.dir / "media" / name).read_bytes()
        types[Path(name).suffix.lower().lstrip(".")] = f"si/{kind}"
    defaults = "".join(f'<Default Extension="{ext}" ContentType="{kind}" />' for ext, kind in sorted(types.items()))
    files["[Content_Types].xml"] = ('<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/'
                                    f'package/2006/content-types">{defaults}</Types>').encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
    return out.getvalue()
