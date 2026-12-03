"""Appel au modèle ChatGPT, sortie JSON stricte.

- backend "codex"  : lance un agent `codex exec` (ton login ChatGPT, pas de clé API), sandbox lecture seule.
- backend "openai" : API OpenAI Chat Completions avec json_schema strict.
"""
import json
import subprocess
import tempfile
from pathlib import Path

import httpx

from .config import settings


class LLMError(RuntimeError):
    pass


def complete_json(prompt: str, schema: dict, name: str = "result") -> dict:
    if settings.llm_backend == "openai":
        return _openai(prompt, schema, name)
    return _codex(prompt, schema)


def _codex(prompt: str, schema: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="postule-codex-") as tmp:
        schema_path = Path(tmp) / "schema.json"
        out_path = Path(tmp) / "out.json"
        schema_path.write_text(json.dumps(schema), encoding="utf-8")
        cmd = ["codex", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
               "-C", tmp, "--output-schema", str(schema_path), "-o", str(out_path)]
        if settings.codex_model:
            cmd += ["-m", settings.codex_model]
        cmd.append("-")
        proc = subprocess.run(cmd, input=prompt, text=True, capture_output=True, timeout=600)
        if proc.returncode != 0 or not out_path.exists():
            raise LLMError(f"codex a échoué ({proc.returncode}) : {proc.stderr[-800:]}")
        return _parse(out_path.read_text(encoding="utf-8"))


def _openai(prompt: str, schema: dict, name: str) -> dict:
    if not (settings.openai_key and settings.openai_model):
        raise LLMError("LLM_BACKEND=openai demande OPENAI_API_KEY et OPENAI_MODEL dans .env")
    r = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {settings.openai_key}"},
        json={
            "model": settings.openai_model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": name, "schema": schema, "strict": True}},
        },
        timeout=180,
    )
    if r.status_code >= 400:
        raise LLMError(f"OpenAI {r.status_code}: {r.text[:500]}")
    return _parse(r.json()["choices"][0]["message"]["content"])


def _parse(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise LLMError(f"Réponse non-JSON : {text[:300]}") from e
