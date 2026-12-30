#!/usr/bin/env python3
"""Разбирает .siq на карточки и строки индекса ответов.

  python3 tools/read.py старый.siq packs/staryi                 карточки в новую папку, строки индекса — в index-rows.csv рядом с ними
  python3 tools/read.py старый.siq packs/staryi --add-index     и сразу дописать строки в index/answers.csv
  python3 tools/read.py packs/proba --add-index                 дописать в индекс ответы готового пака

Чужой .siq — недоверенный архив: имена и размеры проверяются до записи, XML читается без внешних сущностей.
Не прошёл проверку — на диске не остаётся ничего.
"""
import argparse
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import unquote

import yaml
from lxml import etree

import siq
from siq import PackError

MAX_ENTRIES = 5000
MAX_XML = 20 * 2**20
MAX_FILE = 200 * 2**20
MAX_TOTAL = 500 * 2**20
RATIO_FROM, MAX_RATIO = 2**20, 200  # больше мегабайта и сжато сильнее 200:1 — бомба, а не текст


def _open_zip(path):
    try:
        return zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as e:
        raise PackError(f"{path}: не открывается как .siq ({e}): проверь файл") from None


def _entries(archive, path):
    """Проверенный перечень: {(папка, имя без %XX): запись}. Опасное имя — отказ от всего файла."""
    infos = archive.infolist()
    if len(infos) > MAX_ENTRIES:
        raise PackError(f"{path}: в архиве {len(infos)} файлов, предел {MAX_ENTRIES}: это не пак")
    found, total = {}, 0
    for info in infos:
        name = unquote(info.filename)
        parts = name.replace("\\", "/").split("/")
        if (name.startswith(("/", "\\")) or ".." in parts or ":" in parts[0] or
                any(ord(c) < 32 for c in name)):
            raise PackError(f"{path}: опасное имя внутри архива «{name!r}»: не открывай этот файл")
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise PackError(f"{path}: внутри архива ссылка вместо файла «{name}»: не открывай этот файл")
        if info.flag_bits & 1:
            raise PackError(f"{path}: архив под паролем: сохрани без пароля")
        total += info.file_size
        if info.file_size > MAX_FILE or total > MAX_TOTAL:
            raise PackError(f"{path}: распакованный пак больше {MAX_TOTAL // 2**20} МБ или файл больше "
                            f"{MAX_FILE // 2**20} МБ: раздутый архив не читаю")
        if info.is_dir():
            continue
        folder, _, rest = name.partition("/")
        if (folder, rest) in found:
            raise PackError(f"{path}: два файла с одним именем «{name}»: пересохрани пак в SIQuester")
        found[folder, rest] = info
    return found


def _read_limited(archive, info, limit, path, sink=None):
    """Читает кусками и считает сам: размеру из заголовка архива верить нельзя."""
    chunks, size = [], 0
    try:
        with archive.open(info) as source:
            while chunk := source.read(2**16):
                size += len(chunk)
                if size > limit or (size > RATIO_FROM and size > MAX_RATIO * max(info.compress_size, 1)):
                    raise PackError(f"{path}: «{info.filename}» раздувается при распаковке: раздутый архив не читаю")
                sink.write(chunk) if sink else chunks.append(chunk)
    except (zipfile.BadZipFile, NotImplementedError, EOFError, OSError, RuntimeError) as e:
        raise PackError(f"{path}: «{info.filename}» не распаковывается ({e}): файл повреждён") from None
    return b"".join(chunks)


def _int(element, attr, path, default=None):
    value = element.get(attr, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        raise PackError(f"{path}: у <{etree.QName(element).localname}> вместо числа {attr}={value!r}: "
                        "открой в SIQuester и сохрани заново") from None


def parse_xml(data, path):
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False,
                             remove_comments=True, remove_pis=True)
    try:
        root = etree.fromstring(data, parser)
    except etree.XMLSyntaxError as e:
        raise PackError(f"{path}: content.xml не читается ({e.msg}): файл повреждён") from None
    if root.getroottree().docinfo.internalDTD is not None:
        raise PackError(f"{path}: в content.xml есть DOCTYPE, у паков его не бывает: не открывай этот файл")
    if etree.QName(root).localname != "package":
        raise PackError(f"{path}: в content.xml не пак: проверь файл")
    if root.tag != f"{{{siq.NS}}}package":
        raise PackError(f"{path}: старый формат (версия {root.get('version')}): открой в SIQuester и сохрани заново — "
                        "станет версия 5")
    return root


