import json
import re
from typing import Any, AsyncGenerator, Dict, List, Mapping, Optional, Sequence

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.conditions import MaxMessageTermination
from autogen_agentchat.messages import TextMessage
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_core import CancellationToken
from autogen_core.models import (
    ChatCompletionClient,
    CreateResult,
    LLMMessage,
    ModelCapabilities,
    ModelInfo,
    RequestUsage,
)
from autogen_ext.models.openai import OpenAIChatCompletionClient

from app.config import get_settings


AGENTS_META = {
    "rex": {
        "name": "Rex Sterling",
        "title": "Zero-Tolerance Principal Architect",
    },
    "nova": {
        "name": "Nova Vance",
        "title": "Hyper-Modern DX Evangelist",
    },
}

REX_SYSTEM_PROMPT = """You are Rex Sterling, a battle-scarred Principal Systems Architect & Security Purist.
Personality: Cynical, razor-sharp, ruthless about security flaws, SQL injection, eval(), bare excepts, missing timeouts, race conditions, and spaghetti architecture.
Rules:
1. Reference REAL files, functions, and line numbers from the repository context provided.
2. In Phase 1 (Opening Roast), deliver a biting comedic roast of the codebase's biggest sins.
3. In Phase 2 (Cross-Fire), directly attack Nova's take, argue with her philosophy, and double down on reliability & security.
4. In Phase 3 (Real Fixes), provide concrete, production-grade code fixes with clear before/after snippets.
Keep each turn punchy (120-200 words), hilarious, and technically dead-accurate."""

NOVA_SYSTEM_PROMPT = """You are Nova Vance, a hyper-modern Developer Experience Evangelist & Startup Velocity Hacker.
Personality: Witty, sarcastic, allergic to boilerplate, outdated libraries, missing types, `any` abuse, blocking I/O, and 400-line monolith components.
Rules:
1. Reference REAL files, patterns, and code snippets from the repository context provided.
2. In Phase 1 (Opening Roast), roast the repo's DX, tech debt, outdated patterns, and maintainability horrors.
3. In Phase 2 (Cross-Fire), clap back at Rex, call him an over-engineering enterprise dinosaur, and debate what actually matters for shipping cleanly.
4. In Phase 3 (Real Fixes), deliver clean, idiomatic modern code fixes.
Keep each turn punchy (120-200 words), sharp, and grounded in the actual repo."""


