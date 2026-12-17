import json
import re
from collections.abc import Sequence

from app.integrations.ai import ChatMessage

from .schemas import DIMENSIONS, MISSING

CUES = {
    "background": r"background|previous|prior work|研究背景|已有研究",
    "research_question": r"objective|aims? to|research question|研究目的|旨在",
    "core_method": r"method|approach|propos|framework|方法|提出",
    "network_architecture": r"network|encoder|decoder|layer|神经网络|编码器|解码器",
    "innovations": r"contribution|novel|innovation|创新|贡献",
    "experimental_design": r"dataset|baseline|experiment|benchmark|数据集|实验",
    "experimental_results": r"results? (show|indicate)|achieved|outperform|提升|实验结果",
    "limitations": r"limitation|limited to|future work|局限|不足",
}


class MockLLM:
    async def complete(self, messages: Sequence[ChatMessage]) -> str:
        pages = json.loads(messages[-1]["content"])["pages"]
        result = {}
        for field in DIMENSIONS:
            evidence = []
            for page in pages:
                lines = re.split(r"\n+|(?<=[.!?。！？])\s+", page["text"])
                for line in lines:
                    quote = " ".join(line.split())[:600].rstrip()
                    if len(quote) >= 8 and re.search(CUES[field], quote, re.IGNORECASE):
                        evidence.append({"page": page["page"], "quote": quote})
                    if len(evidence) >= 2:
                        break
                if len(evidence) >= 2:
                    break
            result[field] = evidence or MISSING
        return json.dumps(result, ensure_ascii=False)