class _Reader:
    """content.xml → словари карточек. Чего карточка не умеет — в lost, а не молча в никуда."""

    def __init__(self, path):
        self.path, self.lost, self.media = path, [], {}

    def kids(self, element, *tags):
        for child in element if element is not None else ():
            name = etree.QName(child).localname
            if name in tags:
                yield child
            else:
                self.lost.append(f"<{name}> внутри <{etree.QName(element).localname}>")

    def box(self, element, tag, one):
        return [v for v in (siq._clean(c.text or "") for box in element.iterfind(f"{{*}}{tag}")
                            for c in self.kids(box, one)) if v]

    def info(self, element):
        out = {}
        info = element.find("{*}info")
        if info is None:
            return out
        for tag, one in (("authors", "author"), ("sources", "source")):
            values = self.box(info, tag, one)
            if values:
                out[tag] = values
                if any(v.startswith("@") for v in values):
                    self.lost.append(f"{tag}: ссылка на общий список вместо имени")
        for tag, key in (("comments", "comment"), ("showmanComments", "showman")):
            value = siq._clean(info.findtext(f"{{*}}{tag}") or "")
            if value:
                out[key] = value
        if info.find("{*}extension") is not None:
            self.lost.append("<extension> внутри <info>")
        return out

    def items(self, param):
        out = []
        for element in self.kids(param, "item"):
            value = siq._clean(element.text or "")
            kind, placement = element.get("type", "text"), element.get("placement", "screen")
            if not value:
                continue
            if kind not in siq.CONTENT_KINDS or kind == "say":
                self.lost.append(f"кусок вида «{kind}»")
                continue
            if kind in siq.FOLDERS and not siq.is_external(value):
                self.media[kind, value] = None
            if kind == "text" and placement == "replic":
                kind = "say"
            item = {kind: value}
            if placement != {"say": "replic", "audio": "background"}.get(kind, "screen"):
                item["placement"] = placement
            if element.get("duration"):
                item["duration"] = element.get("duration")
            if element.get("waitForFinish", "").lower() == "false":
                item["wait"] = "false"
            out.append(item)
        return out

    @staticmethod
    def short(items):
        """Краткая запись, если она развернётся в точно те же куски."""
        brief = {siq.item_kind(i): i[siq.item_kind(i)] for i in items}
        if len(brief) == len(items) and siq.question_items(brief) == items:
            return brief
        return {"content": items} if items else {}

    def question(self, element):
        q = {"price": _int(element, "price", self.path)}
        if element.get("type"):
            q["type"] = element.get("type")
        for old in ("type", "scenario", "script"):
            if element.find(f"{{*}}{old}") is not None:
                self.lost.append(f"<{old}> внутри <question>")
        secret, tail = {}, {}
        params = element.find("{*}params")
        for param in self.kids(params, "param"):
            name = param.get("name")
            text = siq._clean(param.text or "")
            if name == "question":
                q.update(self.short(self.items(param) if len(param) else [{"text": text}] if text else []))
            elif name == "answer":
                tail["answer_content"] = self.items(param)
            elif name == "theme":
                secret["theme"] = text
            elif name == "price" and param.find("{*}numberSet") is not None:
                numbers = param.find("{*}numberSet")
                low, high, step = (_int(numbers, k, self.path, 0) for k in ("minimum", "maximum", "step"))
                secret["price"] = low if low == high and not step else [low, high, step]
            elif name == "selectionMode":
                secret["to"] = text
            elif name == "answerType":
                tail["answer_type"] = text
            elif name == "answerDeviation":
                tail["deviation"] = text
            elif name == "answerDuration" and text.isdigit():
                tail["duration"] = int(text)
            elif name == "answerOptions":
                tail["options"] = {}
                for option in self.kids(param, "param"):
                    items = self.items(option)
                    plain = len(items) == 1 and set(items[0]) == {"text"}
                    tail["options"][option.get("name")] = items[0]["text"] if plain else items
            else:
                self.lost.append(f"параметр вопроса «{name}»")
        if "options" in tail and tail.get("answer_type") == "select":
            del tail["answer_type"]
        right = self.box(element, "right", "answer")
        if right:
            q["answer"] = right[0]
        if right[1:]:
            q["accept"] = right[1:]
        wrong = self.box(element, "wrong", "answer")
        if wrong:
            q["wrong"] = wrong
        if secret:
            q["secret"] = secret
        q.update({k: v for k, v in tail.items() if v or v == 0})
        q.update(self.info(element))
        return q

    def package(self, root):
        meta = {"name": siq._clean(root.get("name", "")) or "Без названия"}
        for attr, key in (("id",) * 2, ("date",) * 2, ("language",) * 2, ("publisher",) * 2, ("restriction",) * 2,
                          ("contactUri", "contact")):
            if root.get(attr):
                meta[key] = root.get(attr)
        if root.get("difficulty"):
            meta["difficulty"] = _int(root, "difficulty", self.path)
        logo = root.get("logo", "")
        if logo.startswith("@"):
            meta["logo"] = logo[1:]
            self.media["image", logo[1:]] = None
        elif logo:
            meta["logo"] = logo
        tags = self.box(root, "tags", "tag")
        if tags:
            meta["tags"] = tags
        if root.find("{*}global") is not None:
            self.lost.append("<global> — общие списки авторов и источников")
        meta.update(self.info(root))
        rounds = []
        for element in (r for box in root.iterfind("{*}rounds") for r in self.kids(box, "round")):
            data = {"name": siq._clean(element.get("name", "")) or f"Раунд {len(rounds) + 1}"}
            if element.get("type"):
                data["type"] = element.get("type")
            data.update(self.info(element))
            data["themes"] = []
            for theme in (t for box in element.iterfind("{*}themes") for t in self.kids(box, "theme")):
                entry = {"name": siq._clean(theme.get("name", "")) or "Без названия", **self.info(theme)}
                entry["questions"] = [self.question(q) for box in theme.iterfind("{*}questions")
                                      for q in self.kids(box, "question")]
                data["themes"].append(entry)
            rounds.append(data)
        return meta, rounds


