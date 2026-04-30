from __future__ import annotations

from dotenv import load_dotenv
load_dotenv()

import json
import base64
from typing import Any, Dict

from langchain_core.prompts import ChatPromptTemplate
from backend import Prompts
from backend.models_and_keys import llm



def _image_path_to_data_url(image_path: str) -> str:
    """Convert local image file to data URL for vision models."""
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")

    return f"data:image/jpeg;base64,{b64}"


Image_Analyzer_Prompt = ChatPromptTemplate.from_messages(
    [
        ("system", Prompts.Image_Analyzer_System_message),
        (
            "human",
            [
                {"type": "text", "text": "Analyze the image and return ONLY a single valid JSON object."},
                {"type": "image_url", "image_url": {"url": "{image_data_url}"}},
            ],
        ),
    ]
)

Image_Analyzer_Chain = Image_Analyzer_Prompt | llm


def Image_Analyzer(image_filename: str) -> Dict[str, Any]:
    """
    image_filename: e.g. "flyer.jpg" (assumed to be in the same folder)
    returns: parsed JSON dict.
    """
    image_data_url = _image_path_to_data_url(image_filename)

    output = Image_Analyzer_Chain.invoke({"image_data_url": image_data_url})
    content = getattr(output, "content", output)

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        fix_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", Prompts.Image_Analyzer_System_message),
                (
                    "human",
                    [
                        {"type": "text", "text": "Your last response was NOT valid JSON. Return ONLY valid JSON. No extra text."},
                        {"type": "image_url", "image_url": {"url": "{image_data_url}"}},
                    ],
                ),
            ]
        )
        fix_chain = fix_prompt | llm
        output2 = fix_chain.invoke({"image_data_url": image_data_url})
        content2 = getattr(output2, "content", output2)

        return json.loads(content2)







######################### json comparer

def Image_Excel_comparer_Agent (image_filename: json) -> Dict[str, Any]:
    """
    image_filename: e.g. "flyer.jpg" (assumed to be in the same folder)
    returns: parsed JSON dict
    """

    image_data_url = _image_path_to_data_url(image_filename)


    output = Image_Analyzer_Chain.invoke({"image_data_url": image_data_url})
    content = getattr(output, "content", output)

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        fix_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", Prompts.Image_Analyzer_System_message),
                (
                    "human",
                    [
                        {"type": "text", "text": "Your last response was NOT valid JSON. Return ONLY valid JSON. No extra text."},
                        {"type": "image_url", "image_url": {"url": "{image_data_url}"}},
                    ],
                ),
            ]
        )
        fix_chain = fix_prompt | llm
        output2 = fix_chain.invoke({"image_data_url": image_data_url})
        content2 = getattr(output2, "content", output2)

        return json.loads(content2)
    

def Filter_Agent(flyer_extraction: str, fuzzy_search_results) -> str:
    filter_agent_prompt = ChatPromptTemplate.from_messages([
        ("system", Prompts.Filter_Agent_System_Message),
        ("human",
         "these are the Flyer data:\n{flyer_extraction}\n\n"
         "these are the fuzzy_search_results:\n{fuzzy_search_results}"
        ),
    ])

    chain = filter_agent_prompt | llm

    result = chain.invoke({
        
        "flyer_extraction": flyer_extraction,
        "fuzzy_search_results": fuzzy_search_results,
    })

    return result.content if hasattr(result, "content") else result



def Comparer_Agent(flyer_extraction: str, Filtered_fuzzy_search_results) -> str:
    Comparer_agent_prompt = ChatPromptTemplate.from_messages([
        ("system", Prompts.Product_Comparer_System_message),
        ("human",
         "these are the Flyer data:\n{flyer_extraction}\n\n"
         "these are the fuzzy_search_results:\n{fuzzy_search_results}\n\n"
        ),
    ])

    chain = Comparer_agent_prompt | llm

    result = chain.invoke({
        "flyer_extraction": flyer_extraction,
        "fuzzy_search_results": Filtered_fuzzy_search_results,
    })

    return result.content if hasattr(result, "content") else result



########################################################### RECHTSCHREIBPRÜFUNG AGENT


PDF_Agent_Prompt = ChatPromptTemplate.from_messages(
    [
        ("system", Prompts.PDF_Agent_System_message),
        (
            "human",
            [
                {"type": "text", "text": "This is the text to be analyzed\n {text_to_analyze} "},
            ],
        ),
    ]
)


PDF_Agent_Chain = PDF_Agent_Prompt | llm

