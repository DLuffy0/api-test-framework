"""接口用例 YAML 草稿生成器

读取 config/api_data.yaml 中的接口定义，生成可直接放进 config/test_data.yaml
的用例草稿，输出到 reports/generated_cases_<timestamp>.yaml。

两种运行路径：
- 未设置 LLM_API_KEY：完全本地按模板生成，不联网。
- 设置了 LLM_API_KEY：调用 OpenAI 兼容的 /chat/completions 生成描述文本；
  调用失败时自动回退到本地模板，保证脚本始终可用。

用法（Git Bash）：
    python tools/gen_case_yaml.py
    LLM_API_KEY=sk-xxx python tools/gen_case_yaml.py
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime

import yaml

BASE_PATH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_DATA_PATH = os.path.join(BASE_PATH, "config", "api_data.yaml")
OUTPUT_DIR = os.path.join(BASE_PATH, "reports")

DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_BASE_URL = "https://api.openai.com/v1"


def load_api_definitions():
    with open(API_DATA_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def build_template_case(name, api_def):
    """按接口定义生成一条数据驱动用例的本地模板"""
    method = str(api_def.get("method", "GET")).upper()
    url = str(api_def.get("url", "")).replace("{", "").replace("}", "")
    expect_code = api_def.get("expect_code", 200)

    case = {
        "name": f"{name}（自动生成草稿）",
        "method": method,
        "url": api_def.get("url", ""),
        "expect_code": expect_code,
    }
    if "json" in api_def:
        case["json"] = api_def["json"]
    if method == "GET":
        case["check"] = {"has_keys": ["id"]}
    else:
        case["check"] = {"equal": {}}
    return case


def call_llm(prompt, api_key):
    """调用 OpenAI 兼容接口生成描述，失败返回 None"""
    model = os.environ.get("LLM_MODEL", DEFAULT_MODEL)
    base_url = os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你是接口测试工程师，输出简洁的中文用例描述。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError) as exc:
        print(f"[warn] LLM 调用失败，回退本地模板: {exc}", file=sys.stderr)
        return None


def dedupe_key(name):
    return name.replace("_", "-")


def main():
    api_definitions = load_api_definitions()
    if not api_definitions:
        print("[error] config/api_data.yaml 中没有接口定义", file=sys.stderr)
        return 1

    api_key = os.environ.get("LLM_API_KEY", "").strip()
    mode = "LLM" if api_key else "本地模板"
    print(f"[info] 运行模式: {mode}，接口定义 {len(api_definitions)} 个")

    generated = {}
    for name, api_def in api_definitions.items():
        case = build_template_case(name, api_def)
        if api_key:
            prompt = (
                f"接口名: {name}\n方法: {api_def.get('method')}\n"
                f"路径: {api_def.get('url')}\n预期状态码: {api_def.get('expect_code')}\n"
                "请用一句话说明这条接口用例应验证什么。"
            )
            description = call_llm(prompt, api_key)
            if description:
                case["name"] = description
        generated[dedupe_key(name)] = case

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(OUTPUT_DIR, f"generated_cases_{timestamp}.yaml")
    with open(output_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(generated, f, allow_unicode=True, sort_keys=False)

    print(f"[ok] 已生成 {len(generated)} 条用例草稿: {output_path}")
    print("[tip] 该文件是草稿，需人工评审后再合并进 config/test_data.yaml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