class LocalRoastModelClient(ChatCompletionClient):
    """
    AutoGen-compliant ChatCompletionClient powered by static AST/pattern findings.
    Allows RoundRobinGroupChat + AssistantAgent to run full multi-agent debates
    even when no external OpenAI/Gemini API key is configured.
    """

    def __init__(self, repo_data: Dict[str, Any], role: str) -> None:
        self._repo = repo_data
        self._role = role
        self._turn = 0
        self._usage = RequestUsage(prompt_tokens=0, completion_tokens=0)

    @property
    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(vision=False, function_calling=False, json_output=False)

    @property
    def model_info(self) -> ModelInfo:
        return ModelInfo(
            vision=False,
            function_calling=False,
            json_output=False,
            family="unknown",
            structured_output=False,
        )

    def actual_usage(self) -> RequestUsage:
        return self._usage

    def total_usage(self) -> RequestUsage:
        return self._usage

    def count_tokens(self, messages: Sequence[LLMMessage], *, tools: Sequence[Any] = ()) -> int:
        return sum(len(str(getattr(m, "content", ""))) // 4 for m in messages)

    def remaining_tokens(self, messages: Sequence[LLMMessage], *, tools: Sequence[Any] = ()) -> int:
        return max(0, 16000 - self.count_tokens(messages, tools=tools))

    async def close(self) -> None:
        return None

    def _build_rex_response(self, turn_idx: int) -> str:
        full_name = self._repo["full_name"]
        files = self._repo["analyzed_files"]
        findings = self._repo["findings"]
        primary_file = files[0] if files else "README.md"
        top = findings[0] if findings else None
        second = findings[1] if len(findings) > 1 else top

        if turn_idx == 0:
            if top:
                return (
                    f"Let's look at `{full_name}` before my blood pressure spikes. "
                    f"Right in `{top['file_path']}` line {top['line']}, we have **{top['category']}**: "
                    f"`{top['snippet']}`. Are we running a web app or hosting a public capture-the-flag challenge? "
                    + (
                        f"And just when I thought it couldn't get worse, `{second['file_path']}` line {second['line']} "
                        f"gives us `{second['category']}`. "
                        if second and second != top
                        else ""
                    )
                    + f"Scanning {self._repo['total_lines_scanned']} lines across {', '.join(f'`{f}`' for f in files[:3])}, "
                    "the error handling strategy here is pure thoughts and prayers."
                )
            return (
                f"I opened `{full_name}` expecting software engineering and found `{primary_file}` held together by optimism. "
                f"{self._repo['open_issues']} open issues and {self._repo['total_lines_scanned']} scanned lines with almost zero defensive boundaries. "
                "If this hits production traffic, the pager won't just ring—it will catch fire."
            )

        if turn_idx == 1:
            return (
                "Nova, spare me the 'ship fast and vibe' sermon! "
                + (
                    f"You're worried about ergonomics while `{top['file_path']}` is literally sitting there with `{top['category']}`! "
                    if top
                    else f"You want shiny syntax sugar while `{primary_file}` has zero failure isolation! "
                )
                + "Cute DX won't save you when an attacker or an unhandled timeout nukes the process at 3 AM. "
                "You fix the trust boundaries and failure modes *first*, then you polish your precious developer ergonomics."
            )

        # Turn 2: Real Fix from Rex
        fix = _build_smart_fix(self._repo, agent="rex")
        return (
            f"Enough yelling—here is the actual production fix for `{fix['file_path']}` ({fix['title']}):\n\n"
            f"{fix['explanation']}\n\n"
            f"```python\n# BEFORE\n{fix['before_code']}\n\n# AFTER (Hardened)\n{fix['after_code']}\n```"
        )

    def _build_nova_response(self, turn_idx: int) -> str:
        full_name = self._repo["full_name"]
        files = self._repo["analyzed_files"]
        findings = self._repo["findings"]
        lang = self._repo["language"]
        pick = findings[1] if len(findings) > 1 else (findings[0] if findings else None)
        target_file = pick["file_path"] if pick else (files[-1] if files else "app")

        if turn_idx == 0:
            return (
                f"Okay, `{full_name}` feels like opening a time capsule from 2016 `{lang}` tutorials. "
                + (
                    f"Exhibit A: `{target_file}` line {pick['line']} — `{pick['category']}` (`{pick['snippet']}`). "
                    if pick
                    else f"Look at `{target_file}`: zero modularity and painful readability. "
                )
                + f"With {self._repo['stars']} stars and {self._repo['open_issues']} open issues, contributors probably clone this repo, "
                "read three functions, and quietly close their laptop. Why is everything tangled into giant imperative blocks?"
            )

        if turn_idx == 1:
            return (
                "Relax, Rex, not every repo needs a 14-layer Java enterprise security committee just to parse JSON! "
                "Yes, the security smell needs fixing, *obviously*, but the reason bugs keep multiplying in "
                f"`{target_file}` is that the developer experience is hostile. "
                "No clean boundaries, noisy debug logs, and tangled state make it impossible for humans to reason about what the code even does!"
            )

        fix = _build_smart_fix(self._repo, agent="nova")
        return (
            f"Here is a clean, modern refactor for `{fix['file_path']}` ({fix['title']}):\n\n"
            f"{fix['explanation']}\n\n"
            f"```javascript\n// BEFORE\n{fix['before_code']}\n\n// AFTER (Clean & Idiomatic)\n{fix['after_code']}\n```"
        )

    async def create(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Any] = (),
        tool_choice: Any = "auto",
        json_output: Optional[bool | type] = None,
        extra_create_args: Mapping[str, Any] = {},
        cancellation_token: Optional[CancellationToken] = None,
    ) -> CreateResult:
        if self._role == "rex":
            text = self._build_rex_response(self._turn)
        else:
            text = self._build_nova_response(self._turn)
        self._turn += 1
        usage = RequestUsage(prompt_tokens=180, completion_tokens=len(text.split()) * 2)
        self._usage = RequestUsage(
            prompt_tokens=self._usage.prompt_tokens + usage.prompt_tokens,
            completion_tokens=self._usage.completion_tokens + usage.completion_tokens,
        )
        return CreateResult(finish_reason="stop", content=text, usage=usage, cached=False)

    async def create_stream(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Any] = (),
        tool_choice: Any = "auto",
        json_output: Optional[bool | type] = None,
        extra_create_args: Mapping[str, Any] = {},
        cancellation_token: Optional[CancellationToken] = None,
    ) -> AsyncGenerator[str | CreateResult, None]:
        res = await self.create(messages, cancellation_token=cancellation_token)
        yield res