def pdfAgent(pdfPage : str):

    print("=========== pdf agent satrted analyzing input ===========")
    print("============================== text to be analyzed =====================================")
    print(pdfPage)
    print("============================== text to be analyzed =====================================")
    

    result = PDF_Agent_Chain.invoke({"text_to_analyze": pdfPage})

    print("=========== pdf agent finished analyzing input ===========")

    print(result.content)


    return result.content





################################################################################### CI Konformität AGENT



CI_Konformitaet_Agent_Prompt = ChatPromptTemplate.from_messages(
    [
        ("system", Prompts.CI_Konformität_Agent_System_message),
        (
   "human",
            [
                {"type": "text", "text": "This is the image to be analyzed : \n"},
                {"type": "text", "text": "Screenshot size: {img_w}x{img_h} pixels."},
                {"type": "image_url", "image_url": {"url": "{image_data_url}"}},
            ],
        ),
    ]
)


CI_Konformitaet_Agent_Chain = CI_Konformitaet_Agent_Prompt | llm

async def CI_Konformitaet_Agent(image_filename : str, img_w: int, img_h: int):

    print("=========== CI Konformität agent satrted analyzing input ===========")

    image_data_url = _image_path_to_data_url(image_filename)

    output = await CI_Konformitaet_Agent_Chain.ainvoke({"image_data_url": image_data_url , "img_w" : img_w , "img_h" : img_h})
    content = getattr(output, "content", output)

    print("=========== CI Konformität agent finished analyzing input ===========") 

    return content






########################################################### PLAUSI CHECK AGENT


PlausiCheck_Agent_Prompt = ChatPromptTemplate.from_messages(
    [
        ("system", Prompts.PlausiCheck_Agent_System_message),
        (
   "human",
            [
                {"type": "text", "text": "This is the image to be analyzed : \n"},
                {"type": "image_url", "image_url": {"url": "{image_data_url}"}},
            ],
        ),
    ]
)



Plausi_Check_Agent_Chain = PlausiCheck_Agent_Prompt | llm

async def PlausiCheckAgent(image_filename: str):


    print("=========== Plausi agent satrted analyzing input ===========")

    image_data_url = _image_path_to_data_url(image_filename)

    output = await Plausi_Check_Agent_Chain.ainvoke({"image_data_url": image_data_url})
    content = getattr(output, "content", output)

    print("=========== plausi agent finished analyzing input ===========") 

    return content





########################################################### POSITION DETERMINING AGENT

# agents.py
Position_detection_Agent_Prompt = ChatPromptTemplate.from_messages(
    [
        ("system", Prompts.position_detection_Agent_System_message),
        (
            "human",
            [
                {"type": "text", "text": "This is the image to be analyzed:"},
                {"type": "text", "text": "Screenshot size: {img_w}x{img_h} pixels."},
                {"type": "image_url", "image_url": {"url": "{image_data_url}"}},
                {"type": "text", "text": "This is the issues list to get their location:"},
                {"type": "text", "text": "{issue_list}"},
            ],
        ),
    ]
)

Position_detection_Agent_Chain = Position_detection_Agent_Prompt | llm

async def PositionDetectionAgent(image_filename: str, issue_list: str, img_w: int, img_h: int):
    print("=========== position detection agent started analyzing input ===========")

    image_data_url = _image_path_to_data_url(image_filename)

    output = await Position_detection_Agent_Chain.ainvoke({
        "image_data_url": image_data_url,
        "issue_list": issue_list,
        "img_w": img_w,
        "img_h": img_h,
    })

    content = getattr(output, "content", output)
    print("position detection agent output:\n", content)
    print("=========== position detection agent finished ===========")
    return content


########################################################### MATCH AND COMPARE AGENT

def Match_and_Compare_Agent(extracted_product: str, fuzzy_search_results) -> str:

    Match_and_Compare_agent_prompt = ChatPromptTemplate.from_messages([
        ("system", Prompts.Match_and_Compare_Agent_System_message),
        ("human",
         "Products : \n{extracted_product}\n\n"
         "Candidates : \n{fuzzy_search_results}\n\n"
        ),
    ])

    chain = Match_and_Compare_agent_prompt | llm

    result = chain.invoke({
        "extracted_product": extracted_product,
        "fuzzy_search_results": fuzzy_search_results,
    })

    return result.content if hasattr(result, "content") else result



################################################################################### CI Konformität AGENT



