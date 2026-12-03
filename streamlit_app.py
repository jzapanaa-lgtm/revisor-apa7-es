"""Revisiones automáticas basadas en reglas para normas APA 7.ª edición (español).

Son heurísticas: detectan errores frecuentes, pero no reemplazan la revisión
con el manual oficial (https://apastyle.apa.org) ni los requisitos de la institución.
"""
import re
import unicodedata

UP = "A-ZÁÉÍÓÚÑÜ"
LOW = "a-záéíóúñü"
YEAR = r"(?:\d{4}[a-z]?|s\. ?f\.)"

REF_HEADERS = re.compile(
    r"^\s*(referencias|referencias bibliogr[aá]ficas|bibliograf[ií]a|lista de referencias)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def _norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", "", s).strip()


def split_text(text):
    """Separa cuerpo y lista de referencias. Devuelve (cuerpo, referencias|None)."""
    matches = list(REF_HEADERS.finditer(text))
    if not matches:
        return text, None
    m = matches[-1]
    return text[: m.start()], text[m.end():]


def split_references(ref_text):
    """Agrupa las líneas en referencias individuales."""
    start = re.compile(rf"^[{UP}][^()]{{0,250}}?\(\s*{YEAR}(?:, [^)]*)?\)")
    refs = []
    for line in ref_text.splitlines():
        line = line.strip()
        if not line:
            continue
        if start.match(line) or not refs:
            refs.append(line)
        else:
            refs[-1] += " " + line
    return refs


def _issue(level, where, problem, fix, rule):
    return {"nivel": level, "donde": where, "problema": problem, "correccion": fix, "regla": rule}


def _snippet(text, pos, width=60):
    a = max(0, pos - 20)
    return "…" + text[a: pos + width].replace("\n", " ") + "…"


def check_body(body):
    issues = []

    # Citas parentéticas
    for m in re.finditer(r"\(([^()]*)\)", body):
        inner = m.group(1)
        if not re.search(YEAR, inner):
            continue
        for part in inner.split(";"):
            part = part.strip()
            ym = re.search(rf",?\s*({YEAR})(?!\w)", part)
            if not ym:
                continue
            authors = part[: ym.start()].strip()
            if "&" in authors:
                issues.append(_issue(
                    "Error", f"({inner})",
                    "Se usa «&» en la cita.",
                    f"({authors.replace('&', 'y')}, {ym.group(1)})",
                    "En español, las citas parentéticas unen los autores con «y», no con «&»."))
            if re.search(r"\b[A-ZÁÉÍÓÚÑ]\.", authors):
                issues.append(_issue(
                    "Error", f"({inner})",
                    "La cita incluye iniciales de nombre.",
                    "Usa solo los apellidos (salvo que dos autores compartan apellido).",
                    "En el texto se cita el apellido, sin iniciales."))
            if "," in authors and re.search(r"\sy\s", authors) and "et al" not in authors:
                issues.append(_issue(
                    "Error", f"({inner})",
                    "Parece una cita de 3 o más autores con todos los apellidos.",
                    f"({authors.split(',')[0].strip()} et al., {ym.group(1)})",
                    "APA 7: con 3 o más autores se cita el primero + «et al.» desde la primera vez."))
            if re.search(r"[^\s,]\s?\d{4}", part) and not re.search(rf",\s*{YEAR}", part) \
                    and not part.strip().startswith(tuple("0123456789")):
                issues.append(_issue(
                    "Error", f"({inner})", "Falta la coma entre el autor y el año.",
                    "(Apellido, año)", "Formato parentético: (Autor, año)."))

    # Citas narrativas de 3+ autores
    for m in re.finditer(
            rf"[{UP}][{LOW}]+, [{UP}][{LOW}]+(?:, [{UP}][{LOW}]+)* y [{UP}][{LOW}]+ \(\d{{4}}", body):
        first = m.group(0).split(",")[0]
        issues.append(_issue(
            "Error", _snippet(body, m.start()),
            "Cita narrativa con 3 o más autores listados.",
            f"{first} et al. (año)",
            "Con 3 o más autores se usa el primero + «et al.»."))

    # et al.
    for m in re.finditer(r"\bet\.? ?al\.?", body):
        if m.group(0) != "et al.":
            issues.append(_issue(
                "Error", _snippet(body, m.start()),
                f"Forma incorrecta: «{m.group(0)}».",
                "et al.",
                "Se escribe «et al.» (sin punto tras «et», con punto final)."))

    # s. f.
    for m in re.finditer(r"\b(?:s\.f\.|S\.F\.|s/f|n\.d\.|sin fecha)", body):
        issues.append(_issue(
            "Error", _snippet(body, m.start()),
            f"Forma incorrecta de «sin fecha»: «{m.group(0)}».",
            "s. f.",
            "Cuando no hay fecha se escribe «s. f.» (con espacio)."))

    # Página
    for m in re.finditer(r"\b(?:[Pp][aá]g\.?|[Pp][aá]gina|pag\.)\s?\d+", body):
        issues.append(_issue(
            "Error", _snippet(body, m.start()),
            f"Abreviatura de página incorrecta: «{m.group(0)}».",
            "p. 15 (o pp. 15-20)",
            "APA usa «p.» para una página y «pp.» para varias."))
    for m in re.finditer(r"\bp\.\s?\d+\s?[-–]\s?\d+", body):
        issues.append(_issue(
            "Error", _snippet(body, m.start()),
            "Se usa «p.» con un rango de páginas.",
            "pp. 15-20", "Para varias páginas se usa «pp.»."))

    # Ibid, op. cit.
    for m in re.finditer(r"\b(?:ibid|ib[ií]dem|op\. ?cit|loc\. ?cit)\b\.?", body, re.IGNORECASE):
        issues.append(_issue(
            "Error", _snippet(body, m.start()),
            f"Se usa «{m.group(0)}».",
            "Repite la cita (Autor, año).",
            "APA no usa «ibid.» ni «op. cit.»; se repite la cita autor-año."))

    # Citas directas
    qpat = re.compile(r"«([^»]+)»|“([^”]+)”|\"([^\"]+)\"")
    for m in qpat.finditer(body):
        q = next(g for g in m.groups() if g)
        words = len(q.split())
        if words < 4:
            continue
        after = body[m.end(): m.end() + 90]
        before = body[max(0, m.start() - 90): m.start()]
        has_page = re.search(r"\b(pp?\.|párr\.)\s?\d", after) or re.search(r"\b(pp?\.|párr\.)\s?\d", before[-60:])
        if words >= 40:
            issues.append(_issue(
                "Error", _snippet(body, m.start(), 80),
                f"Cita textual de {words} palabras entre comillas.",
                "Preséntala como bloque aparte, sin comillas, con sangría de 1,27 cm; la cita va después del punto final.",
                "Las citas de 40 palabras o más van en bloque."))
        if not has_page:
            issues.append(_issue(
                "Revisar", _snippet(body, m.start(), 80),
                "Cita entre comillas sin número de página visible.",
                "Añade (Autor, año, p. X). Si no hay páginas, usa párr. X o el apartado.",
                "Las citas textuales deben indicar la página (o párrafo)."))

    return issues