class _Dumper(yaml.SafeDumper):
    pass


def _represent(dumper, value):
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|" if "\n" in value else None)


_Dumper.add_representer(str, _represent)


def to_yaml(data):
    return yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=10**6)


def read_siq(path, target):
    """Пишет карточки в новую папку target; возвращает список того, что в карточки не поместилось."""
    path, target = Path(path), Path(target)
    if target.exists():
        raise PackError(f"{target}: папка уже есть: назови новую, чтобы ничего не затереть")
    target.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".read-", dir=target.parent))
    try:
        with _open_zip(path) as archive:
            entries = _entries(archive, path)
            if ("content.xml", "") not in entries:
                raise PackError(f"{path}: внутри нет content.xml: это не пак")
            root = parse_xml(_read_limited(archive, entries["content.xml", ""], MAX_XML, path), path)
            # Схему здесь не требуем: сам SIQuester пишет пустые <params/> и <global/>, которых она не пускает.
            reader = _Reader(path)
            meta, rounds = reader.package(root)
            meta["imported"] = path.name
            if len(rounds) > 99:
                raise PackError(f"{path}: раундов {len(rounds)}, предел 99: это не пак")
            (work / "pack.yaml").write_text(to_yaml(meta), encoding="utf-8")
            for n, data in enumerate(rounds, 1):
                (work / f"r{n:02}.yaml").write_text(to_yaml(data), encoding="utf-8")
            _extract_media(archive, entries, reader, work, path)
        siq.load(work)  # карточки читаются обратно
        work.chmod(0o755)
        work.rename(target)
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
    return sorted(set(reader.lost))


def _extract_media(archive, entries, reader, work, path):
    written, total = {}, 0
    for kind, name in reader.media:
        info = entries.get((siq.FOLDERS[kind], name))
        if info is None:
            reader.lost.append(f"файл {name}: в архиве его нет")
            continue
        if "/" in name or "\\" in name or name.startswith(".") or len(name.encode()) > 240:
            raise PackError(f"{path}: негодное имя файла «{name}»: переименуй в SIQuester и сохрани заново")
        if name.lower() in written:
            raise PackError(f"{path}: файлы с одним именем «{name}»: переименуй один в SIQuester и сохрани заново")
        written[name.lower()] = kind
        (work / "media").mkdir(exist_ok=True)
        out = work / "media" / name
        with out.open("wb") as sink:
            _read_limited(archive, info, MAX_FILE, path, sink)
        total += out.stat().st_size
        if total > MAX_TOTAL:
            raise PackError(f"{path}: распакованный пак больше {MAX_TOTAL // 2**20} МБ: раздутый архив не читаю")


def add_to_index(pack, index):
    rows = siq.load_index(index)
    if any(row["pack"] == pack.meta["name"] for row in rows):
        raise PackError(f"{index}: пак «{pack.meta['name']}» в индексе уже есть: убери его строки, если он изменился")
    new = list(siq.index_rows(pack))
    text = Path(index).read_text(encoding="utf-8")
    Path(index).write_text(text + ("" if text.endswith("\n") else "\n") + siq.rows_to_csv(new, header=False),
                           encoding="utf-8")
    return len(new)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Разобрать .siq на карточки")
    parser.add_argument("source", type=Path, help=".siq или папка готового пака")
    parser.add_argument("target", type=Path, nargs="?", help="новая папка для карточек")
    parser.add_argument("--add-index", action="store_true", help="дописать ответы в индекс")
    parser.add_argument("--index", type=Path, default=siq.INDEX, help="индекс ответов")
    args = parser.parse_args(argv)
    try:
        directory = args.source
        if not args.source.is_dir():
            if not args.target:
                parser.error("назови новую папку для карточек")
            lost = read_siq(args.source, args.target)
            directory = args.target
            for line in lost:
                print(f"не перенесено — {line}")
        elif args.target or not args.add_index:
            parser.error("для готового пака годится только --add-index")
        pack = siq.load(directory)
        rows = list(siq.index_rows(pack))
        if not args.source.is_dir():
            (directory / "index-rows.csv").write_text(siq.rows_to_csv(rows), encoding="utf-8")
            print(f"{directory}: раундов {len(pack.rounds)}, вопросов {sum(1 for _ in pack.questions())}, "
                  f"строк индекса {len(rows)} (index-rows.csv)")
        if args.add_index:
            print(f"{args.index}: дописано {add_to_index(pack, args.index)}")
    except PackError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
