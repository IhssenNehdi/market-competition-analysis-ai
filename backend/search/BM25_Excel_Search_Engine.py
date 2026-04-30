from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import re
import pandas as pd


# ----------------------------
# Text normalization + tokenization
# ----------------------------
_STOPWORDS_DE = {
    "und", "oder", "der", "die", "das", "ein", "eine", "je",
    "pk", "st", "stk", "kg", "g", "ml", "l"
}

def _normalize_text(s: Any) -> str:
    if s is None:
        return ""
    try:
        if pd.isna(s):
            return ""
    except Exception:
        pass

    s = str(s).strip().lower()
    s = s.replace("ß", "ss")
    s = re.sub(r"[^0-9a-zäöü]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def _tokenize(s: str) -> List[str]:
    toks = s.split()
    toks = [t for t in toks if t not in _STOPWORDS_DE and len(t) > 1]
    return toks


# ----------------------------
# BM25 backend
# ----------------------------
def _try_import_bm25():
    try:
        from rank_bm25 import BM25Okapi  
        return BM25Okapi
    except Exception:
        return None


def _bm25_search(
    query: str,
    tokenized_corpus: Sequence[Sequence[str]],
    top_n: int,
) -> List[Tuple[int, float]]:
    BM25Okapi = _try_import_bm25()
    if BM25Okapi is None:
        raise RuntimeError("rank_bm25 not available. pip install rank-bm25")

    bm25 = BM25Okapi(tokenized_corpus)
    q_tokens = _tokenize(query)
    scores = bm25.get_scores(q_tokens)  

    idxs = sorted(range(len(scores)), key=lambda i: float(scores[i]), reverse=True)[:top_n]
    return [(i, float(scores[i])) for i in idxs]


# ----------------------------
# Main tool-like class
# ----------------------------
@dataclass
class ExcelBM25Searcher:
    """
    Loads an Excel sheet into a DataFrame and builds a BM25 index
    for keyword-ish matching (great for product catalogs).
    """
    excel_path: str
    sheet_name: Union[str, int, None] = 0
    text_columns: Optional[List[str]] = None
    include_columns: Optional[List[str]] = None
    engine: str = "openpyxl"

    _df: Optional[pd.DataFrame] = None
    _choices: Optional[List[str]] = None               
    _tokenized_corpus: Optional[List[List[str]]] = None  

    def load(self) -> None:
        df = pd.read_excel(self.excel_path, sheet_name=self.sheet_name, engine=self.engine)

        if self.text_columns is None:
            self.text_columns = [df.columns[0]]

        missing = [c for c in self.text_columns if c not in df.columns]
        if missing:
            raise ValueError(f"text_columns not found in Excel: {missing}. Available: {list(df.columns)}")

        joined: List[str] = []
        tokenized: List[List[str]] = []

        for _, row in df.iterrows():
            parts = [_normalize_text(row.get(col, "")) for col in self.text_columns]
            text = " ".join([p for p in parts if p]).strip()
            joined.append(text)
            tokenized.append(_tokenize(text))

        self._df = df
        self._choices = joined
        self._tokenized_corpus = tokenized

    @property
    def df(self) -> pd.DataFrame:
        if self._df is None:
            self.load()
        assert self._df is not None
        return self._df

    @property
    def choices(self) -> List[str]:
        if self._choices is None:
            self.load()
        assert self._choices is not None
        return self._choices

    @property
    def tokenized_corpus(self) -> List[List[str]]:
        if self._tokenized_corpus is None:
            self.load()
        assert self._tokenized_corpus is not None
        return self._tokenized_corpus

    def search(
        self,
        query: str,
        top_n: int = 10,
        min_score: float = 0.0,   
        backend: str = "bm25",
    ) -> Dict[str, Any]:
        if not query or not str(query).strip():
            return {
                "query": query,
                "backend": None,
                "top_n": top_n,
                "min_score": min_score,
                "matches": [],
                "error": "Empty query",
            }

        q = _normalize_text(query)

        if backend != "bm25":
            raise ValueError("backend must be 'bm25'")

        scored = _bm25_search(q, self.tokenized_corpus, top_n=top_n)

        df = self.df
        choices = self.choices
        matches: List[Dict[str, Any]] = []

        rank = 0
        for row_idx, score in scored:
            if score < min_score:
                continue
            rank += 1

            row_series = df.iloc[row_idx]
            if self.include_columns:
                payload = {c: row_series.get(c) for c in self.include_columns if c in df.columns}
            else:
                payload = row_series.to_dict()

            matches.append(
                {
                    "rank": rank,
                    "score": round(float(score), 6),
                    "row_index": int(row_idx),
                    "match_text": choices[row_idx],
                    "row": payload,
                }
            )

        return {
            "query": query,
            "backend": "bm25",
            "top_n": top_n,
            "min_score": min_score,
            "matches": matches,
        }


# ----------------------------
# Convenience function (tool-friendly)
# ----------------------------
def bm25_lookup_in_excel(
    excel_path: str,
    query: str,
    sheet_name: Union[str, int, None] = 0,
    text_columns: Optional[List[str]] = None,
    include_columns: Optional[List[str]] = None,
    top_n: int = 10,
    min_score: float = 0.0,
) -> Dict[str, Any]:
    searcher = ExcelBM25Searcher(
        excel_path=excel_path,
        sheet_name=sheet_name,
        text_columns=text_columns,
        include_columns=include_columns,
    )
    return searcher.search(query=query, top_n=top_n, min_score=min_score, backend="bm25")


if __name__ == "__main__":
    result = bm25_lookup_in_excel(
        sheet_name=0,
        text_columns=["Zusatztext", "Artikeltext"], 
        include_columns=["Zusatztext", "Artikeltext", "Mengentext", "A-VK"],
        query="MESMER Heiße Himbeere",
        top_n=10,
        min_score=0.0,
    )
    from pprint import pprint
    pprint(result)