def _parse_in_text_citations(body):
    found = set()
    for m in re.finditer(r"\(([^()]*)\)", body):
        inner = m.group(1)
        if not re.search(YEAR, inner):
            continue
        for part in inner.split(";"):
            part = part.strip()
            part = re.sub(r",?\s*(?:como se citó en|citado en).*$", "", part)
            part = re.sub(r"^(?:cf\.|véase|ver|p\. ej\.,|por ejemplo,)\s*", "", part, flags=re.I)
            ym = re.search(rf",?\s*({YEAR})(?!\w)", part)
            if not ym:
                continue
            authors = part[: ym.start()].strip()
            if not authors:
                continue
            first = re.split(r"\s+y\s+|\s+&\s+|\s+et al\.?|,", authors)[0].strip()
            if first:
                found.add((first, ym.group(1).replace(" ", "")))
    S = rf"[{UP}][{LOW}]+(?: (?:de|del|la|los|las) [{UP}][{LOW}]+)*"
    for m in re.finditer(
            rf"({S})(?:(?:, {S})* y {S}| et al\.)?\s\((\d{{4}}[a-z]?|s\. ?f\.)", body):
        found.add((m.group(1), m.group(2).replace(" ", "")))
    return found


def check_references(refs, body):
    issues = []
    ref_keys = []
    for r in refs:
        ym = re.search(rf"\(\s*({YEAR})", r)
        name = re.split(r",|\. \(|\s\(", r)[0].strip()
        ref_keys.append((name, ym.group(1).replace(" ", "") if ym else None, r))

        short = r[:90] + ("…" if len(r) > 90 else "")
        if re.search(r"\bdoi\s*:|dx\.doi\.org|http://doi\.org", r, re.I):
            issues.append(_issue(
                "Error", short, "El DOI no está en formato de URL.",
                "https://doi.org/xxxxx",
                "APA 7: el DOI se escribe como URL completa (en APA 6 era «doi:»)."))
        if re.search(r"recuperad[oa] de|retrieved from|disponible en", r, re.I):
            issues.append(_issue(
                "Error", short, "Se usa «Recuperado de» o «Disponible en».",
                "Escribe solo la URL, sin frase previa.",
                "APA 7 omite «Recuperado de»; solo se usa fecha de consulta en contenido que cambia."))
        if "&" in r.split("(")[0]:
            issues.append(_issue(
                "Error", short, "Se usa «&» entre autores.",
                "Reemplázalo por «y».", "En español se usa «y» en las referencias."))
        if ym is None:
            issues.append(_issue(
                "Error", short, "No se detecta el año entre paréntesis.",
                "Autor. (año). Título…", "Toda referencia lleva el año entre paréntesis tras el autor."))
        if re.search(r"\bp\.\s?\d+\s?[-–]\s?\d+", r):
            issues.append(_issue(
                "Error", short, "Se usa «p.» con un rango de páginas.",
                "pp. 15-20", "Varias páginas: «pp.»."))
        if re.search(r"\b(?:Madrid|Lima|Bogotá|México|Buenos Aires|Santiago|Barcelona|Nueva York|New York|Londres):\s", r):
            issues.append(_issue(
                "Revisar", short, "Parece incluir el lugar de publicación.",
                "Elimina la ciudad; deja solo la editorial.",
                "APA 7 ya no incluye el lugar de publicación."))

    # Orden alfabético
    names = [_norm(k[2]) for k in ref_keys]
    for i in range(1, len(names)):
        if names[i] < names[i - 1]:
            issues.append(_issue(
                "Error", ref_keys[i][2][:90],
                "La referencia no está en orden alfabético.",
                "Ordena la lista por apellido del primer autor.",
                "La lista de referencias se ordena alfabéticamente."))
            break

    # Cruce citas ↔ referencias
    cited = _parse_in_text_citations(body)

    def match(c, rk):
        a, b = _norm(c[0]), _norm(rk[0])
        return rk[1] == c[1] and (b.startswith(a) or a.startswith(b))

    for c in sorted(cited):
        if not any(match(c, rk) for rk in ref_keys):
            issues.append(_issue(
                "Revisar", f"({c[0]}, {c[1]})",
                "Citada en el texto pero no aparece en las referencias.",
                "Agrega su referencia o corrige apellido/año.",
                "Todo lo citado en el texto debe estar en la lista (excepto comunicaciones personales)."))
    for rk in ref_keys:
        if rk[1] and not any(match(c, rk) for c in cited):
            issues.append(_issue(
                "Revisar", rk[2][:90],
                "Está en las referencias pero no se detecta su cita en el texto.",
                "Cítala en el texto o elimínala de la lista.",
                "Toda referencia debe citarse en el texto. (Si es fuente secundaria, solo va la que leíste.)"))
    return issues


