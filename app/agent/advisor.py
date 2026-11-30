"""咨询问答智能体：回答家长/教员的家教常见问题（第一次家教技巧、备课、沟通等）。

感知=接收问题；决策=本地 LLM 生成回答；执行=规整文本。
"""
from app.agent.llm_client import cached_llm

SYSTEM = (
    "你是「家教信息平台」的智能助教，服务对象是家长和家教老师。"
    "请用简洁、实用的中文回答问题，分点说明时每点一句话。"
)


class AdvisorAgent:
    """通用咨询智能体。"""

    def perceive(self, question):
        """感知：接收并清洗问题。"""
        return (question or "").strip()

    def decide(self, question):
        """决策：本地 LLM 生成回答。"""
        prompt = f"请回答下面的问题：\n\n{question}"
        return cached_llm(prompt, system=SYSTEM)

    def execute(self, text):
        """执行：规整输出文本。"""
        return (text or "").strip()

    def run(self, question):
        """感知 → 决策 → 执行。返回 (回答文本, 是否命中缓存)。"""
        question = self.perceive(question)
        if not question:
            return "请先输入你的问题。", False
        text, hit = self.decide(question)
        return self.execute(text), hit


# 单例
advisor = AdvisorAgent()
