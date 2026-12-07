"""本地大模型客户端（Ollama）+ 结果缓存。

- 通过 OpenAI 兼容接口调用 Ollama（默认 http://localhost:11434/v1）。
- 所有 LLM 输出按「模型 + 提示词」哈希后写入 llm_cache 表，命中直接返回，
  满足软工课「大模型型需带缓存」的要求，也规避 CPU 推理慢的问题。
"""
import hashlib
import json

from openai import OpenAI

from app.agent import runtime
from app.extensions import db
from app.models import LlmCache


def _client():
    from flask import current_app

    return OpenAI(
        base_url=current_app.config["OLLAMA_BASE_URL"] + "/v1",
        api_key="ollama",  # Ollama 本地不校验，占位即可
    )


def _model():
    from flask import current_app

    return current_app.config["LLM_MODEL"]


def _hash(model, system, prompt):
    raw = f"{model}\n{system or ''}\n{prompt}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cached_llm(prompt, system=None):
    """带缓存的 LLM 调用。返回 (输出文本, 是否命中缓存)。"""
    model = _model()
    input_hash = _hash(model, system, prompt)

    hit = LlmCache.query.filter_by(input_hash=input_hash).first()
    if hit:
        hit.hit_count = (hit.hit_count or 0) + 1
        db.session.commit()
        return hit.output, True

    # 缓存未命中才需要真正推理：先确保本机 Ollama 服务与模型可用
    runtime.ensure_ready()

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    resp = _client().chat.completions.create(
        model=model,
        messages=messages,
        temperature=0,
    )
    output = (resp.choices[0].message.content or "").strip()

    db.session.add(
        LlmCache(input_hash=input_hash, model=model, prompt=prompt, output=output, hit_count=0)
    )
    db.session.commit()
    return output, False


def _strip_code_fence(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    return text


def cached_llm_json(prompt, system=None):
    """带缓存的 LLM 调用，返回 (解析后的 JSON, 是否命中缓存)。失败时 JSON 为 None。"""
    text, hit = cached_llm(prompt, system=system)
    text = _strip_code_fence(text)
    try:
        return json.loads(text), hit
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1]), hit
            except json.JSONDecodeError:
                return None, hit
        # 数组兜底（匹配推荐输出的是 JSON 数组）
        start, end = text.find("["), text.rfind("]")
        if start != -1 and end >= start:
            try:
                return json.loads(text[start:end + 1]), hit
            except json.JSONDecodeError:
                return None, hit
        return None, hit
