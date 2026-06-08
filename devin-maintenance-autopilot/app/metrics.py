"""Aggregate task records into leadership-facing metrics."""

from __future__ import annotations

from sqlmodel import Session, select

from .models import Task, TaskStatus
from .schemas import MetricsOut


def compute_metrics(db: Session) -> MetricsOut:
    tasks: list[Task] = list(db.exec(select(Task)).all())
    total = len(tasks)

    counts = {status: 0 for status in TaskStatus}
    for task in tasks:
        counts[task.status] += 1

    completed = counts[TaskStatus.completed]
    failed = counts[TaskStatus.failed]
    needs_human = counts[TaskStatus.needs_human]

    # Success rate is measured over *settled* outcomes (completed/failed/
    # needs_human). In-flight work doesn't penalise the rate.
    settled = completed + failed + needs_human
    success_rate = round(completed / settled, 4) if settled else 0.0

    open_prs = sum(
        1 for t in tasks if t.pr_url and t.status == TaskStatus.completed
    )

    durations = [
        (t.completed_at - t.started_at).total_seconds() / 60.0
        for t in tasks
        if t.started_at and t.completed_at
    ]
    avg_duration = round(sum(durations) / len(durations), 2) if durations else 0.0

    return MetricsOut(
        total_tasks=total,
        queued=counts[TaskStatus.queued],
        started=counts[TaskStatus.started],
        in_progress=counts[TaskStatus.in_progress],
        completed=completed,
        failed=failed,
        needs_human=needs_human,
        success_rate=success_rate,
        open_prs=open_prs,
        average_duration_minutes=avg_duration,
        simulated_tasks=sum(1 for t in tasks if t.simulated),
    )