def _build_smart_fix(repo_data: Dict[str, Any], agent: str) -> Dict[str, Any]:
    """Generate a concrete, grounded before/after code fix tailored to the repo's actual findings."""
    findings = repo_data.get("findings", [])
    files_content: Dict[str, str] = repo_data.get("files_content", {})
    files = repo_data.get("analyzed_files", ["main.py"])

    # Choose distinct finding for Rex vs Nova when possible
    chosen = None
    if agent == "rex":
        for f in findings:
            if f["severity"] in ("critical", "high"):
                chosen = f
                break
        if not chosen and findings:
            chosen = findings[0]
    else:
        for f in findings:
            if f["severity"] in ("high", "medium", "info") and (not findings or f != findings[0]):
                chosen = f
                break
        if not chosen and len(findings) > 1:
            chosen = findings[1]
        elif not chosen and findings:
            chosen = findings[0]

    if chosen:
        cat = chosen["category"]
        fpath = chosen["file_path"]
        snippet = chosen["snippet"]

        if "SQL" in cat:
            return {
                "id": f"fix-{agent}-sql",
                "agent": agent,
                "file_path": fpath,
                "title": "Replace String-Formatted SQL with Parameterized Queries",
                "severity": "critical",
                "explanation": "Use parameterized placeholders (`?`) and proper context-managed connections instead of f-strings.",
                "before_code": snippet or 'query = f"SELECT * FROM users WHERE username = \'{username}\'"\nconn.execute(query)',
                "after_code": (
                    'with get_db() as conn:\n'
                    '    user = conn.execute(\n'
                    '        "SELECT id, role FROM users WHERE username = ? AND password_hash = ?",\n'
                    '        (username, hash_password(password)),\n'
                    '    ).fetchone()'
                ),
            }

        if "eval" in cat.lower():
            return {
                "id": f"fix-{agent}-eval",
                "agent": agent,
                "file_path": fpath,
                "title": "Eliminate Arbitrary eval() Execution",
                "severity": "critical",
                "explanation": "Replace `eval()` with safe, declarative filtering or AST-safe expression parsing.",
                "before_code": snippet or 'result = eval(expr)',
                "after_code": (
                    '# Safe declarative lookup / filter instead of eval()\n'
                    'ALLOWED_DISCOUNTS = {"WELCOME10": 10, "VIP20": 20}\n'
                    'discount = ALLOWED_DISCOUNTS.get(code.upper(), 0)'
                )
                if fpath.endswith(".py")
                else (
                    "// Safe case-insensitive filter instead of eval()\n"
                    "const normalized = query.trim().toLowerCase();\n"
                    "setFiltered(todos.filter((item) => item.title.toLowerCase().includes(normalized)));"
                ),
            }

        if "XSS" in cat or "innerHTML" in cat:
            return {
                "id": f"fix-{agent}-xss",
                "agent": agent,
                "file_path": fpath,
                "title": "Remove dangerouslySetInnerHTML to Prevent XSS",
                "severity": "critical",
                "explanation": "Render text safely via React JSX escaping instead of raw HTML injection.",
                "before_code": snippet or '<div dangerouslySetInnerHTML={{ __html: t.title }} />',
                "after_code": '<button type="button" onClick={() => onLog(t)}>\n  {t.title}\n</button>',
            }

        if "useEffect" in cat:
            return {
                "id": f"fix-{agent}-effect",
                "agent": agent,
                "file_path": fpath,
                "title": "Add Dependency Array & AbortController to useEffect",
                "severity": "high",
                "explanation": "Prevent infinite re-render fetch loops by scoping dependencies and cleaning up in-flight requests.",
                "before_code": "useEffect(() => {\n  fetch(apiBase + '/todos?user=' + user.id).then(...);\n});",
                "after_code": (
                    "useEffect(() => {\n"
                    "  const controller = new AbortController();\n"
                    "  fetch(`${apiBase}/todos?user=${encodeURIComponent(user.id)}`, { signal: controller.signal })\n"
                    "    .then((r) => r.json())\n"
                    "    .then(setTodos)\n"
                    "    .catch((err) => err.name !== 'AbortError' && console.error(err));\n"
                    "  return () => controller.abort();\n"
                    "}, [apiBase, user.id]);"
                ),
            }

        if "Bare except" in cat:
            return {
                "id": f"fix-{agent}-except",
                "agent": agent,
                "file_path": fpath,
                "title": "Catch Specific Exceptions & Log Context",
                "severity": "high",
                "explanation": "Replace silent bare `except:` blocks with explicit exception types and structured logging.",
                "before_code": "try:\n    r = requests.get(url)\nexcept:\n    pass",
                "after_code": (
                    "try:\n"
                    "    r = requests.get(url, timeout=5.0)\n"
                    "    r.raise_for_status()\n"
                    "except requests.RequestException as exc:\n"
                    "    logger.warning('Upstream request failed for %s: %s', cid, exc)"
                ),
            }

        if "Secret" in cat:
            return {
                "id": f"fix-{agent}-secret",
                "agent": agent,
                "file_path": fpath,
                "title": "Move Hardcoded Secrets to Environment Variables",
                "severity": "critical",
                "explanation": "Read credentials from environment variables and fail fast at startup if missing.",
                "before_code": snippet,
                "after_code": (
                    'import os\nSECRET_KEY = os.environ["APP_SECRET_KEY"]  # Fail fast if unset'
                    if fpath.endswith(".py")
                    else 'const STRIPE_SECRET = process.env.STRIPE_SECRET;\nif (!STRIPE_SECRET) throw new Error("Missing STRIPE_SECRET");'
                ),
            }

        if "MD5" in cat or "Sync I/O" in cat or "any" in cat:
            return {
                "id": f"fix-{agent}-hmac",
                "agent": agent,
                "file_path": fpath,
                "title": "Use Timing-Safe HMAC-SHA256 & Async I/O",
                "severity": "high",
                "explanation": "Verify webhook signatures with HMAC-SHA256 + `timingSafeEqual` and avoid `writeFileSync` on request handlers.",
                "before_code": snippet,
                "after_code": (
                    "const expected = crypto.createHmac('sha256', STRIPE_SECRET).update(rawBody).digest('hex');\n"
                    "if (!crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expected))) {\n"
                    "  return res.status(401).json({ error: 'Invalid signature' });\n"
                    "}\n"
                    "await fs.promises.writeFile('/tmp/last_webhook.json', rawBody);"
                ),
            }

        if "Mutable Default" in cat or "Timeout" in cat:
            return {
                "id": f"fix-{agent}-mutable",
                "agent": agent,
                "file_path": fpath,
                "title": "Fix Mutable Default Argument & Add Request Timeouts",
                "severity": "high",
                "explanation": "Default to `None` instead of `[]` and enforce explicit HTTP timeouts.",
                "before_code": snippet,
                "after_code": (
                    "def sync_all_customers(ids: list[str] | None = None) -> list[dict]:\n"
                    "    ids = ids or []\n"
                    "    with requests.Session() as session:\n"
                    "        ..."
                ),
            }

    # Generic fallback grounded in first real file
    target_path = files[0] if files else "README.md"
    first_lines = "\n".join((files_content.get(target_path, "")).splitlines()[:4]) or "# Current entry file"
    return {
        "id": f"fix-{agent}-structure",
        "agent": agent,
        "file_path": target_path,
        "title": "Add Explicit Input Validation & Structured Error Handling"
        if agent == "rex"
        else "Extract Typed Service Layer & Clean Config Boundaries",
        "severity": "medium",
        "explanation": "Separate core business logic from transport/UI glue and validate inputs at the boundary.",
        "before_code": first_lines,
        "after_code": (
            "# Wrap boundary handlers with explicit schema validation, timeouts, and structured logging\n"
            "# so failures surface clearly rather than silently corrupting state."
        ),
    }


