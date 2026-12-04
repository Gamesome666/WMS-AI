"""Pydantic 请求/响应模型。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    sessionId: str | None = Field(default=None, description="会话ID，为空则新建")
    userId: int = Field(default=1, description="用户ID")
    username: str | None = Field(default=None, description="用户名")
    question: str = Field(default="", description="用户提问")


class SessionCreate(BaseModel):
    userId: int = 1
    username: str | None = None
    title: str | None = None


class SessionItem(BaseModel):
    sessionId: str
    title: str
    username: str | None = None
    messageCount: int = 0
    status: int = 1
    createTime: str | None = None
    updateTime: str | None = None


class SessionCreated(BaseModel):
    sessionId: str
    title: str


class TeamTool(BaseModel):
    name: str
    label: str
    description: str


class TeamAgent(BaseModel):
    key: str
    label: str
    role: str
    description: str
    tools: list[TeamTool] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    model: str
    db: str


class ErrorFrame(BaseModel):
    message: str


class StepFrame(BaseModel):
    stepNo: int
    stepType: str
    agentName: str | None = None
    agentLabel: str | None = None
    toolName: str | None = None
    status: str = "running"
    title: str | None = None
    input: Any | None = None
    summary: str | None = None
    durationMs: int = 0
