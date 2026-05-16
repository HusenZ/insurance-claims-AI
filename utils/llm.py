"""Shared LLM instance configuration."""

import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

_key = os.getenv("OPENAI_API_KEY")
if not _key:
    raise ValueError("OPENAI_API_KEY not set in .env")

llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0, max_tokens=300)
