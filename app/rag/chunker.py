"""Python kaynak kodunu fonksiyon / metot / sınıf parçalarına böler (tree-sitter).

Neden tree-sitter: PR'daki kod yarım ya da sözdizimi hatalı olabilir. Python'un `ast` modülü ilk hatada
durur; tree-sitter hatalı yeri işaretleyip dosyanın geri kalanını yine ayrıştırır.

Her parça için çağırdığı isimler de çıkarılır (`calls`). Getirme aşamasında "diff'te çağrılan fonksiyonun
tanımı" ve "değişen fonksiyonu çağıran yerler" bu alan üzerinden bulunur.
"""

from dataclasses import dataclass, field

import tree_sitter_python
from tree_sitter import Language, Node, Parser

_PARSER = Parser(Language(tree_sitter_python.language()))

# Modül seviyesindeki kod (import'lar, sabitler) en fazla bu kadar satırla tek parça olur
MODULE_CHUNK_MAX_LINES = 40


@dataclass
class Chunk:
    file: str            # repo içindeki yol, ör. "shop/users.py"
    name: str            # tam ad: "get_user", "UserService.get_user", "UserService", "<module>"
    kind: str            # function | method | class | module
    start_line: int      # 1'den başlar, dahil
    end_line: int        # dahil
    code: str
    calls: list[str] = field(default_factory=list)  # çağırdığı isimler (son parça: db.raw → "raw")

    @property
    def short_name(self) -> str:
        return self.name.rsplit(".", 1)[-1]

    @property
    def key(self) -> str:
        return f"{self.file}:{self.name}"


def _text(node: Node) -> str:
    return node.text.decode("utf-8", errors="replace")


def _calls_in(node: Node) -> list[str]:
    """Bir düğümün içindeki bütün çağrıların adları; `a.b.c()` için "c", `f()` için "f".
    Sınıf tabanları ve dekoratörler de "çağrı" sayılır: `@require_admin` → "require_admin"."""
    names: list[str] = []
    stack = [node]
    while stack:
        n = stack.pop()
        target = None
        if n.type == "call":
            target = n.child_by_field_name("function")
        elif n.type == "decorator":
            target = next((c for c in n.named_children), None)
            if target is not None and target.type == "call":
                target = target.child_by_field_name("function")
        if target is not None:
            if target.type == "identifier":
                names.append(_text(target))
            elif target.type == "attribute":
                attr = target.child_by_field_name("attribute")
                if attr is not None:
                    names.append(_text(attr))
        stack.extend(n.children)
    # sırayı koru, tekrarları at
    return list(dict.fromkeys(names))


def _unwrap(node: Node) -> tuple[Node, Node]:
    """decorated_definition → (dekoratörlerle birlikte tüm düğüm, içteki tanım)."""
    if node.type == "decorated_definition":
        inner = node.child_by_field_name("definition")
        return node, inner
    return node, node


def _name_of(defn: Node) -> str:
    n = defn.child_by_field_name("name")
    return _text(n) if n is not None else "<anonymous>"


def _make(file: str, name: str, kind: str, outer: Node, lines: list[str]) -> Chunk:
    start, end = outer.start_point[0], outer.end_point[0]
    return Chunk(
        file=file,
        name=name,
        kind=kind,
        start_line=start + 1,
        end_line=end + 1,
        code="\n".join(lines[start : end + 1]),
        calls=_calls_in(outer),
    )


def chunk_source(file: str, source: str) -> list[Chunk]:
    """Bir Python dosyasını parçalara böler. Sözdizimi hatası olsa da elden geldiğince parçalar."""
    tree = _PARSER.parse(source.encode("utf-8"))
    lines = source.splitlines()
    chunks: list[Chunk] = []
    module_lines: list[int] = []  # hiçbir tanıma ait olmayan üst seviye satırlar

    # Sözdizimi hatasında tree-sitter hatalı bölgeyi ERROR düğümüne sarar; içindeki tanımları da arıyoruz
    tops: list[Node] = []
    pending = list(tree.root_node.children)
    while pending:
        n = pending.pop(0)
        if n.type == "ERROR":
            pending[0:0] = list(n.children)
        else:
            tops.append(n)

    for top in tops:
        outer, defn = _unwrap(top)
        if defn is None:
            continue
        if defn.type == "function_definition":
            chunks.append(_make(file, _name_of(defn), "function", outer, lines))
        elif defn.type == "class_definition":
            cls = _name_of(defn)
            body = defn.child_by_field_name("body")
            methods = []
            if body is not None:
                for member in body.children:
                    m_outer, m_defn = _unwrap(member)
                    if m_defn is not None and m_defn.type == "function_definition":
                        methods.append(m_outer)
                        chunks.append(_make(file, f"{cls}.{_name_of(m_defn)}", "method", m_outer, lines))
            # Sınıf parçası: başlık, docstring, sınıf değişkenleri ve metotların sadece imzaları.
            # Metot gövdeleri ayrı parçalarda olduğu için tekrar edilmez.
            start, end = outer.start_point[0], outer.end_point[0]
            method_rows = {r for m in methods for r in range(m.start_point[0], m.end_point[0] + 1)}
            sig_rows = {m.start_point[0] for m in methods}
            for m in methods:  # dekoratörlü metotta imza satırı def satırıdır
                _, inner = _unwrap(m)
                sig_rows.add(inner.start_point[0])
            kept = [lines[r] for r in range(start, end + 1) if r not in method_rows or r in sig_rows]
            # Sınıfın kendi "çağrıları": taban sınıflar ve sınıf dekoratörleri (metot çağrıları metot parçalarında)
            bases = defn.child_by_field_name("superclasses")
            class_calls = [_text(b) for b in bases.named_children if b.type == "identifier"] if bases else []
            if outer is not defn:
                class_calls += _calls_in(outer.child(0))
            chunks.append(
                Chunk(
                    file=file,
                    name=cls,
                    kind="class",
                    start_line=start + 1,
                    end_line=end + 1,
                    code="\n".join(kept),
                    calls=list(dict.fromkeys(class_calls)),
                )
            )
        else:
            module_lines.extend(range(top.start_point[0], top.end_point[0] + 1))

    if module_lines:
        rows = sorted(set(module_lines))[:MODULE_CHUNK_MAX_LINES]
        chunks.append(
            Chunk(
                file=file,
                name="<module>",
                kind="module",
                start_line=rows[0] + 1,
                end_line=rows[-1] + 1,
                code="\n".join(lines[r] for r in rows),
                calls=[],
            )
        )
    return chunks


def chunks_overlapping(chunks: list[Chunk], line_numbers: set[int]) -> list[Chunk]:
    """Verilen satırlardan en az birini içeren parçalar (sınıf parçaları hariç: onları metotlar temsil eder)."""
    return [
        c for c in chunks
        if c.kind != "class" and any(c.start_line <= n <= c.end_line for n in line_numbers)
    ]
