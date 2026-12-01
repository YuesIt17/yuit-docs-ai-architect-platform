"""Aggregate API routers into a single APIRouter."""

from __future__ import annotations

from fastapi import APIRouter

from kp.api import agent_runs, agents, auth, chat, health, jobs, llm, products, vision

router = APIRouter()
router.include_router(auth.router)
router.include_router(health.router)
router.include_router(llm.router)
router.include_router(agents.router)
router.include_router(agent_runs.router)
router.include_router(products.router)
router.include_router(chat.router)
router.include_router(vision.router)
router.include_router(jobs.router)
