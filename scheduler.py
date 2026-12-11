"""Automated Task Scheduler module using the `schedule` library (Task 09)."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

import schedule

from studio_logger import setup_logger


class SchedulerError(Exception):
    """Raised when scheduler configuration or startup fails."""


@dataclass
class ScheduledExecutionRecord:
    """Represents one completed or failed scheduled task run."""

    timestamp: str
    task_name: str
    status: str
    details: str


class TaskSchedulerManager:
    """Manages scheduled scraping/automation jobs in a background thread."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or setup_logger("WebScrapingStudio.scheduler")
        self._scheduler = schedule.Scheduler()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._tasks: dict[str, Callable[[], str]] = {}
        self._history: list[ScheduledExecutionRecord] = []
        self._lock = threading.Lock()
        self.latest_execution_time: str = "Never"
        self.active_task_name: str | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def register_task(self, name: str, fn: Callable[[], str]) -> None:
        """Register an existing scraping/automation task callable."""
        self._tasks[name] = fn

    def available_tasks(self) -> list[str]:
        """Return registered task names."""
        return list(self._tasks.keys())

    def get_history(self) -> list[ScheduledExecutionRecord]:
        with self._lock:
            return list(self._history)

    def start(
        self,
        task_name: str,
        interval_minutes: float,
        run_immediately: bool = False,
        on_execution: Callable[[ScheduledExecutionRecord], None] | None = None,
    ) -> None:
        """Start running the selected task every `interval_minutes` in a background thread."""
        if self.is_running:
            raise SchedulerError("Scheduler is already running.")
        if task_name not in self._tasks:
            raise SchedulerError(f"Unknown task selected: {task_name}")
        if interval_minutes <= 0:
            raise SchedulerError("Interval in minutes must be greater than 0.")

        task_fn = self._tasks[task_name]
        self._scheduler.clear()
        self._stop_event.clear()
        self.active_task_name = task_name

        def _job_wrapper() -> None:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            try:
                self.logger.info("Scheduled execution started: %s", task_name)
                summary = task_fn()
                record = ScheduledExecutionRecord(
                    timestamp=now_str,
                    task_name=task_name,
                    status="SUCCESS",
                    details=summary or "Task completed.",
                )
                self.logger.info("Scheduled execution succeeded: %s | %s", task_name, summary)
            except Exception as exc:
                record = ScheduledExecutionRecord(
                    timestamp=now_str,
                    task_name=task_name,
                    status="FAILED",
                    details=str(exc),
                )
                self.logger.exception("Scheduled execution failed for %s", task_name)

            with self._lock:
                self.latest_execution_time = now_str
                self._history.append(record)
            if on_execution:
                on_execution(record)

        self._scheduler.every(interval_minutes).minutes.do(_job_wrapper)

        def _loop() -> None:
            if run_immediately and not self._stop_event.is_set():
                _job_wrapper()
            while not self._stop_event.is_set():
                self._scheduler.run_pending()
                if self._stop_event.wait(0.5):
                    break

        self._thread = threading.Thread(
            target=_loop, name="TaskSchedulerThread", daemon=True
        )
        self._thread.start()
        self.logger.info(
            "Scheduler started: task='%s', interval=%.2f minute(s)",
            task_name,
            interval_minutes,
        )

    def stop(self) -> None:
        """Stop the scheduler thread safely and clear scheduled jobs."""
        self._stop_event.set()
        self._scheduler.clear()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        self._thread = None
        self.active_task_name = None
        self.logger.info("Scheduler stopped safely.")
