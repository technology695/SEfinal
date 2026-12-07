"""大模型客户端（本地 Ollama / DeepSeek 云端）+ 结果缓存。

- AI_PROVIDER=ollama：通过 OpenAI 兼容接口调用本机 Ollama。
- AI_PROVIDER=deepseek：调用 DeepSeek 官方或兼容中转 API，Key 只在服务端读取。
- 所有 LLM 输出按「后端 + 地址 + 模型 + 提示词」哈希后写入 llm_cache 表，
  命中直接返回；云端与本地缓存互不混用。
- 空响应不写缓存，避免把失败结果永久化。
"""
import hashlib
import json

from openai import OpenAI

from app.agent import runtime
from app.extensions import db
from app.models import LlmCache

PROVIDER_OLLAMA = "ollama"
PROVIDER_DEEPSEEK = "deepseek"


def _config():
    from flask import current_app

    return current_app.config


def provider():
    return str(_config().get("AI_PROVIDER") or PROVIDER_OLLAMA).strip().lower()


def _base_url():
    cfg = _config()
    if provider() == PROVIDER_DEEPSEEK:
        return str(cfg.get("DEEPSEEK_BASE_URL") or "https://api.deepseek.com").rstrip("/")
    return str(cfg.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")


def _api_key():
    cfg = _config()
    if provider() == PROVIDER_DEEPSEEK:
        return str(cfg.get("DEEPSEEK_API_KEY") or "").strip()
    return "ollama"  # Ollama 本地不校验，占位即可


def _timeout():
    cfg = _config()
    default = 30 if provider() == PROVIDER_DEEPSEEK else 120
    try:
        return float(cfg.get("LLM_TIMEOUT") or default)
    except (TypeError, ValueError):
        return float(default)


def _client():
    base_url = _base_url()
    if provider() == PROVIDER_DEEPSEEK:
        key = _api_key()
        if not key:
            raise runtime.AINotReady("未配置 DeepSeek API Key，请联系管理员配置。")
        return OpenAI(base_url=base_url, api_key=key, timeout=_timeout())
    return OpenAI(base_url=base_url + "/v1", api_key="ollama", timeout=_timeout())


def _model():
    from flask import current_app

    return str(current_app.config.get("LLM_MODEL") or "").strip()


def _hash(provider_name, base_url, model, system, prompt):
    raw = f"{provider_name}\n{base_url}\n{model}\n{system or ''}\n{prompt}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cached_llm(prompt, system=None):
    """带缓存的 LLM 调用。返回 (输出文本, 是否命中缓存)。"""
    cfg = _config()
    provider_name = provider()
    base_url = _base_url()
    model = _model()
    if not model:
        raise runtime.AINotReady("未配置模型名称，请检查 LLM_MODEL。")

    input_hash = _hash(provider_name, base_url, model, system, prompt)

    hit = LlmCache.query.filter_by(input_hash=input_hash).first()
    if hit:
        hit.hit_count = (hit.hit_count or 0) + 1
        db.session.commit()
        return hit.output, True

    if provider_name == PROVIDER_OLLAMA:
        # 缓存未命中才需要真正推理：先确保本机 Ollama 服务与模型可用
        runtime.ensure_ready()
    elif not _api_key():
        raise runtime.AINotReady("未配置 DeepSeek API Key，请联系管理员配置。")

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    kwargs = {
        "model": model,
        "messages": messages,
        "temperature": 0,
    }
    if provider_name == PROVIDER_DEEPSEEK and cfg.get("DEEPSEEK_DISABLE_THINKING", True):
        # 官方 API 的思考模式会额外消耗 token；解析/推荐只需要最终 JSON。
        kwargs["extra_body"] = {"thinking": {"type": "disabled"}}

    resp = _client().chat.completions.create(**kwargs)
    output = (resp.choices[0].message.content or "").strip()

    # 空响应不写缓存，避免一次失败把后续请求都锁死。
    if not output:
        return "", False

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
    if not text:
        return None, hit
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