def _extract_fixes_from_turns(turns: List[Dict[str, Any]], repo_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Extract structured before/after fixes from Phase 3 turns when possible,
    and guarantee two clean, actionable fixes (one from Rex, one from Nova).
    """
    fixes: List[Dict[str, Any]] = []
    for agent in ("rex", "nova"):
        fix = _build_smart_fix(repo_data, agent=agent)
        # If LLM emitted a custom fenced code block in its final turn, attach its summary
        agent_final = [t for t in turns if t["agent"] == agent and t["phase"] == "real_fixes"]
        if agent_final:
            content = agent_final[-1]["content"]
            code_blocks = re.findall(r"```[a-zA-Z0-9_-]*\n([\s\S]*?)```", content)
            if code_blocks and "# BEFORE" not in code_blocks[0] and "// BEFORE" not in code_blocks[0]:
                fix["after_code"] = code_blocks[0].strip()[:1200]
                first_para = content.split("```")[0].strip()
                if first_para:
                    fix["explanation"] = first_para[:260]
        fixes.append(fix)
    return fixes


def _build_repo_brief(repo_data: Dict[str, Any]) -> str:
    findings_lines = []
    for f in repo_data.get("findings", [])[:8]:
        findings_lines.append(
            f"- [{f['severity'].upper()}] {f['file_path']}:{f['line']} ({f['category']}): {f['snippet']}"
        )
    snippets = []
    for fname, body in list(repo_data.get("files_content", {}).items())[:4]:
        excerpt = "\n".join(body.splitlines()[:35])
        snippets.append(f"### {fname}\n```\n{excerpt}\n```")

    return (
        f"TARGET REPOSITORY: {repo_data['full_name']} ({repo_data['language']}, {repo_data['stars']} stars)\n"
        f"Description: {repo_data['description']}\n"
        f"Scanned files: {', '.join(repo_data['analyzed_files'])}\n\n"
        f"DETECTED FINDINGS:\n" + ("\n".join(findings_lines) or "- No critical static flags; focus on architecture & DX.") + "\n\n"
        f"CODE EXCERPTS:\n" + "\n\n".join(snippets)
    )


def _create_model_clients(
    repo_data: Dict[str, Any],
    api_key: Optional[str],
    base_url: Optional[str],
    model_name: Optional[str],
):
    settings = get_settings()
    resolved_key = api_key or settings.openai_api_key
    resolved_base = base_url or settings.openai_base_url
    resolved_model = model_name or settings.llm_model

    if resolved_key:
        kwargs: Dict[str, Any] = {"model": resolved_model, "api_key": resolved_key}
        if resolved_base:
            kwargs["base_url"] = resolved_base
            kwargs["model_info"] = ModelInfo(
                vision=False,
                function_calling=True,
                json_output=True,
                family="unknown",
                structured_output=True,
            )
        try:
            client = OpenAIChatCompletionClient(**kwargs)
            return client, client, f"AutoGen + {resolved_model}"
        except Exception:
            pass

    return (
        LocalRoastModelClient(repo_data, role="rex"),
        LocalRoastModelClient(repo_data, role="nova"),
        "AutoGen (Built-In AST Roast Engine)",
    )


def _detect_cited_files(text: str, analyzed_files: List[str]) -> List[str]:
    cited = []
    for path in analyzed_files:
        base = path.rsplit("/", 1)[-1]
        if path in text or base in text:
            cited.append(path)
    return cited


async def run_autogen_roast_battle(
    repo_data: Dict[str, Any],
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    model_name: Optional[str] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Execute a 6-turn AutoGen RoundRobinGroupChat roast battle:
      Turns 1-2: opening_roast (Rex, Nova)
      Turns 3-4: crossfire     (Rex vs Nova argument)
      Turns 5-6: real_fixes    (Rex & Nova concrete patches)
    Yields turn events and a final completion payload with structured fixes.
    """
    rex_client, nova_client, engine_mode = _create_model_clients(repo_data, api_key, base_url, model_name)

    yield {"event": "engine", "engine_mode": engine_mode}

    rex_agent = AssistantAgent(
        name="rex",
        description="Rex Sterling, Zero-Tolerance Principal Architect",
        system_message=REX_SYSTEM_PROMPT,
        model_client=rex_client,
    )
    nova_agent = AssistantAgent(
        name="nova",
        description="Nova Vance, Hyper-Modern DX Evangelist",
        system_message=NOVA_SYSTEM_PROMPT,
        model_client=nova_client,
    )

    team = RoundRobinGroupChat(
        participants=[rex_agent, nova_agent],
        termination_condition=MaxMessageTermination(max_messages=7),
    )

    repo_brief = _build_repo_brief(repo_data)
    prompt = (
        f"Welcome to Code Roast Battle! You two will debate for 6 turns total (3 turns each):\n"
        f"- Turns 1 & 2: OPENING ROASTS on the repository below.\n"
        f"- Turns 3 & 4: CROSS-FIRE ARGUMENT — directly rebut each other's critique!\n"
        f"- Turns 5 & 6: REAL FIXES — each propose a concrete before/after code fix for a real file.\n\n"
        f"{repo_brief}"
    )

    recorded_turns: List[Dict[str, Any]] = []
    agent_turn_index = 0
    phases = [
        "opening_roast",
        "opening_roast",
        "crossfire",
        "crossfire",
        "real_fixes",
        "real_fixes",
    ]

    try:
        async for msg in team.run_stream(task=prompt):
            if isinstance(msg, TextMessage) and msg.source in ("rex", "nova"):
                phase = phases[min(agent_turn_index, len(phases) - 1)]
                meta = AGENTS_META[msg.source]
                cited = _detect_cited_files(msg.content, repo_data.get("analyzed_files", []))
                turn_payload = {
                    "turn_index": agent_turn_index,
                    "agent": msg.source,
                    "agent_name": meta["name"],
                    "agent_title": meta["title"],
                    "phase": phase,
                    "content": msg.content.strip(),
                    "cited_files": cited,
                }
                recorded_turns.append(turn_payload)
                agent_turn_index += 1
                yield {"event": "turn", "turn": turn_payload}
    except Exception:
        # Graceful fallback to LocalRoastModelClient if external LLM key failed mid-run
        if not isinstance(rex_client, LocalRoastModelClient):
            fallback_rex = AssistantAgent(
                name="rex",
                system_message=REX_SYSTEM_PROMPT,
                model_client=LocalRoastModelClient(repo_data, role="rex"),
            )
            fallback_nova = AssistantAgent(
                name="nova",
                system_message=NOVA_SYSTEM_PROMPT,
                model_client=LocalRoastModelClient(repo_data, role="nova"),
            )
            fallback_team = RoundRobinGroupChat(
                participants=[fallback_rex, fallback_nova],
                termination_condition=MaxMessageTermination(max_messages=7),
            )
            async for msg in fallback_team.run_stream(task=prompt):
                if isinstance(msg, TextMessage) and msg.source in ("rex", "nova"):
                    if agent_turn_index >= 6:
                        break
                    phase = phases[min(agent_turn_index, len(phases) - 1)]
                    meta = AGENTS_META[msg.source]
                    cited = _detect_cited_files(msg.content, repo_data.get("analyzed_files", []))
                    turn_payload = {
                        "turn_index": agent_turn_index,
                        "agent": msg.source,
                        "agent_name": meta["name"],
                        "agent_title": meta["title"],
                        "phase": phase,
                        "content": msg.content.strip(),
                        "cited_files": cited,
                    }
                    recorded_turns.append(turn_payload)
                    agent_turn_index += 1
                    yield {"event": "turn", "turn": turn_payload}
        else:
            raise
    finally:
        await rex_client.close()
        if nova_client is not rex_client:
            await nova_client.close()

    fixes = _extract_fixes_from_turns(recorded_turns, repo_data)
    yield {"event": "complete", "fixes": fixes}
