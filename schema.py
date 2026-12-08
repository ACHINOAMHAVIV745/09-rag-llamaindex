from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator

# ---------- What the LLM extracts from each section ----------

class Decision(BaseModel):
    """A technical decision that was made in the project."""
    title: str = Field(description="Short title of the decision, e.g. 'Database choice'")
    summary: str = Field(description="One sentence: what was decided and why")
    tags: list[str] = Field(description="1-3 lowercase topic tags, e.g. ['db', 'architecture']")
    date: Optional[str] = Field(None, description="Decision date as YYYY-MM-DD, only if written in the text")
    supersedes: Optional[str] = Field(None, description="What older decision this one replaces, only if the text says so")


class Rule(BaseModel):
    """A rule or guideline that developers must follow."""
    rule: str = Field(description="The rule itself, in one sentence")
    scope: Literal["ui", "backend", "db", "general"] = Field(description="Which part of the system it applies to")
    notes: Optional[str] = Field(None, description="Exceptions or extra details, if any")
    date: Optional[str] = Field(None, description="Date the rule was set, YYYY-MM-DD, only if written in the text")
    @field_validator("scope", mode="before")
    @classmethod
    def lowercase(cls, v):
        return v.lower() if isinstance(v, str) else v


class Warning(BaseModel):
    """Something sensitive, fragile or 'do not touch'."""
    area: str = Field(description="Component, file or area, e.g. 'auth middleware'")
    message: str = Field(description="What must not be done / what is risky")
    severity: Literal["low", "medium", "high"]
    date: Optional[str] = Field(None, description="Date it was marked, YYYY-MM-DD, only if written in the text")
    @field_validator("severity", mode="before")
    @classmethod
    def lowercase(cls, v):
        return v.lower() if isinstance(v, str) else v

class ExtractedItems(BaseModel):
    """All items found in one documentation section. Lists may be empty."""
    decisions: list[Decision] = Field(default_factory=list)
    rules: list[Rule] = Field(default_factory=list)
    warnings: list[Warning] = Field(default_factory=list)



# ---------- The query the LLM builds for the structured store ----------

class StructuredQuery(BaseModel):
    """A query over the extracted items (decisions / rules / warnings)."""
    item_type: Literal["decisions", "rules", "warnings", "all"] = Field(
        description="Which kind of items the user asks about"
    )
    keyword: Optional[str] = Field(
        None, description="One English topic keyword to filter by, e.g. 'rtl', 'db', 'auth'. Null for no topic filter"
    )
    severity: Optional[Literal["low", "medium", "high"]] = Field(
        None, description="Only for warnings: filter by severity"
    )
    scope: Optional[Literal["ui", "backend", "db", "general"]] = Field(
        None, description="Only for rules: filter by scope"
    )
    since_days: Optional[int] = Field(
        None, description="Only items from the last N days, e.g. 7 for 'last week', 30 for 'last month'"
    )
    latest_only: bool = Field(
        False, description="True if the user asks for the current / latest / most up-to-date version"
    )
    @field_validator("item_type", "severity", "scope", mode="before")
    @classmethod
    def lowercase(cls, v):
        return v.lower() if isinstance(v, str) else v