def review_text(text):
    body, ref_text = split_text(text)
    issues = check_body(body)
    refs = []
    note = None
    if ref_text is None:
        note = ("No se encontró un título «Referencias» en una línea aparte; "
                "se revisó solo el cuerpo y no se pudo cruzar citas con referencias.")
    else:
        refs = split_references(ref_text)
        issues += check_references(refs, body)
    return {"issues": issues, "n_refs": len(refs), "note": note}


# ---------------------------------------------------------------------------
# Revisión de formato en archivos .docx
# ---------------------------------------------------------------------------

ALLOWED_FONTS = {
    "times new roman": 12, "calibri": 11, "arial": 11, "georgia": 11,
    "lucida sans unicode": 10, "computer modern": 10,
}


def _style_attr(par, getter):
    st = par.style
    while st is not None:
        val = getter(st)
        if val is not None:
            return val
        st = st.base_style
    return None


# ---------------------------------------------------------------------------
# Tablas (archivo .docx)
# ---------------------------------------------------------------------------

LABEL_RE = re.compile(r"^\s*Tabla\s+(\d+)\s*$", re.IGNORECASE)
LABEL_START_RE = re.compile(r"^\s*Tabla\s+(\d+)\b", re.IGNORECASE)
NIL = (None, "nil", "none")


def _iter_blocks(doc):
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield Table(child, doc)


def _all_runs_flag(par, attr):
    """True si todos los fragmentos con texto tienen el formato (negrita/cursiva)."""
    runs = [r for r in par.runs if r.text.strip()]
    if not runs:
        return False
    st_val = _style_attr(par, lambda s: getattr(s.font, attr))
    for r in runs:
        v = getattr(r, attr)
        if v is None:
            v = st_val
        if not v:
            return False
    return True


def _bval(el, name):
    from docx.oxml.ns import qn

    if el is None:
        return None
    b = el.find(qn(f"w:{name}"))
    return b.get(qn("w:val")) if b is not None else None


def _table_has_vertical_lines(table):
    from docx.oxml.ns import qn

    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = tblPr.find(qn("w:tblBorders")) if tblPr is not None else None
    if borders is None and table.style is not None:
        borders = table.style.element.find(".//" + qn("w:tblBorders"))
    if borders is not None:
        for name in ("left", "right", "start", "end", "insideV"):
            if _bval(borders, name) not in NIL:
                return True
    elif table.style is not None and any(k in (table.style.name or "").lower() for k in ("grid", "cuadr")):
        return True
    for tc in tbl.iter(qn("w:tc")):
        tcPr = tc.find(qn("w:tcPr"))
        tcb = tcPr.find(qn("w:tcBorders")) if tcPr is not None else None
        if tcb is not None:
            for name in ("left", "right", "start", "end"):
                if _bval(tcb, name) not in NIL:
                    return True
    return False


def _table_has_inner_horizontal(table):
    from docx.oxml.ns import qn

    tblPr = table._tbl.tblPr
    borders = tblPr.find(qn("w:tblBorders")) if tblPr is not None else None
    if borders is None and table.style is not None:
        borders = table.style.element.find(".//" + qn("w:tblBorders"))
    return borders is not None and _bval(borders, "insideH") not in NIL


