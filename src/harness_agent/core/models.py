"""Data models and schemas for Harness Agent."""

from __future__ import annotations

import time
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator


class AgyConfig(BaseModel):
    """Configuration options passed to the agy CLI."""

    executable_path: str = Field(default="agy", description="Path to agy executable or binary name")
    model: Optional[str] = Field(default=None, description="Model to use for the CLI session")
    effort: Optional[str] = Field(
        default=None, description="Reasoning effort: low, medium, high, max"
    )
    mode: Optional[str] = Field(
        default=None, description="Agent execution mode (accept-edits, plan)"
    )
    dangerously_skip_permissions: bool = Field(
        default=True, description="Auto-approve tool permission requests without prompting"
    )
    sandbox: bool = Field(default=False, description="Run in a sandbox with terminal restrictions")
    output_format: str = Field(
        default="stream-json", description="Output format for print mode (text, json, stream-json)"
    )
    timeout_seconds: Optional[int] = Field(
        default=120, description="Command execution timeout in seconds"
    )
    extra_flags: List[str] = Field(
        default_factory=list, description="Additional CLI flags to append to agy invocation"
    )
    auto_log: bool = Field(
        default=True,
        description="Automatically record single-run execution metrics to log.csv",
    )
    lifecycle_state: Optional[AgentLifecycleState] = Field(
        default=None,
        description="Current lifecycle state of the agent for tool gating",
    )


class TaskCheck(BaseModel):
    """Evaluation check to run after a task finishes."""

    type: str = Field(
        ...,
        description="Type of check: 'file_exists', 'text_match', 'command_exit_zero'",
    )
    target: str = Field(..., description="Target path, regex pattern, or command string")
    expected: Optional[Any] = Field(
        default=None, description="Expected value or outcome (optional)"
    )


class Task(BaseModel):
    """Definition of an evaluation task to run through agy CLI."""

    id: str = Field(..., description="Unique task identifier")
    name: str = Field(..., description="Human-readable task name")
    prompt: str = Field(..., description="Instruction or prompt sent to agy CLI")
    description: Optional[str] = Field(default=None, description="Detailed task description")
    workspace_dir: Optional[str] = Field(
        default=None, description="Working directory for the agent execution"
    )
    checks: List[TaskCheck] = Field(
        default_factory=list, description="Evaluation checks to validate success"
    )
    timeout_seconds: Optional[int] = Field(
        default=None, description="Optional override timeout for this specific task"
    )
    tags: List[str] = Field(default_factory=list, description="Categorization tags")


class ToolCallRecord(BaseModel):
    """Record of a tool call executed during an agy turn."""

    name: str = Field(..., description="Name of the tool executed")
    args: Dict[str, Any] = Field(default_factory=dict, description="Arguments passed to tool")
    output: Optional[str] = Field(default=None, description="Tool execution result")


class AgentLifecycleState(str, Enum):
    """Deterministic agent lifecycle states for dynamic tool gating."""

    ROLE_SELECTION = "role_selection"
    DISCOVERY = "discovery"
    PLANNING = "planning"
    PLAN_REVIEW = "plan_review"
    EXECUTION = "execution"
    VALIDATING = "validating"
    CRITIC_GATE = "critic_gate"
    COMPLETED = "completed"
    FAILED = "failed"

    @classmethod
    def _missing_(cls, value: object):
        if isinstance(value, str):
            normalized = value.replace("-", "_").lower()
            for member in cls:
                if member.value == normalized:
                    return member
        return super()._missing_(value)