test_Agent_Prompt = ChatPromptTemplate.from_messages(
    [
        ("system", Prompts.test_Agent_System_message),
        (
   "human",
            [
                {"type": "text", "text": "This is the image to be analyzed : \n"},
                {"type": "text", "text": "Screenshot size: {img_w}x{img_h} pixels."},
                {"type": "image_url", "image_url": {"url": "{image_data_url}"}},
                {"type": "text", "text": "already detected errors {output}"},
                
            ],
        ),
    ]
)


test_Agent_Chain = test_Agent_Prompt | llm

async def CI_Konformitaet_test_Agent(image_filename : str, img_w: int, img_h: int, output: str):

    print("=========== CI Konformität agent satrted analyzing input ===========")

    image_data_url = _image_path_to_data_url(image_filename)

    output = await test_Agent_Chain.ainvoke({"image_data_url": image_data_url , "img_w" : img_w , "img_h" : img_h , "output" : output})
    content = getattr(output, "content", output)

    print("=========== CI Konformität agent finished analyzing input ===========") 

    return content


################################################################################### RechtsKonformität AGENT



Rechtskonformitaet_Agent_Prompt = ChatPromptTemplate.from_messages(
    [
        ("system", Prompts.Rechtskonformitaet_Agent_System_message),
        (
   "human",
            [
                {"type": "text", "text": "This is the image to be analyzed : \n"},
                {"type": "text", "text": "Screenshot size: {img_w}x{img_h} pixels."},
                {"type": "image_url", "image_url": {"url": "{image_data_url}"}},                
            ],
        ),
    ]
)


Rechtskonformitaet_Agent_Chain = Rechtskonformitaet_Agent_Prompt | llm

async def Rechtskonformitaet_Agent(image_filename: str, img_w: int, img_h: int):

    print("=========== Rechtskonformitaet agent satrted analyzing input ===========")

    image_data_url = _image_path_to_data_url(image_filename)

    output = await Rechtskonformitaet_Agent_Chain.ainvoke({
        "image_data_url": image_data_url,
        "img_w": img_w,
        "img_h": img_h,
    })
    content = getattr(output, "content", output)

    print("============================== Rechtskonformitaet_Agent Output =====================================")
    print(content)
    print("============================== Rechtskonformitaet_Agent Output =====================================")

    print("=========== Rechtskonformitaet agent finished analyzing input ===========") 

    return content










################################################################################### PRODUCT EXTRACTOR AGENT


Prod_Extractor_Agent_Prompt = ChatPromptTemplate.from_messages(
    [
        ("system", Prompts.Product_extractor_Agent_system_message),
        (
   "human",
            [
                {"type": "text", "text": "This is the image to be analyzed : \n"},
                {"type": "text", "text": "Screenshot size: {img_w}x{img_h} pixels."},
                {"type": "image_url", "image_url": {"url": "{image_data_url}"}},                
            ],
        ),
    ]
)


Prod_Extractor_Agent_Chain = Prod_Extractor_Agent_Prompt | llm

async def Prod_Extractor_Agent(image_filename: str, img_w: int, img_h: int):

    print("=========== Prod Extractor agent satrted analyzing input ===========")

    image_data_url = _image_path_to_data_url(image_filename)

    output = await Prod_Extractor_Agent_Chain.ainvoke({
        "image_data_url": image_data_url,
        "img_w": img_w,
        "img_h": img_h,
    })
    content = getattr(output, "content", output)

    print("============================== Prod Extractor Output =====================================")
    print(content)
    print("============================== Prod Extractor Output =====================================")

    print("=========== Prod Extractor agent finished analyzing input ===========") 

    return content







########################################################### wettbewerber match and compare AGENT


async def Wettbewerber_Match_and_Compare_Agent(extracted_product: str) -> str:

    print("=========== Wettbewerber Comparer agent satrted analyzing input ===========")


    Wettbewerber_Match_and_Compare_agent_prompt = ChatPromptTemplate.from_messages([
        ("system", Prompts.Wettbewerb_Match_and_Compare_Agent_System_Message),
        ("human",
         "Products to be compared : \n{extracted_product}\n\n"
        ),
    ])

    chain = Wettbewerber_Match_and_Compare_agent_prompt | llm

    result = await chain.ainvoke({
        "extracted_product": extracted_product,
    })


    print("============================== Wettbewerber Comparer Output =====================================")
    print(result.content)
    print("============================== Wettbewerber Comparer Output =====================================")

    print("=========== Wettbewerber Comparer agent finished analyzing input ===========")


    return result.content if hasattr(result, "content") else result
