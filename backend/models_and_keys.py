from langchain_openai import ChatOpenAI
import os
from dotenv import load_dotenv


load_dotenv()


OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY is not set")

llm = ChatOpenAI(model="gpt-5.4-mini",api_key = OPENAI_API_KEY) 
