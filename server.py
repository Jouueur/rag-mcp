"""RAG MCP : recherche sémantique dans des PDF de cours rangés par dossier.

Arborescence attendue :
    COURSES_DIR/
        Algo/cours1.pdf
        Reseaux/td2.pdf
        ...
Chaque sous-dossier = un cours.
"""
import hashlib
import os
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from mcp.server.mcpserver import MCPServer
from pypdf import PdfReader

COURSES_DIR = Path(os.environ.get("COURSES_DIR", r"H:\School\IA"))
DB_DIR = Path(os.environ.get("RAG_DB_DIR", Path(__file__).parent / ".chroma"))
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
EMBED_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"  # multilingue, bon en français

mcp = MCPServer("rag-cours")
_client = chromadb.PersistentClient(path=str(DB_DIR))
_col = _client.get_or_create_collection(
    f"cours-{EMBED_MODEL}",  # une collection par modèle : changer de modèle repart d'une base propre
    embedding_function=SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL),
    metadata={"hnsw:space": "cosine"},
)


def _chunks(text: str):
    text = " ".join(text.split())
    step = CHUNK_SIZE - CHUNK_OVERLAP
    for i in range(0, max(len(text), 1), step):
        chunk = text[i : i + CHUNK_SIZE]
        if chunk.strip():
            yield chunk


def _course_of(pdf: Path) -> str:
    rel = pdf.relative_to(COURSES_DIR)
    return rel.parts[0] if len(rel.parts) > 1 else "General"


@mcp.tool()
def index_courses(force: bool = False) -> str:
    """(Ré)indexe les PDF du dossier de cours. Ne retraite que les fichiers modifiés, sauf si force=True."""
    if not COURSES_DIR.exists():
        return f"Dossier introuvable : {COURSES_DIR}"
    pdfs = sorted(  # ignore les dossiers cachés (.venv, .git...)
        p for p in COURSES_DIR.rglob("*.pdf") if not any(x.startswith(".") for x in p.relative_to(COURSES_DIR).parts)
    )
    added, skipped, errors = 0, 0, []
    for pdf in pdfs:
        stat = pdf.stat()
        fingerprint = f"{stat.st_size}-{int(stat.st_mtime)}"
        source = str(pdf.relative_to(COURSES_DIR))
        existing = _col.get(where={"source": source}, limit=1, include=["metadatas"])
        if existing["ids"] and not force and existing["metadatas"][0].get("fp") == fingerprint:
            skipped += 1
            continue
        _col.delete(where={"source": source})
        try:
            reader = PdfReader(pdf)
        except Exception as e:  # PDF corrompu / chiffré
            errors.append(f"{source}: {e}")
            continue
        ids, docs, metas = [], [], []
        for page_no, page in enumerate(reader.pages, start=1):
            for j, chunk in enumerate(_chunks(page.extract_text() or "")):
                ids.append(hashlib.md5(f"{source}:{page_no}:{j}".encode()).hexdigest())
                docs.append(chunk)
                metas.append({"source": source, "course": _course_of(pdf), "page": page_no, "fp": fingerprint})
        if ids:
            _col.add(ids=ids, documents=docs, metadatas=metas)
            added += 1
    msg = f"{added} PDF indexés, {skipped} inchangés, {_col.count()} passages en base."
    if errors:
        msg += "\nErreurs :\n" + "\n".join(errors)
    return msg


@mcp.tool()
def search_courses(query: str, course: str | None = None, k: int = 5) -> str:
    """Recherche sémantique dans les cours. `course` = nom du sous-dossier pour filtrer (optionnel)."""
    if _col.count() == 0:
        return "Base vide : lance d'abord index_courses."
    res = _col.query(
        query_texts=[query],
        n_results=k,
        where={"course": course} if course else None,
    )
    if not res["ids"][0]:
        return "Aucun résultat."
    out = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        out.append(f"[{meta['source']} p.{meta['page']} | score {1 - dist:.2f}]\n{doc}")
    return "\n\n---\n\n".join(out)


@mcp.tool()
def list_courses() -> str:
    """Liste les cours indexés avec leur nombre de documents."""
    metas = _col.get(include=["metadatas"])["metadatas"]
    if not metas:
        return "Base vide : lance d'abord index_courses."
    courses: dict[str, set] = {}
    for m in metas:
        courses.setdefault(m["course"], set()).add(m["source"])
    return "\n".join(f"- {c} : {len(s)} PDF" for c, s in sorted(courses.items()))


if __name__ == "__main__":
    mcp.run()