def review_tables(doc, add):
    blocks = list(_iter_blocks(doc))
    tables = [(i, b) for i, b in enumerate(blocks) if hasattr(b, "rows")]
    if not tables:
        add("OK", "Tablas", "No se detectaron tablas en el documento.")
        return

    label_pars = set()
    numbers = []
    for k, (i, tbl) in enumerate(tables, 1):
        # párrafos no vacíos justo antes y después
        prev = []
        j = i - 1
        while j >= 0 and len(prev) < 2:
            b = blocks[j]
            if hasattr(b, "rows"):
                break
            if b.text.strip():
                prev.append(b)
            j -= 1
        nxt = None
        j = i + 1
        while j < len(blocks):
            b = blocks[j]
            if not hasattr(b, "rows") and b.text.strip():
                nxt = b
                break
            if hasattr(b, "rows"):
                break
            j += 1

        name = f"Tabla (n.º {k} del documento)"
        label = title = None
        if prev and LABEL_RE.match(prev[0].text):
            label = prev[0]  # rótulo sin título
        elif len(prev) == 2 and LABEL_RE.match(prev[1].text):
            label, title = prev[1], prev[0]
        elif prev and LABEL_START_RE.match(prev[0].text):
            add("Error", name, "El número y el título están en la misma línea. APA 7: «Tabla 1» en negrita en una línea, y el título en cursiva en la línea siguiente.")
            label_pars.add(id(prev[0]._p))
            m = LABEL_START_RE.match(prev[0].text)
            numbers.append(int(m.group(1)))
            label = None
            title = "ya reportado"
        else:
            add("Error", name, "No se encontró el rótulo «Tabla N» justo encima de la tabla. APA 7 pide el número y el título arriba de la tabla.")
            title = "ya reportado"

        if label is not None:
            label_pars.add(id(label._p))
            n = int(LABEL_RE.match(label.text).group(1))
            numbers.append(n)
            name = f"Tabla {n}"
            if _all_runs_flag(label, "bold"):
                add("OK", f"{name}: número", "«Tabla N» en negrita")
            else:
                add("Error", f"{name}: número", "«Tabla N» debe ir en negrita.")
            if title is None:
                add("Error", f"{name}: título", "Falta el título de la tabla en la línea siguiente al número (en cursiva).")
            else:
                if _all_runs_flag(title, "italic"):
                    add("OK", f"{name}: título", "En cursiva y en línea aparte")
                else:
                    add("Error", f"{name}: título", "El título debe ir en cursiva (y en negrita solo el número).")
                if _all_runs_flag(title, "bold"):
                    add("Revisar", f"{name}: título", "El título parece estar en negrita; APA 7 lo pide solo en cursiva.")

        # Líneas
        if _table_has_vertical_lines(tbl):
            add("Error", f"{name}: líneas", "Tiene líneas verticales o cuadrícula completa. APA 7: sin líneas verticales; solo líneas horizontales arriba, bajo los encabezados y al final.")
        else:
            add("OK", f"{name}: líneas", "Sin líneas verticales")
        if _table_has_inner_horizontal(tbl):
            add("Revisar", f"{name}: líneas", "Hay líneas horizontales entre todas las filas. APA 7 usa solo arriba, bajo los encabezados y al final.")

        # Tamaño de fuente dentro de la tabla (8 a 14 pt)
        sizes = set()
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        if r.text.strip() and r.font.size:
                            sizes.add(r.font.size.pt)
        bad = sorted(x for x in sizes if x < 8 or x > 14)
        if bad:
            add("Error", f"{name}: fuente", f"Tamaño(s) {', '.join(str(x) for x in bad)} pt; en tablas APA 7 permite entre 8 y 14 pt.")

        # Nota debajo
        if nxt is not None:
            t = nxt.text.strip()
            if re.match(r"^(nota|notas)\b", t, re.IGNORECASE):
                first = next((r for r in nxt.runs if r.text.strip()), None)
                if not re.match(r"^Nota\.", t):
                    add("Error", f"{name}: nota", "La nota debe empezar con «Nota.» (con punto, no dos puntos).")
                elif first is None or not (first.italic or _style_attr(nxt, lambda s: s.font.italic)):
                    add("Error", f"{name}: nota", "La palabra «Nota.» debe ir en cursiva.")
                else:
                    add("OK", f"{name}: nota", "«Nota.» en cursiva")
            elif re.match(r"^fuente\b", t, re.IGNORECASE):
                add("Revisar", f"{name}: nota", "APA 7 no usa «Fuente:»; la fuente va dentro de la nota: «Nota. Tomado de… / Adaptado de…».")

    # Numeración consecutiva
    if numbers and numbers != list(range(1, len(numbers) + 1)):
        add("Error", "Tablas: numeración", f"La numeración es {numbers}; debe ser consecutiva (1, 2, 3…).")

    # Mención en el texto
    body_text = "\n".join(
        b.text for b in blocks
        if not hasattr(b, "rows") and id(b._p) not in label_pars
    )
    for n in sorted(set(numbers)):
        if not re.search(rf"\bTabla\s+{n}\b", body_text, re.IGNORECASE):
            add("Revisar", f"Tabla {n}: mención", f"No se menciona «Tabla {n}» en el texto. APA 7 pide referirse a cada tabla en el texto.")


