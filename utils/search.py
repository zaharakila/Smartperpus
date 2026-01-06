import itertools
import re
from db import query

# Kamus sinonim sederhana untuk "elicitation"
SYNONYMS = {
    "komputer": ["komputasi", "pc", "laptop"],
    "algoritma": ["metode", "prosedur"],
    "python": ["py", "flask"],
    "jaringan": ["network", "jejaring"],
    "basis": ["database", "data", "db"],
    "perpustakaan": ["library", "pustaka"],
    "manajemen": ["management", "mengelola", "pengelolaan"],
    "desain": ["perancangan", "rancang"],
}

def normalize(q: str):
    q = q.lower().strip()
    q = re.sub(r"[^a-z0-9\s\-]", " ", q)
    q = re.sub(r"\s+", " ", q)
    return q

def expand_terms(terms):
    expanded = []
    for t in terms:
        syns = SYNONYMS.get(t, [])
        expanded.append([t] + syns)
    return expanded

def build_like_clause(tokens):
    like_parts = []
    params = []
    for t in tokens:
        like_parts.append("(b.title LIKE %s OR b.author LIKE %s OR b.category LIKE %s OR b.description LIKE %s)")
        frag = f"%{t}%"
        params += [frag, frag, frag, frag]
    where = " AND ".join(like_parts) if like_parts else "1"
    return where, params

def score_row(row, tokens):
    text = " ".join([
        row.get("title",""), row.get("author",""),
        row.get("category",""), row.get("description","")
    ]).lower()
    score = 0
    for t in tokens:
        if t in text:
            score += 3
        if re.search(rf"\b{re.escape(t)}\b", text):
            score += 2
    # bonus popularitas stok
    score += max(0, int(row.get("stock_available",0))) * 0.05
    return score

def elicitation_search(raw_query, limit=30):
    q = normalize(raw_query)
    base_tokens = q.split()
    baskets = expand_terms(base_tokens)
    # kombinasi kandidat kueri (maks 3 agar efisien)
    combos = list(itertools.product(*baskets))[:3]

    seen_ids = set()
    results = []
    for combo in combos:
        where, params = build_like_clause(combo)
        rows = query(f"""
            SELECT b.* FROM books b
            WHERE {where} AND b.is_deleted=0
            ORDER BY b.created_at DESC
            LIMIT 100
        """, params)
        for r in rows:
            if r['id'] in seen_ids: 
                continue
            r['_score'] = score_row(r, combo)
            seen_ids.add(r['id'])
            results.append(r)

    # jika kosong, fallback: gunakan LIKE longgar per token
    if not results and base_tokens:
        where, params = build_like_clause(base_tokens[:1])
        rows = query(f"SELECT b.* FROM books b WHERE {where} AND b.is_deleted=0 LIMIT 50", params)
        for r in rows:
            r['_score'] = 1.0
        results.extend(rows)

    # urutkan by skor
    results.sort(key=lambda x: x.get('_score', 0), reverse=True)
    return results[:limit]

def did_you_mean(raw_query):
    # saran term dari kamus jika user pakai term yang memiliki sinonim populer
    tokens = normalize(raw_query).split()
    suggestions = []
    for t in tokens:
        if t in SYNONYMS:
            suggestions.extend(SYNONYMS[t][:1])
    return " ".join(suggestions) if suggestions else ""
