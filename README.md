# rag-mcp

Serveur **MCP** (Model Context Protocol) qui permet à Claude d'interroger mes cours en PDF par **recherche sémantique** (RAG).

## Stack

- Python 3.12 · [uv](https://docs.astral.sh/uv/)
- MCP Python SDK v2 (`MCPServer`)
- ChromaDB (base vectorielle locale)
- sentence-transformers, modèle multilingue `paraphrase-multilingual-MiniLM-L12-v2` (bon en français, tourne sur CPU)
- pypdf (extraction de texte)

## Tools exposés

| Tool | Rôle |
|---|---|
| `index_courses(force=False)` | Indexe les PDF (incrémental : seuls les fichiers modifiés sont retraités) |
| `search_courses(query, course=None, k=5)` | Recherche sémantique, filtrable par cours, avec source + page |
| `list_courses()` | Liste les cours indexés |

## Organisation des cours

Un sous-dossier par matière :

```
H:\School\IA\
├── Algo\cours1.pdf
└── Reseaux\td2.pdf
```

Marche avec n'importe quel dossier, y compris un dossier synchronisé (Google Drive, OneDrive).

## Installation

```bash
git clone https://github.com/Jouueur/rag-mcp && cd rag-mcp
uv sync
```

## Brancher sur Claude

Claude Code :

```bash
claude mcp add rag-cours -e COURSES_DIR="H:\School\IA" -- uv --directory H:\Projet\rag-mcp run server.py
```

Claude Desktop (`claude_desktop_config.json`) :

```json
{
  "mcpServers": {
    "rag-cours": {
      "command": "uv",
      "args": ["--directory", "H:\\Projet\\rag-mcp", "run", "server.py"],
      "env": { "COURSES_DIR": "H:\\School\\IA" }
    }
  }
}
```

Puis demander à Claude : *« Indexe mes cours »*, puis *« Explique-moi le three-way handshake d'après mon cours de réseaux »*.

## Configuration

| Variable | Défaut |
|---|---|
| `COURSES_DIR` | `H:\School\IA` |
| `RAG_DB_DIR` | `./.chroma` |