def review_docx(path):
    from docx import Document
    from docx.shared import Cm

    doc = Document(path)
    findings = []

    def add(level, item, detail):
        findings.append({"nivel": level, "elemento": item, "detalle": detail})

    sec = doc.sections[0]
    for label, val in (("Superior", sec.top_margin), ("Inferior", sec.bottom_margin),
                       ("Izquierdo", sec.left_margin), ("Derecho", sec.right_margin)):
        cm = val / Cm(1)
        if abs(cm - 2.54) <= 0.15:
            add("OK", f"Margen {label.lower()}", f"{cm:.2f} cm")
        else:
            add("Error", f"Margen {label.lower()}", f"{cm:.2f} cm; APA 7 pide 2,54 cm (1 in) en todos los lados.")

    pars = [p for p in doc.paragraphs if p.text.strip()]
    texts = [p.text for p in pars]
    full = "\n".join(texts)
    _, ref_text = split_text(full)

    # Fuente
    fonts = {}
    for p in pars:
        fname = _style_attr(p, lambda s: s.font.name)
        fsize = _style_attr(p, lambda s: s.font.size)
        for r in p.runs:
            if not r.text.strip():
                continue
            n = r.font.name or fname
            s = r.font.size or fsize
            key = (n.lower() if n else None, round(s.pt, 1) if s else None)
            fonts[key] = fonts.get(key, 0) + len(r.text)
    if fonts:
        (name, size), _n = max(fonts.items(), key=lambda kv: kv[1])
        if name is None:
            add("Revisar", "Fuente", "No se pudo leer (hereda del tema). Verifica a mano: Times New Roman 12, Calibri 11, Arial 11, Georgia 11, etc.")
        elif name in ALLOWED_FONTS:
            if size and abs(size - ALLOWED_FONTS[name]) > 0.1:
                add("Error", "Tamaño de fuente", f"{name.title()} {size} pt; APA 7 sugiere {ALLOWED_FONTS[name]} pt para esa fuente.")
            else:
                add("OK", "Fuente", f"{name.title()} {size or '?'} pt")
        else:
            add("Error", "Fuente", f"{name.title()} no está entre las recomendadas (Times New Roman 12, Calibri 11, Arial 11, Georgia 11, Lucida Sans Unicode 10, Computer Modern 10).")
        if len([k for k in fonts if fonts[k] > 40]) > 2:
            add("Revisar", "Fuentes mezcladas", "Se detectan varias fuentes/tamaños en el texto; APA 7 pide una sola fuente (los títulos y el código pueden variar).")

    # Interlineado y espacio entre párrafos
    ls = []
    sa = []
    for p in pars:
        v = p.paragraph_format.line_spacing or _style_attr(p, lambda s: s.paragraph_format.line_spacing)
        ls.append(v)
        a = p.paragraph_format.space_after
        a = a if a is not None else _style_attr(p, lambda s: s.paragraph_format.space_after)
        sa.append(a)
    known = [v for v in ls if isinstance(v, float)]
    if known:
        doble = sum(1 for v in known if abs(v - 2.0) < 0.05)
        if doble / len(known) >= 0.8:
            add("OK", "Interlineado", "Doble")
        else:
            add("Error", "Interlineado", f"Solo {doble} de {len(known)} párrafos tienen interlineado doble; APA 7 pide doble en todo el documento.")
    else:
        add("Revisar", "Interlineado", "No se pudo leer (hereda del estilo). Verifica a mano que sea doble (2,0).")
    knownsa = [a for a in sa if a is not None]
    if knownsa:
        con_espacio = sum(1 for a in knownsa if a.pt > 0.5)
        if con_espacio > len(knownsa) * 0.3:
            add("Error", "Espacio entre párrafos", "Hay espacio adicional después de los párrafos; APA 7 no lo usa (quita «Espaciado posterior»).")
        else:
            add("OK", "Espacio entre párrafos", "Sin espacio adicional")

    # Sangría de primera línea y sangría francesa
    idx_ref = None
    for i, p in enumerate(pars):
        if REF_HEADERS.match(p.text):
            idx_ref = i
    body_pars = pars[:idx_ref] if idx_ref is not None else pars
    body_long = [p for p in body_pars if len(p.text.split()) > 25 and not p.style.name.lower().startswith(("heading", "título", "title"))]
    if body_long:
        ok = 0
        for p in body_long:
            fi = p.paragraph_format.first_line_indent
            if fi is None:
                fi = _style_attr(p, lambda s: s.paragraph_format.first_line_indent)
            if fi is not None and abs(fi / Cm(1) - 1.27) < 0.15:
                ok += 1
        if ok / len(body_long) >= 0.8:
            add("OK", "Sangría de párrafo", "1,27 cm en la primera línea")
        else:
            add("Error", "Sangría de párrafo", f"Solo {ok} de {len(body_long)} párrafos largos tienen sangría de primera línea de 1,27 cm (0,5 in). Si usas Tab, no se detecta aquí; comprueba a mano.")
    if idx_ref is not None:
        refs = pars[idx_ref + 1:]
        if refs:
            hang = 0
            for p in refs:
                fi = p.paragraph_format.first_line_indent
                li = p.paragraph_format.left_indent
                if fi is not None and li is not None and fi < 0 and abs(abs(fi) / Cm(1) - 1.27) < 0.15:
                    hang += 1
            if hang / len(refs) >= 0.8:
                add("OK", "Sangría francesa", "1,27 cm en las referencias")
            else:
                add("Error", "Sangría francesa", f"Solo {hang} de {len(refs)} referencias tienen sangría francesa de 1,27 cm (Párrafo → Sangría especial → Francesa).")
    else:
        add("Revisar", "Lista de referencias", "No se encontró el título «Referencias» en una línea aparte.")

    # Numeración de páginas
    has_page = False
    for s in doc.sections:
        xml = s.header._element.xml + s.footer._element.xml
        if "PAGE" in xml:
            has_page = True
    add("OK" if has_page else "Error", "Numeración de páginas",
        "Detectada en encabezado/pie" if has_page else "No se detecta. APA 7 pide el número de página arriba a la derecha (encabezado).")

    review_tables(doc, add)

    return {"findings": findings, "text": full}


