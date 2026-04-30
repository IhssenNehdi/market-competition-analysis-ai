from __future__ import annotations

import ast
from typing import Any, Dict, List, Optional

from backend.search.Excel_Search_Tool import fuzzy_lookup_in_excel
from backend.search.BM25_Excel_Search_Engine import bm25_lookup_in_excel
from backend.agents import Image_Analyzer, Filter_Agent, Comparer_Agent


def _to_text(x: Any) -> str:
    return x.content if hasattr(x, "content") else str(x)


def info_pipeline(image_path: str, excel_path: Optional[str] = None):
    logs: List[str] = []

    xls = excel_path or "data.xlsx"

    print("====== text extraction started =======")
    flyers_extractions_raw = Image_Analyzer(image_path)
    flyers_extractions_text = _to_text(flyers_extractions_raw)

    print("extracted json for products : \n\n")
    print(flyers_extractions_text)
    print("\n\n")
    print("====== text extraction finished =======")


    logs.append("=== flyer output ===")
    logs.append(flyers_extractions_text)

    if isinstance(flyers_extractions_raw, dict):
        data = flyers_extractions_raw
    else:
        data = ast.literal_eval(flyers_extractions_text)

    phrases = [
        " ".join(x for x in [p.get("title"), p.get("variant")] if x).strip()
        for p in data.get("products", [])
    ]
    logs.append("=== phrases ===")
    logs.append(str(phrases))

    print("====== fuzzy search started =======")

    all_fuzzy_results = []
    i = 0
    for phrase in phrases:
        i+=1
        fuzzy_search_results = bm25_lookup_in_excel(
            excel_path=xls,
            sheet_name=0,
            text_columns=["Zusatztext","Artikeltext"],
            include_columns=[
                "Artikeltext","Zusatztext","Mengentext","A-VK","UVP","Grundpreis",
                "Preisvorteil","Rabatt-Vergünstigung(en)","Rabatt-Grundpreis","Rabatt-Preisvorteil"
            ],
            query=phrase,
            top_n=10,
            min_score=0.0,
        )
        logs.append(f"=== fuzzy search results : {phrase} ===")
        logs.append(str(fuzzy_search_results))
        all_fuzzy_results.append(fuzzy_search_results)

        print("====== fuzzy search finished =======")

        print(f" fuzzy search product number : {i} : \n\n")
        print(fuzzy_search_results)
        print("\n\n")

    print("====== filtering fuzzy search started =======")

    print(" all fuzzy results to be filtered : \n\n")
    print(all_fuzzy_results)
    print("\n\n")

    filtered_raw = Filter_Agent(flyers_extractions_raw, all_fuzzy_results)
    filtered_text = _to_text(filtered_raw)
    logs.append("=== filtered output ===")
    logs.append(filtered_text)

    print(" filtered fuzzy search : \n\n")
    print(filtered_text)
    print("\n\n")

    print("====== filtering fuzzy search finished =======")

    print("====== comparing with fuzzy search started =======")


    compare_raw = Comparer_Agent(flyers_extractions_raw, filtered_raw)
    compare_text = _to_text(compare_raw)
    logs.append("=== comparer output ===")
    logs.append(compare_text)
    

    print(" compare results : \n\n")
    print(compare_text)
    print("\n\n")

    print("====== comparing with fuzzy search finished =======")


    return {
        "flyer_extractions": data,               # structured flyer data
        "phrases": phrases,                      # list of queries
        "fuzzy_results": all_fuzzy_results,      # list per phrase
        "filtered": filtered_text,               # keep as text if it’s LLM JSON-ish
        "compare": compare_text,                 # same
        "loetsy api gs": logs                    # everything you used to print()
    }