# Mapping of agent lifecycle states to allowed tools
STATE_TOOL_ALLOWLIST: Dict[AgentLifecycleState, List[str]] = {
    AgentLifecycleState.ROLE_SELECTION: [
        "view_file",
        "read_file",
        "ask_question",
        "write_to_file",
        "write_file",
    ],
    AgentLifecycleState.DISCOVERY: [
        "view_file",
        "read_file",
        "search_web",
        "read_url_content",
        "ask_question",
        "write_to_file",  # Scoped strictly to .ai/context/** and .ai/plans/**
        "write_file",  # Scoped strictly to .ai/context/** and .ai/plans/**
    ],
    AgentLifecycleState.PLANNING: [
        "view_file",
        "read_file",
        "search_web",
        "read_url_content",
        "ask_question",
        "write_to_file",  # Scoped strictly to .ai/plans/** by pre-tool hooks
        "write_file",  # Scoped strictly to .ai/plans/** by pre-tool hooks
    ],
    AgentLifecycleState.PLAN_REVIEW: [
        "view_file",
        "read_file",
        "search_web",
        "read_url_content",
        "ask_question",
    ],
    AgentLifecycleState.EXECUTION: [
        # In execution, tools are governed by the worker's AgentRole allowlist
        "view_file",
        "read_file",
        "replace_file_content",
        "write_to_file",
        "write_file",
        "apply_patch",
        "multi_replace_file_content",
        "run_command",
        "manage_task",
        "ask_question",
        "search_web",
        "read_url_content",
    ],
    AgentLifecycleState.VALIDATING: [
        "view_file",
        "read_file",
        "run_command",
        "ask_question",
    ],
    AgentLifecycleState.CRITIC_GATE: [
        "view_file",
        "read_file",
        "read_url_content",
        "search_web",
        "ask_question",
    ],
    AgentLifecycleState.COMPLETED: [
        "view_file",
        "read_file",
        "ask_question",
    ],
    AgentLifecycleState.FAILED: [
        "view_file",
        "read_file",
        "ask_question",
    ],
}


class AgentRole(str, Enum):
    """Specialized roles for worker agents in the orchestrator architecture."""

    ORCHESTRATOR = "orchestrator"
    CODER = "coder"
    TESTER = "tester"
    REVIEWER = "reviewer"
    RESEARCHER = "researcher"
    SECURITY_REVIEWER = "security_reviewer"
    PERFORMANCE_REVIEWER = "performance_reviewer"
    REQUIREMENT_REVIEWER = "requirement_reviewer"
    DATABASE = "database"
    BACKEND = "backend"
    FRONTEND = "frontend"
    DEVOPS = "devops"
    AI_ML = "ai_ml"

    @classmethod
    def _missing_(cls, value: object):
        if isinstance(value, str):
            normalized = value.replace("-", "_").lower()
            aliases = {
                "backend_engineer": cls.BACKEND,
                "frontend_engineer": cls.FRONTEND,
                "database_engineer": cls.DATABASE,
                "devops_engineer": cls.DEVOPS,
                "aiml": cls.AI_ML,
                "ai": cls.AI_ML,
                "ml": cls.AI_ML,
            }
            if normalized in aliases:
                return aliases[normalized]
            for member in cls:
                if member.value == normalized:
                    return member
        return super()._missing_(value)


# Role-based tool schema filtering mappings
class RoleContract(BaseModel):
    """Explicit contract binding an agent role to required skills, tools, and model configs."""

    role: AgentRole = Field(..., description="The agent role identifier")
    description: str = Field(..., description="Role definition and operational scope")
    core_skills: List[str] = Field(
        default_factory=list, description="Mandatory baseline skills for this role"
    )
    optional_skills: List[str] = Field(
        default_factory=list, description="Optional domain skills available for activation"
    )
    tool_allowlist: List[str] = Field(
        default_factory=list, description="Permitted tool execution names for this role"
    )
    default_model: Optional[str] = Field(default=None, description="Preferred LLM model name")
    default_effort: Optional[str] = Field(
        default="low", description="Default reasoning effort level"
    )


class RoleSelectionResult(BaseModel):
    """Persisted outcome of the role and skill selection phase."""

    role: AgentRole = Field(..., description="Confirmed worker role")
    confirmed_core_skills: List[str] = Field(
        default_factory=list, description="Activated core skills"
    )
    confirmed_optional_skills: List[str] = Field(
        default_factory=list, description="User-activated optional skills"
    )
    effective_tools: List[str] = Field(
        default_factory=list,
        description="Effective tool allowlist registered for worker",
    )
    timestamp: float = Field(default_factory=time.time, description="Selection epoch timestamp")


