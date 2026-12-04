from typing import List, Literal, Optional
from pydantic import BaseModel, Field


AgentId = Literal["rex", "nova"]
BattlePhase = Literal["opening_roast", "crossfire", "real_fixes"]


class StartBattleRequest(BaseModel):
    repo_url: str = Field(..., min_length=3, description="GitHub repo URL or owner/repo slug")
    submitted_by: str = Field(default="Anonymous Dev", max_length=60)
    queue_item_id: Optional[int] = None
    llm_api_key: Optional[str] = Field(default=None, description="Optional runtime API key override")
    llm_base_url: Optional[str] = Field(default=None, description="Optional runtime OpenAI-compatible base URL")
    llm_model: Optional[str] = Field(default=None, description="Optional runtime model name")


class QueueSubmitRequest(BaseModel):
    repo_url: str = Field(..., min_length=3)
    submitted_by: str = Field(default="Audience Member", max_length=60)
    pitch: str = Field(default="", max_length=240, description="Why the audience should roast this repo")


class WinnerVoteRequest(BaseModel):
    agent: AgentId
    voter_id: Optional[str] = None


class TurnVoteRequest(BaseModel):
    reaction: Literal["fire", "skull", "clap"] = "fire"


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2500)
    agent: AgentId = "rex"


class CodeFixItem(BaseModel):
    id: str
    agent: AgentId
    file_path: str
    title: str
    severity: Literal["critical", "high", "medium"] = "high"
    explanation: str
    before_code: str
    after_code: str


class BattleTurn(BaseModel):
    id: int
    battle_id: str
    turn_index: int
    agent: AgentId
    agent_name: str
    agent_title: str
    phase: BattlePhase
    content: str
    cited_files: List[str] = Field(default_factory=list)
    roast_votes: int = 0
    created_at: str


class RepoFinding(BaseModel):
    file_path: str
    line: int
    category: str
    severity: Literal["critical", "high", "medium", "info"]
    snippet: str
    detail: str


class RepoProfile(BaseModel):
    owner: str
    repo: str
    full_name: str
    html_url: str
    description: str
    language: str
    stars: int
    forks: int
    open_issues: int
    analyzed_files: List[str]
    total_lines_scanned: int
    source_mode: Literal["github_api", "demo_fallback"]
    findings: List[RepoFinding] = Field(default_factory=list)


class BattleDetail(BaseModel):
    id: str
    repo_url: str
    repo_full_name: str
    submitted_by: str
    status: Literal["running", "completed", "failed"]
    engine_mode: str
    repo_profile: RepoProfile
    turns: List[BattleTurn] = Field(default_factory=list)
    fixes: List[CodeFixItem] = Field(default_factory=list)
    votes_rex: int = 0
    votes_nova: int = 0
    total_line_votes: int = 0
    created_at: str
    completed_at: Optional[str] = None


class BattleSummary(BaseModel):
    id: str
    repo_full_name: str
    repo_url: str
    submitted_by: str
    language: str
    stars: int
    status: str
    engine_mode: str
    votes_rex: int
    votes_nova: int
    total_line_votes: int
    top_roast_excerpt: str = ""
    created_at: str


class QueueItem(BaseModel):
    id: int
    repo_url: str
    repo_full_name: str
    submitted_by: str
    pitch: str
    upvotes: int
    status: Literal["queued", "battling", "roasted"]
    battle_id: Optional[str] = None
    created_at: str


class LeaderboardResponse(BaseModel):
    rex_wins: int
    nova_wins: int
    ties: int
    total_battles: int
    total_votes: int
    battles: List[BattleSummary]
    top_turns: List[dict]