# ---------------------------------------------------------------------------
# Informe descargable (Word y PDF)
# ---------------------------------------------------------------------------
import io
from datetime import datetime
from xml.sax.saxutils import escape as _xml_escape

LIMITES = [
    "Es una revisión automática basada en reglas: los avisos «Revisar» son sospechas, no errores seguros.",
    "No verifica cursivas en títulos de libros y revistas, niveles de títulos, figuras ni el contenido interno de las tablas.",
    "No comprueba que los datos de una fuente (autor, año, DOI) sean reales o estén completos.",
    "Los requisitos de tu universidad o docente pueden prevalecer sobre APA 7.",
    "Confirma siempre con el manual oficial: https://apastyle.apa.org",
]


def _datos_informe(fuente, tipo, issues, n_refs, note, formato=None, tablas=None):
    formato = formato or []
    tablas = tablas or []
    niveles = [i["nivel"] for i in issues] + [f["nivel"] for f in formato + tablas]
    return {
        "fuente": fuente,
        "tipo": tipo,
        "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "issues": list(issues),
        "n_refs": n_refs,
        "note": note,
        "formato": list(formato),
        "tablas": list(tablas),
        "errores": niveles.count("Error"),
        "revisar": niveles.count("Revisar"),
    }


def informe_word(d):
    """Genera el informe en Word (.docx) y devuelve los bytes."""
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor

    colores = {
        "Error": RGBColor(0xC0, 0x00, 0x00),
        "Revisar": RGBColor(0xB2, 0x6A, 0x00),
        "OK": RGBColor(0x2E, 0x7D, 0x32),
    }
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(2.5)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    doc.add_heading("Informe de revisión APA 7.ª edición", level=0)
    for etiqueta, valor in (("Documento", d["fuente"]), ("Tipo de revisión", d["tipo"]), ("Fecha", d["fecha"])):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.add_run(f"{etiqueta}: ").bold = True
        p.add_run(str(valor))

    doc.add_heading("Resumen", level=1)
    tabla = doc.add_table(rows=1, cols=2)
    tabla.style = "Light Grid Accent 1"
    tabla.rows[0].cells[0].text = "Concepto"
    tabla.rows[0].cells[1].text = "Cantidad"
    for k, v in (("Errores", d["errores"]), ("Para revisar (sospechas)", d["revisar"]),
                 ("Referencias detectadas", d["n_refs"])):
        celdas = tabla.add_row().cells
        celdas[0].text = k
        celdas[1].text = str(v)

    def lista(titulo, items):
        if not items:
            return
        doc.add_heading(titulo, level=1)
        for f in items:
            p = doc.add_paragraph(style="List Bullet")
            r = p.add_run(f"[{f['nivel'].upper()}] ")
            r.bold = True
            r.font.color.rgb = colores[f["nivel"]]
            p.add_run(f"{f['elemento']}: ").bold = True
            p.add_run(f["detalle"])

    lista("Formato del documento", d["formato"])
    lista("Tablas (APA 7)", d["tablas"])

    doc.add_heading("Citas y referencias", level=1)
    if d["note"]:
        doc.add_paragraph().add_run("Nota: " + d["note"]).italic = True
    if not d["issues"]:
        doc.add_paragraph("No se detectaron problemas con las reglas automáticas.")
    for n, i in enumerate(d["issues"], 1):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(f"{n}. [{i['nivel'].upper()}] ")
        r.bold = True
        r.font.color.rgb = colores[i["nivel"]]
        p.add_run(i["problema"]).bold = True
        for etiqueta, clave in (("Dónde", "donde"), ("Cómo corregirlo", "correccion"), ("Regla", "regla")):
            q = doc.add_paragraph()
            q.paragraph_format.left_indent = Cm(0.8)
            q.paragraph_format.space_after = Pt(0)
            q.add_run(f"{etiqueta}: ").bold = True
            q.add_run(i[clave])

    doc.add_heading("Alcance y límites de esta revisión", level=1)
    for texto in LIMITES:
        doc.add_paragraph(texto, style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def informe_pdf(d):
    """Genera el informe en PDF y devuelve los bytes (requiere la librería reportlab)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    def t(s):
        s = str(s).replace("→", "->").replace("≥", ">=")
        return _xml_escape(s.encode("cp1252", "replace").decode("cp1252"))

    hexcol = {"Error": "#C00000", "Revisar": "#B26A00", "OK": "#2E7D32"}
    base = getSampleStyleSheet()
    titulo = ParagraphStyle("titulo", parent=base["Title"], fontSize=20, leading=24, alignment=0, spaceAfter=8)
    h1 = ParagraphStyle("h1", parent=base["Heading2"], fontSize=14, spaceBefore=14, spaceAfter=6)
    cuerpo = ParagraphStyle("cuerpo", parent=base["BodyText"], fontSize=10, leading=14, wordWrap="CJK")
    sangria = ParagraphStyle("sangria", parent=cuerpo, leftIndent=14, spaceAfter=1)
    item = ParagraphStyle("item", parent=cuerpo, leftIndent=12, bulletIndent=0, spaceAfter=3)

    story = [Paragraph(t("Informe de revisión APA 7.ª edición"), titulo)]
    for etiqueta, valor in (("Documento", d["fuente"]), ("Tipo de revisión", d["tipo"]), ("Fecha", d["fecha"])):
        story.append(Paragraph(f"<b>{t(etiqueta)}:</b> {t(valor)}", cuerpo))

    story.append(Paragraph("Resumen", h1))
    tabla = Table(
        [["Concepto", "Cantidad"], ["Errores", str(d["errores"])],
         ["Para revisar (sospechas)", str(d["revisar"])], ["Referencias detectadas", str(d["n_refs"])]],
        colWidths=[9 * cm, 3 * cm], hAlign="LEFT",
    )
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B0B7C3")),
        ("ALIGN", (1, 0), (1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(tabla)

    def lista(nombre, items):
        if not items:
            return
        story.append(Paragraph(t(nombre), h1))
        for f in items:
            story.append(Paragraph(
                f'<font color="{hexcol[f["nivel"]]}"><b>[{t(f["nivel"].upper())}]</b></font> '
                f'<b>{t(f["elemento"])}:</b> {t(f["detalle"])}', item, bulletText="-"))

    lista("Formato del documento", d["formato"])
    lista("Tablas (APA 7)", d["tablas"])

    story.append(Paragraph("Citas y referencias", h1))
    if d["note"]:
        story.append(Paragraph(f"<i>Nota: {t(d['note'])}</i>", cuerpo))
    if not d["issues"]:
        story.append(Paragraph("No se detectaron problemas con las reglas automáticas.", cuerpo))
    for n, i in enumerate(d["issues"], 1):
        bloque = [
            Spacer(1, 6),
            Paragraph(f'<font color="{hexcol[i["nivel"]]}"><b>{n}. [{t(i["nivel"].upper())}]</b></font> '
                      f'<b>{t(i["problema"])}</b>', cuerpo),
            Paragraph(f"<b>Dónde:</b> {t(i['donde'])}", sangria),
            Paragraph(f"<b>Cómo corregirlo:</b> {t(i['correccion'])}", sangria),
            Paragraph(f"<b>Regla:</b> {t(i['regla'])}", sangria),
        ]
        story.append(KeepTogether(bloque))

    story.append(Paragraph(t("Alcance y límites de esta revisión"), h1))
    for texto in LIMITES:
        story.append(Paragraph(t(texto), item, bulletText="-"))

    def pie(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(2.5 * cm, 1.4 * cm, "Revisor APA 7.ª edición - ayuda de estudio; verifica con el manual oficial")
        canvas.drawRightString(A4[0] - 2.5 * cm, 1.4 * cm, f"Página {doc_.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=2.5 * cm, rightMargin=2.5 * cm, topMargin=2.2 * cm, bottomMargin=2.2 * cm,
        title="Informe de revisión APA 7", author="Revisor APA 7",
    ).build(story, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Aplicación Streamlit
# ---------------------------------------------------------------------------
import tempfile

import streamlit as st

st.set_page_config(page_title="Revisor APA 7.ª edición", page_icon="📚", layout="wide")

st.title("📚 Revisor APA 7.ª edición")
st.caption(
    "Pega tu texto o sube tu archivo Word (.docx) y revisa citas, referencias, formato y tablas; "
    "después descarga el informe en Word o PDF. Es una ayuda de estudio basada en reglas: "
    "confirma siempre con el manual oficial (apastyle.apa.org) y con las normas de tu institución."
)

ICONOS = {"OK": "✅", "Error": "🔴", "Revisar": "🟡"}

tab_texto, tab_docx, tab_ayuda = st.tabs(["📝 Pegar texto", "📄 Subir archivo Word", "ℹ️ Qué revisa"])


def mostrar_resumen(info):
    c1, c2, c3 = st.columns(3)
    c1.metric("Errores", info["errores"])
    c2.metric("Para revisar", info["revisar"])
    c3.metric("Referencias detectadas", info["n_refs"])


def mostrar_issues(info):
    if info.get("note"):
        st.info(info["note"])
    issues = info["issues"]
    if not issues:
        st.success("No se detectaron problemas en citas y referencias con las reglas automáticas. "
                   "Aun así, revisa a mano lo que el programa no puede ver.")
        return
    for n, i in enumerate(issues, 1):
        with st.expander(f"{ICONOS[i['nivel']]} {n}. {i['problema']}"):
            st.markdown(f"**Dónde:** `{i['donde']}`")
            st.markdown(f"**Cómo corregirlo:** {i['correccion']}")
            st.markdown(f"**Regla:** {i['regla']}")


def mostrar_hallazgos(titulo, items):
    if not items:
        return
    st.subheader(titulo)
    for f in items:
        st.markdown(f"{ICONOS[f['nivel']]} **{f['elemento']}:** {f['detalle']}")


def botones_informe(info, clave):
    st.subheader("📥 Descargar informe")
    sello = datetime.now().strftime("%Y%m%d-%H%M")
    c1, c2 = st.columns(2)
    try:
        c1.download_button(
            "Descargar informe en Word (.docx)",
            data=informe_word(info),
            file_name=f"informe-apa7-{sello}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key=f"word_{clave}",
        )
    except Exception:
        c1.warning("No se pudo generar el informe en Word.")
    try:
        c2.download_button(
            "Descargar informe en PDF",
            data=informe_pdf(info),
            file_name=f"informe-apa7-{sello}.pdf",
            mime="application/pdf",
            key=f"pdf_{clave}",
        )
    except ImportError:
        c2.info("El PDF no está disponible: agrega «reportlab» al archivo requirements.txt.")
    except Exception:
        c2.warning("No se pudo generar el informe en PDF.")


with tab_texto:
    st.markdown(
        "Pega tu texto **con la lista de referencias al final**, bajo un título «Referencias» "
        "en una línea aparte. Al pegar texto se pierde el formato visual (márgenes, fuente, "
        "interlineado) ni las tablas; para eso usa la pestaña de archivo Word."
    )
    texto = st.text_area("Tu texto", height=350, placeholder="Pega aquí tu texto…")
    if st.button("Revisar texto", type="primary"):
        if len(texto.strip()) < 30:
            st.warning("Pega un texto más largo para revisar.")
        else:
            res = review_text(texto)
            st.session_state["r_texto"] = _datos_informe(
                "Texto pegado", "Texto pegado", res["issues"], res["n_refs"], res["note"])
    info = st.session_state.get("r_texto")
    if info:
        st.divider()
        st.caption("Resultados de la última revisión del texto pegado.")
        mostrar_resumen(info)
        mostrar_issues(info)
        botones_informe(info, "texto")

with tab_docx:
    st.markdown(
        "Sube tu documento en formato **.docx**. Se revisan márgenes, fuente, interlineado, "
        "sangrías, numeración de páginas, **tablas** (número, título, líneas, notas) y también "
        "las citas y referencias del texto."
    )
    archivo = st.file_uploader("Archivo Word", type=["docx"])
    if archivo is not None and st.button("Revisar archivo", type="primary"):
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=True) as tmp:
            tmp.write(archivo.getbuffer())
            tmp.flush()
            try:
                res = review_docx(tmp.name)
            except Exception:
                st.error("No se pudo leer el archivo. Verifica que sea un .docx válido.")
                st.stop()
        rt = review_text(res["text"])
        formato = [f for f in res["findings"] if not f["elemento"].startswith("Tabla")]
        tablas = [f for f in res["findings"] if f["elemento"].startswith("Tabla")]
        st.session_state["r_docx"] = _datos_informe(
            archivo.name, "Archivo Word (.docx)", rt["issues"], rt["n_refs"], rt["note"], formato, tablas)
    info = st.session_state.get("r_docx")
    if info:
        st.divider()
        st.caption(f"Resultados de la última revisión: **{info['fuente']}**")
        mostrar_resumen(info)
        mostrar_hallazgos("Formato del documento", info["formato"])
        mostrar_hallazgos("Tablas (APA 7)", info["tablas"])
        st.subheader("Citas y referencias")
        mostrar_issues(info)
        botones_informe(info, "docx")

with tab_ayuda:
    st.markdown(
        """
**Citas y referencias (texto)**
- «&» en lugar de «y», iniciales en citas, 3 o más autores sin *et al.*
- Formas incorrectas de *et al.*, *s. f.*, *p.* / *pp.*, y uso de *ibid.* u *op. cit.*
- Citas textuales sin página y citas de 40 palabras o más que deben ir en bloque
- DOI sin formato de URL, «Recuperado de», lugar de publicación
- Orden alfabético y correspondencia entre citas y lista de referencias

**Formato (archivo Word)**
- Márgenes de 2,54 cm, fuente y tamaño permitidos, interlineado doble
- Sin espacio extra entre párrafos, sangría de 1,27 cm, sangría francesa en referencias
- Numeración de páginas en el encabezado

**Tablas (archivo Word)**
- «Tabla N» en negrita, y título en cursiva en la línea siguiente, ambos encima de la tabla
- Sin líneas verticales ni cuadrícula; líneas horizontales solo arriba, bajo los encabezados y al final
- «Nota.» en cursiva debajo de la tabla (sin «Fuente:»), numeración consecutiva y mención en el texto
- Tamaño de fuente dentro de la tabla entre 8 y 14 pt

**Informe descargable**
- Después de revisar, descarga un informe en Word (.docx) o PDF con los errores numerados,
  cómo corregirlos y la regla aplicada, para guardarlo o entregarlo

**Lo que NO puede verificar**
- Cursivas en títulos de libros y revistas, niveles de títulos, figuras y el contenido interno de las tablas (alineación de columnas, decimales)
- Si los datos de tu referencia (autor, año, DOI) son reales o están completos
- Requisitos propios de tu universidad o docente, que pueden prevalecer

Los resultados marcados 🟡 son sospechas, no errores seguros: verifícalos.
"""
    )

st.divider()
st.caption("Proyecto independiente, sin afiliación con la American Psychological Association.")