ROLE_REGISTRY: Dict[AgentRole, RoleContract] = {
    AgentRole.ORCHESTRATOR: RoleContract(
        role=AgentRole.ORCHESTRATOR,
        description="Coordinates planning, subtask dispatching, and quality gating across workers.",
        core_skills=["sdlc-architecture-planner", "sdlc-subtask-specifier"],
        optional_skills=["sdlc-pretask-checklist", "sdlc-posttask-quality-gate", "herdr-cli"],
        tool_allowlist=[
            "view_file",
            "read_file",
            "write_to_file",
            "write_file",
            "ask_question",
            "schedule",
            "send_message",
            "manage_task",
            "manage_subagents",
            "read_url_content",
            "search_web",
        ],
        default_model=None,
        default_effort="medium",
    ),
    AgentRole.CODER: RoleContract(
        role=AgentRole.CODER,
        description="Implements feature code in isolated worktree using patch tools only.",
        core_skills=["sdlc-clean-code-standards"],
        optional_skills=["sdlc-conventional-commit", "sdlc-code-polish-hygiene"],
        tool_allowlist=[
            "view_file",
            "replace_file_content",
            "write_to_file",
            "apply_patch",
            "multi_replace_file_content",
            "run_command",
            "manage_task",
            "ask_question",
        ],
        default_model="gemini-4-hydrogen-low",
        default_effort="low",
    ),
    AgentRole.TESTER: RoleContract(
        role=AgentRole.TESTER,
        description="Writes unit and integration tests and validates test suite passes.",
        core_skills=["sdlc-test-driven-development"],
        optional_skills=["sdlc-clean-code-standards"],
        tool_allowlist=[
            "view_file",
            "replace_file_content",
            "write_to_file",
            "apply_patch",
            "run_command",
            "manage_task",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.REVIEWER: RoleContract(
        role=AgentRole.REVIEWER,
        description="General adversarial critic evaluating code diffs.",
        core_skills=[],
        optional_skills=["sdlc-clean-code-standards"],
        tool_allowlist=[
            "view_file",
            "read_url_content",
            "search_web",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.SECURITY_REVIEWER: RoleContract(
        role=AgentRole.SECURITY_REVIEWER,
        description=(
            "Read-only critic evaluating git diffs for vulnerabilities, "
            "injections, and leaked secrets."
        ),
        core_skills=["sdlc-security-audit"],
        optional_skills=[],
        tool_allowlist=[
            "view_file",
            "read_url_content",
            "search_web",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.PERFORMANCE_REVIEWER: RoleContract(
        role=AgentRole.PERFORMANCE_REVIEWER,
        description=(
            "Read-only critic evaluating git diffs for complexity, nested loops, "
            "and performance bottlenecks."
        ),
        core_skills=[],
        optional_skills=[],
        tool_allowlist=[
            "view_file",
            "read_url_content",
            "search_web",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.REQUIREMENT_REVIEWER: RoleContract(
        role=AgentRole.REQUIREMENT_REVIEWER,
        description=(
            "Read-only critic verifying git diffs against sub-spec contracts "
            "and acceptance criteria."
        ),
        core_skills=[],
        optional_skills=[],
        tool_allowlist=[
            "view_file",
            "read_url_content",
            "search_web",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.RESEARCHER: RoleContract(
        role=AgentRole.RESEARCHER,
        description=(
            "Explores codebase, dependencies, and architectures; writes blueprints and specs."
        ),
        core_skills=["sdlc-ai-paper-researcher"],
        optional_skills=["sdlc-research-to-subagent-plan"],
        tool_allowlist=[
            "view_file",
            "read_url_content",
            "search_web",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.DATABASE: RoleContract(
        role=AgentRole.DATABASE,
        description="Specialist in database migrations, ORM schemas, and data pipelines.",
        core_skills=["sdlc-clean-code-standards"],
        optional_skills=["sdlc-data-analyst"],
        tool_allowlist=[
            "view_file",
            "replace_file_content",
            "write_to_file",
            "apply_patch",
            "multi_replace_file_content",
            "run_command",
            "manage_task",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.BACKEND: RoleContract(
        role=AgentRole.BACKEND,
        description="Specialist in server architecture, REST endpoints, and backend services.",
        core_skills=["sdlc-api-interface-design", "sdlc-clean-code-standards"],
        optional_skills=["sdlc-test-driven-development"],
        tool_allowlist=[
            "view_file",
            "replace_file_content",
            "write_to_file",
            "apply_patch",
            "multi_replace_file_content",
            "run_command",
            "manage_task",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.FRONTEND: RoleContract(
        role=AgentRole.FRONTEND,
        description="Specialist in client-side UIs, layout, and component state management.",
        core_skills=["sdlc-frontend-ui-engineering"],
        optional_skills=["ui-ux-pro-max"],
        tool_allowlist=[
            "view_file",
            "replace_file_content",
            "write_to_file",
            "apply_patch",
            "multi_replace_file_content",
            "run_command",
            "manage_task",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.DEVOPS: RoleContract(
        role=AgentRole.DEVOPS,
        description=(
            "Specialist in CI/CD pipelines, containerization, and infrastructure deployment."
        ),
        core_skills=["sdlc-clean-code-standards"],
        optional_skills=[],
        tool_allowlist=[
            "view_file",
            "replace_file_content",
            "write_to_file",
            "apply_patch",
            "multi_replace_file_content",
            "run_command",
            "manage_task",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
    AgentRole.AI_ML: RoleContract(
        role=AgentRole.AI_ML,
        description=(
            "Specialist in machine learning models, training scripts, and PyTorch patterns."
        ),
        core_skills=["pytorch-patterns", "sdlc-clean-code-standards"],
        optional_skills=["jupyter-notebook"],
        tool_allowlist=[
            "view_file",
            "replace_file_content",
            "write_to_file",
            "apply_patch",
            "multi_replace_file_content",
            "run_command",
            "manage_task",
            "ask_question",
        ],
        default_model=None,
        default_effort="low",
    ),
}

# Role-based tool schema filtering mappings (derived from ROLE_REGISTRY)
ROLE_TOOL_ALLOWLIST: Dict[AgentRole, List[str]] = {
    role: list(contract.tool_allowlist) for role, contract in ROLE_REGISTRY.items()
}

DOMAIN_PROFILES: Dict[AgentRole, List[str]] = {
    AgentRole.DATABASE: ["migrations/", "models/", "alembic/", "prisma/"],
    AgentRole.BACKEND: ["backend/", "api/", "services/", "routers/"],
    AgentRole.FRONTEND: ["frontend/", "src/components/", "src/pages/", "src/features/"],
    AgentRole.DEVOPS: ["Dockerfile", "docker-compose*", "k8s/", ".github/"],
    AgentRole.AI_ML: ["training/", "models/", "pipelines/", "notebooks/"],
}

# Role default skills mapping (derived from ROLE_REGISTRY core_skills)
ROLE_DEFAULT_SKILLS: Dict[AgentRole, List[str]] = {
    role: list(contract.core_skills)
    for role, contract in ROLE_REGISTRY.items()
    if contract.core_skills
}

# Critic roles share read-only tools
CRITIC_ROLES = {
    AgentRole.REVIEWER,
    AgentRole.SECURITY_REVIEWER,
    AgentRole.PERFORMANCE_REVIEWER,
    AgentRole.REQUIREMENT_REVIEWER,
}


class CriticFeedback(BaseModel):
    """Feedback and evaluation result from an individual adversarial critic."""

    role: AgentRole = Field(..., description="Critic role that produced this feedback")
    critic_name: str = Field(..., description="Name of the critic agent")
    approved: bool = Field(default=True, description="Whether the critic approves the changes")
    issues: List[str] = Field(
        default_factory=list, description="Specific issues or vulnerabilities caught by this critic"
    )
    feedback: str = Field(default="", description="Detailed commentary and recommendations")
    run_result: Optional[RunResult] = Field(
        default=None, description="Raw execution result from the agent runner if executed"
    )


class AggregatedCriticReview(BaseModel):
    """Aggregated feedback from parallel adversarial critics."""

    approved: bool = Field(default=True, description="True only if all critics approve the changes")
    critics_feedback: Dict[str, CriticFeedback] = Field(
        default_factory=dict, description="Feedback indexed by critic role"
    )
    summary: str = Field(
        default="", description="Combined markdown report summarizing feedback from all critics"
    )

    @property
    def security_critic(self) -> Optional[CriticFeedback]:
        return self.critics_feedback.get(AgentRole.SECURITY_REVIEWER.value)

    @property
    def performance_critic(self) -> Optional[CriticFeedback]:
        return self.critics_feedback.get(AgentRole.PERFORMANCE_REVIEWER.value)

    @property
    def requirement_critic(self) -> Optional[CriticFeedback]:
        return self.critics_feedback.get(AgentRole.REQUIREMENT_REVIEWER.value)


class RunResult(BaseModel):
    """Result of running an agy task."""

    task_id: str
    success: bool
    exit_code: int
    duration_seconds: float
    output_text: str = ""
    stderr: str = ""
    raw_events: List[Dict[str, Any]] = Field(default_factory=list)
    tool_calls: List[ToolCallRecord] = Field(default_factory=list)
    check_results: Dict[str, bool] = Field(default_factory=dict)
    error_message: Optional[str] = None
    prompt_tokens: int = Field(default=0, description="Input prompt tokens consumed")
    completion_tokens: int = Field(default=0, description="Output completion tokens generated")
    cached_tokens: int = Field(default=0, description="Cached tokens read from context")
    total_tokens: int = Field(default=0, description="Total tokens consumed (prompt + completion)")
    estimated_cost_usd: float = Field(default=0.0, description="Estimated total run cost in USD")
    critic_review: Optional[AggregatedCriticReview] = None


class EvalReport(BaseModel):
    """Aggregated evaluation report across multiple tasks."""

    suite_name: str
    total_tasks: int
    passed_tasks: int
    failed_tasks: int
    duration_seconds: float
    pass_rate: float
    total_prompt_tokens: int = Field(default=0, description="Aggregated prompt tokens")
    total_completion_tokens: int = Field(default=0, description="Aggregated completion tokens")
    total_cached_tokens: int = Field(default=0, description="Aggregated cached tokens")
    total_tokens: int = Field(default=0, description="Aggregated total tokens")
    total_cost_usd: float = Field(default=0.0, description="Aggregated cost in USD")
    results: List[RunResult] = Field(default_factory=list)


class TaskStatus(str, Enum):
    """Execution status for subtasks handled by the orchestrator."""

    PENDING = "pending"
    RUNNING = "running"
    VALIDATING = "validating"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"


class WorkerAgentConfig(BaseModel):
    """Configuration for a specialized worker agent."""

    role: AgentRole = Field(..., description="Role assigned to this worker")
    name: str = Field(..., description="Identifier name of the worker agent")
    model: Optional[str] = Field(default=None, description="Model to use (e.g. gemini-2.5-pro)")
    effort: Optional[str] = Field(default=None, description="Reasoning effort level")
    system_prompt: Optional[str] = Field(
        default=None, description="Custom system prompt or role guidance"
    )
    extra_flags: List[str] = Field(default_factory=list, description="Extra agy CLI flags")
    allowed_tools: Optional[List[str]] = Field(
        default=None, description="Permitted tools under tool-locking policy"
    )
    disallowed_tools: List[str] = Field(
        default_factory=list, description="Forbidden tools under tool-locking policy"
    )
    enforce_patch_only: bool = Field(
        default=False, description="Enforce 'Patch, never regenerate' rule for file modifications"
    )


class CriticalityLevel(str, Enum):
    """Criticality / priority level for a subtask in the SDLC workflow."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RiskLevel(str, Enum):
    """Assessed risk level for code implementation or changes."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SpecStatus(str, Enum):
    """Lifecycle status for a technical subtask specification (sub-spec)."""

    DRAFT = "draft"
    REVIEWED = "reviewed"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    TESTING = "testing"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class FunctionSpec(BaseModel):
    """Specification of a function or method to be implemented."""

    name: str = Field(..., description="Function or method name")
    signature: str = Field(..., description="Complete python signature including type annotations")
    description: Optional[str] = Field(default=None, description="Detailed docstring or behavior")
    parameters: Dict[str, str] = Field(
        default_factory=dict, description="Parameter names mapped to their types/constraints"
    )
    return_type: str = Field(default="None", description="Expected return type annotation")
    raises: List[str] = Field(
        default_factory=list, description="Exceptions that the function is expected to raise"
    )


class TestCaseSpec(BaseModel):
    """Specification of a required test case to validate the implementation."""

    __test__ = False

    id: str = Field(..., description="Unique test case identifier (e.g. TC-01)")
    description: str = Field(..., description="Scenario and objective of the test")
    input_data: Dict[str, Any] = Field(
        default_factory=dict, description="Sample inputs or invocation parameters"
    )
    expected_output: Optional[Any] = Field(
        default=None, description="Expected return value or system state"
    )
    expected_exception: Optional[str] = Field(
        default=None, description="Expected exception class name if testing error path"
    )


class UntrustedSource(BaseModel):
    """External untrusted source (web page, PDF, issue, file) to be safely injected."""

    content: str = Field(..., description="Raw external text content")
    source_type: str = Field(
        default="web", description="Type of source: web, pdf, issue, file, etc."
    )
    source_id: Optional[str] = Field(default=None, description="Identifier, URL, or filepath")
    warning_instruction: Optional[str] = Field(
        default=None, description="Custom instruction override"
    )


class SubSpec(BaseModel):
    """Comprehensive technical specification for a subtask prior to execution."""

    criticality: CriticalityLevel = Field(
        default=CriticalityLevel.HIGH, description="Importance level of the subtask"
    )
    risk_level: RiskLevel = Field(
        default=RiskLevel.LOW, description="Assessed implementation risk level"
    )
    blast_radius: Optional[str] = Field(
        default=None, description="Scope of files, modules, or APIs affected"
    )
    risk_mitigation: Optional[str] = Field(
        default=None, description="Measures to avoid regressions or handle failures"
    )
    status: SpecStatus = Field(
        default=SpecStatus.APPROVED, description="Current lifecycle state of the spec"
    )
    functions: List[FunctionSpec] = Field(
        default_factory=list, description="Function / interface specifications to implement"
    )
    test_cases: List[TestCaseSpec] = Field(
        default_factory=list, description="Test cases required to achieve 100% pass rate"
    )
    acceptance_criteria: List[str] = Field(
        default_factory=list, description="SDLC quality gate criteria to satisfy"
    )


class SubTask(BaseModel):
    """A decomposed subtask to be executed by a designated worker agent."""

    id: str = Field(..., description="Unique subtask identifier")
    plan_id: Optional[str] = Field(
        default=None, description="Identifier of the parent orchestration plan"
    )
    name: str = Field(..., description="Human-readable subtask name")
    role: AgentRole = Field(
        default=AgentRole.CODER, description="Worker role responsible for this subtask"
    )
    instruction: str = Field(..., description="Detailed instructions for the worker agent")
    description: Optional[str] = Field(default=None, description="Detailed background or context")
    workspace_dir: Optional[str] = Field(
        default=None, description="Working directory for execution"
    )
    depends_on: List[str] = Field(
        default_factory=list, description="IDs of tasks that must complete before this starts"
    )
    checks: List[TaskCheck] = Field(
        default_factory=list, description="Validation checks to run after subtask finishes"
    )
    timeout_seconds: Optional[int] = Field(
        default=None, description="Override timeout for this subtask"
    )
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="Current execution state")
    spec: Optional[SubSpec] = Field(
        default=None, description="Detailed SDLC technical specification (sub-spec)"
    )
    allowed_tools: Optional[List[str]] = Field(
        default=None, description="Override allowed tools for this subtask"
    )
    disallowed_tools: List[str] = Field(
        default_factory=list, description="Override disallowed tools for this subtask"
    )
    enforce_patch_only: Optional[bool] = Field(
        default=None, description="Override patch-only enforcement for this subtask"
    )
    tags: List[str] = Field(default_factory=list, description="Tags for categorization")
    plan_file: Optional[str] = Field(
        default=None,
        description=(
            "Path to detailed subtask plan file (e.g. .ai/plans/subtasks/YYYY-MM-DD/subtask_1.md)"
        ),
    )
    plan_content: Optional[str] = Field(
        default=None,
        description="Explicit plan markdown content for this subtask",
    )
    interface_files: List[str] = Field(
        default_factory=list,
        description="Specific interface or schema files relevant to this task (e.g. models.py)",
    )
    interface_contents: Dict[str, str] = Field(
        default_factory=dict,
        description="In-memory interface file contents mapping path to code content",
    )
    external_sources: List[UntrustedSource] = Field(
        default_factory=list,
        description="Untrusted external sources (web pages, PDFs, issues) to inject into context",
    )
    target_paths: List[str] = Field(
        default_factory=list,
        description="File-scope boundary enforcement (directories or file globs)",
    )
    input_artifacts: List[str] = Field(
        default_factory=list,
        description="Files or schemas required by this task as input",
    )
    output_artifacts: List[str] = Field(
        default_factory=list,
        description="Files or contracts produced by this subtask (e.g., schema.sql, openapi.json)",
    )
    injected_context: List[str] = Field(
        default_factory=list,
        description="Artifact files consumed from upstream dependencies",
    )

    @model_validator(mode="before")
    @classmethod
    def _sync_input_artifacts(cls, data: Any) -> Any:
        if isinstance(data, dict):
            inp = data.get("input_artifacts")
            inj = data.get("injected_context")
            if inp is not None and inj is None:
                data["injected_context"] = list(inp)
            elif inj is not None and inp is None:
                data["input_artifacts"] = list(inj)
        return data


class ContractFreezeManifest(BaseModel):
    """Manifest of frozen interfaces before parallel task execution."""

    plan_id: str
    frozen_at_commit: Optional[str] = None
    contract_files: List[str] = Field(default_factory=list)
    target_tasks: List[str] = Field(default_factory=list)
    locked: bool = Field(default=True)


class ParallelExecutionConfig(BaseModel):
    """Concurrency and scheduling settings for orchestration."""

    max_workers: int = Field(default=3, ge=1, le=8, description="Maximum concurrent worker agents")
    worktree_base_dir: str = Field(default=".worktrees/agent")
    enable_contract_freeze: bool = Field(default=True)


class OrchestrationPlan(BaseModel):
    """A master plan consisting of subtasks and worker configurations to achieve a goal."""

    plan_id: str = Field(..., description="Unique identifier for the orchestration plan")
    goal: str = Field(..., description="Overall goal or objective to be achieved")
    parallel_config: ParallelExecutionConfig = Field(default_factory=ParallelExecutionConfig)
    tasks: List[SubTask] = Field(
        default_factory=list, description="List of subtasks in the execution graph"
    )
    workers: Dict[str, WorkerAgentConfig] = Field(
        default_factory=dict, description="Worker configurations keyed by role or worker name"
    )
    stop_on_failure: bool = Field(
        default=True, description="Whether to abort remaining dependent tasks if a subtask fails"
    )
    enable_adversarial_critics: bool = Field(
        default=False,
        description=(
            "Whether to automatically dispatch parallel adversarial critics when Coder completes"
        ),
    )
    lazy_context: bool = Field(
        default=True,
        description="Enable lazy context loading: pass only assigned subtask spec and interfaces",
    )

    def model_post_init(self, __context: Any) -> None:
        super().model_post_init(__context)
        for task in self.tasks:
            if not task.plan_id and self.plan_id:
                task.plan_id = self.plan_id


class OrchestrationResult(BaseModel):
    """Outcome of an orchestration run with detailed status per subtask."""

    plan_id: str
    goal: str
    success: bool
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    duration_seconds: float
    task_results: Dict[str, RunResult] = Field(default_factory=dict)
    task_statuses: Dict[str, TaskStatus] = Field(default_factory=dict)
    critic_reviews: Dict[str, AggregatedCriticReview] = Field(
        default_factory=dict, description="Critic reviews indexed by subtask id"
    )
    summary: str = ""


class DirectoryLayoutSpec(BaseModel):
    """Mandatory directory layout specification for repository structure."""

    src_dir: str = Field(default="src", description="Source code root directory")
    tests_unit_dir: str = Field(default="tests/unit", description="Unit tests directory")
    tests_integration_dir: str = Field(
        default="tests/integration", description="Integration tests directory"
    )
    docs_dir: Optional[str] = Field(default="docs", description="Documentation directory")
    additional_dirs: List[str] = Field(
        default_factory=list, description="Additional top-level directories"
    )


class TechStackSpec(BaseModel):
    """Technology stack constraints and requirements."""

    primary_language: str = Field(default="python", description="Primary programming language")
    language_version: Optional[str] = Field(
        default=">=3.10", description="Target language version or runtime"
    )
    frameworks: List[str] = Field(
        default_factory=list, description="Target frameworks (e.g., FastAPI, Click, PyTorch)"
    )
    persistence: Optional[str] = Field(
        default=None, description="Database or storage layer (e.g., SQLite, PostgreSQL)"
    )
    vector_db: Optional[str] = Field(
        default=None, description="Vector database engine if applicable (e.g., Chroma, Qdrant)"
    )
    api_protocols: List[str] = Field(
        default_factory=list, description="Communication protocols (e.g., REST, gRPC, CLI)"
    )


class ArchitectureSpec(BaseModel):
    """Complete architecture specification produced during the discovery interview gate."""

    project_name: str = Field(..., description="Project name")
    description: str = Field(..., description="Brief project architectural overview")
    layout: DirectoryLayoutSpec = Field(
        default_factory=DirectoryLayoutSpec, description="Repository directory layout contract"
    )
    tech_stack: TechStackSpec = Field(
        default_factory=TechStackSpec, description="Technology stack definitions"
    )
    coding_standards: List[str] = Field(
        default_factory=lambda: [
            "100% type safety with mypy/pyright strictness",
            "Tests strictly segregated into tests/unit and tests/integration",
            "Patch, never regenerate existing files",
        ],
        description="Core architectural and coding standards",
    )
    approved: bool = Field(
        default=False, description="Flag indicating if the human user has approved the blueprint"
    )
    created_at: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat(),
        description="ISO timestamp of blueprint creation",
    )

    def to_markdown_blueprint(self) -> str:
        """Render the specification as a clean Markdown architecture blueprint."""
        lines = [
            f"# Architecture Blueprint: {self.project_name}",
            "",
            "## 1. Overview",
            self.description,
            "",
            "## 2. Directory Layout Contract",
            f"- **Source Directory:** `{self.layout.src_dir}`",
            f"- **Unit Tests:** `{self.layout.tests_unit_dir}`",
            f"- **Integration Tests:** `{self.layout.tests_integration_dir}`",
        ]
        if self.layout.docs_dir:
            lines.append(f"- **Documentation:** `{self.layout.docs_dir}`")
        if self.layout.additional_dirs:
            dirs_str = ", ".join(f"`{d}`" for d in self.layout.additional_dirs)
            lines.append(f"- **Additional Directories:** {dirs_str}")

        lang_ver = self.tech_stack.language_version or "unspecified"
        lines.extend(
            [
                "",
                "## 3. Technology Stack",
                f"- **Primary Language:** {self.tech_stack.primary_language} ({lang_ver})",
            ]
        )
        if self.tech_stack.frameworks:
            frameworks_str = ", ".join(self.tech_stack.frameworks)
            lines.append(f"- **Frameworks:** {frameworks_str}")
        if self.tech_stack.persistence:
            lines.append(f"- **Persistence / Storage:** {self.tech_stack.persistence}")
        if self.tech_stack.vector_db:
            lines.append(f"- **Vector Database:** {self.tech_stack.vector_db}")
        if self.tech_stack.api_protocols:
            protocols_str = ", ".join(self.tech_stack.api_protocols)
            lines.append(f"- **Communication Protocols:** {protocols_str}")

        lines.extend(
            [
                "",
                "## 4. Coding & Architecture Standards",
            ]
        )
        for standard in self.coding_standards:
            lines.append(f"- {standard}")

        lines.extend(
            [
                "",
                "## 5. Specification Status",
                f"- **Approved:** {'Yes' if self.approved else 'Pending User Approval'}",
                f"- **Created At:** {self.created_at}",
                "",
            ]
        )
        return "\n".join(lines)


RunResult.model_rebuild()
CriticFeedback.model_rebuild()
AggregatedCriticReview.model_rebuild()
OrchestrationResult.model_rebuild()
ArchitectureSpec.model_rebuild()
