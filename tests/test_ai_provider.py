import unittest
from types import SimpleNamespace
from unittest import mock

from werkzeug.security import generate_password_hash

from app import create_app
from app.agent import llm_client, runtime
from app.extensions import db
from app.models import LlmCache, User


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    AI_PROVIDER = "deepseek"
    DEEPSEEK_API_KEY = "sk-test"
    DEEPSEEK_BASE_URL = "https://api.deepseek.com"
    DEEPSEEK_DISABLE_THINKING = True
    LLM_MODEL = "deepseek-flash"
    LLM_TIMEOUT = 30
    OLLAMA_BASE_URL = "http://localhost:11434"


def _response(content):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


class AIProviderTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_cloud_status_has_no_install_entry(self):
        state = runtime.snapshot()
        self.assertTrue(state["ready"])
        self.assertFalse(state["install_supported"])
        self.assertEqual(state["provider"], "deepseek")

    def test_cloud_endpoint_requires_login(self):
        resp = self.client.post("/api/agent/parse", json={"text": "找初二数学老师"})
        self.assertEqual(resp.status_code, 401)

    def test_provision_is_disabled_in_cloud_mode(self):
        resp = self.client.post("/api/agent/runtime/provision")
        self.assertEqual(resp.status_code, 400)

    def test_logged_in_parse_reaches_agent(self):
        user = User(
            username="u1",
            password_hash=generate_password_hash("x"),
            role="parent",
            nickname="测试家长",
        )
        db.session.add(user)
        db.session.commit()
        with self.client.session_transaction() as session:
            session["uid"] = user.id
        with mock.patch(
            "app.routes.agent.parser_agent.parse_requirement",
            return_value=({"grade": "初二", "subject": "数学"}, False),
        ):
            resp = self.client.post("/api/agent/parse", json={"text": "找初二数学老师"})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()["ok"])

    def test_deepseek_call_and_cache(self):
        fake = mock.Mock()
        fake.chat.completions.create.return_value = _response('{"reply":"ok"}')
        with mock.patch.object(llm_client, "OpenAI", return_value=fake):
            text, hit = llm_client.cached_llm("你好", system="测试")
            self.assertEqual(text, '{"reply":"ok"}')
            self.assertFalse(hit)
            kwargs = fake.chat.completions.create.call_args.kwargs
            self.assertEqual(kwargs["model"], "deepseek-flash")
            self.assertEqual(kwargs["extra_body"], {"thinking": {"type": "disabled"}})

            text2, hit2 = llm_client.cached_llm("你好", system="测试")
            self.assertTrue(hit2)
            self.assertEqual(text2, '{"reply":"ok"}')
            self.assertEqual(fake.chat.completions.create.call_count, 1)

        self.assertEqual(LlmCache.query.count(), 1)

    def test_empty_response_is_not_cached(self):
        fake = mock.Mock()
        fake.chat.completions.create.return_value = _response("   ")
        with mock.patch.object(llm_client, "OpenAI", return_value=fake):
            text, hit = llm_client.cached_llm("空响应")
        self.assertEqual(text, "")
        self.assertFalse(hit)
        self.assertEqual(LlmCache.query.count(), 0)

    def test_cache_is_separated_by_base_url(self):
        fake = mock.Mock()
        fake.chat.completions.create.return_value = _response("第一次")
        with mock.patch.object(llm_client, "OpenAI", return_value=fake):
            llm_client.cached_llm("同一句话")
            self.app.config["DEEPSEEK_BASE_URL"] = "https://relay.example"
            text, hit = llm_client.cached_llm("同一句话")
        self.assertEqual(text, "第一次")
        self.assertFalse(hit)
        self.assertEqual(fake.chat.completions.create.call_count, 2)

    def test_ollama_mode_still_checks_local_runtime(self):
        self.app.config["AI_PROVIDER"] = "ollama"
        self.app.config["LLM_MODEL"] = "qwen2.5:1.5b"
        fake = mock.Mock()
        fake.chat.completions.create.return_value = _response("本地回答")
        with mock.patch.object(llm_client, "OpenAI", return_value=fake), mock.patch.object(
            llm_client.runtime, "ensure_ready"
        ) as ensure:
            text, _ = llm_client.cached_llm("本地")
        ensure.assert_called_once()
        self.assertEqual(text, "本地回答")


if __name__ == "__main__":
    unittest.main()
