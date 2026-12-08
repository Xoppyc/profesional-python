"""Parallel portfolio analytics and cProfile benchmarking (Lab 9)."""

import cProfile
import io
import pstats
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from bank_account_service.schemas import ParallelAnalyticsResult


@dataclass(slots=True, frozen=True)
class ChunkSummary:
    count: int
    total_balance: float
    max_account: str | None
    max_balance: float


def _summarize_chunk(chunk: list[tuple[str, float]]) -> ChunkSummary:
    if not chunk:
        return ChunkSummary(count=0, total_balance=0.0, max_account=None, max_balance=0.0)
    total_balance = sum(bal for _, bal in chunk)
    max_account, max_balance = max(chunk, key=lambda item: item[1])
    return ChunkSummary(
        count=len(chunk),
        total_balance=total_balance,
        max_account=max_account,
        max_balance=max_balance,
    )


def compute_parallel_analytics(
    accounts: list[tuple[str, float]],
    workers: int = 4,
) -> ParallelAnalyticsResult:
    """Partition account balances across worker threads and aggregate totals."""
    started = time.perf_counter()
    if not accounts:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return ParallelAnalyticsResult(
            total_accounts=0,
            total_balance=0.0,
            average_balance=0.0,
            max_balance_account=None,
            workers_used=1,
            elapsed_ms=round(elapsed_ms, 3),
        )

    effective_workers = max(1, min(workers, len(accounts)))
    chunk_size = (len(accounts) + effective_workers - 1) // effective_workers
    chunks = [accounts[i : i + chunk_size] for i in range(0, len(accounts), chunk_size)]

    if effective_workers == 1:
        summaries = [_summarize_chunk(chunks[0])]
    else:
        with ThreadPoolExecutor(max_workers=effective_workers) as pool:
            summaries = list(pool.map(_summarize_chunk, chunks))

    total_accounts = sum(s.count for s in summaries)
    total_balance = round(sum(s.total_balance for s in summaries), 2)
    richest = max(summaries, key=lambda s: s.max_balance)
    elapsed_ms = (time.perf_counter() - started) * 1000.0

    return ParallelAnalyticsResult(
        total_accounts=total_accounts,
        total_balance=total_balance,
        average_balance=round(total_balance / total_accounts, 2),
        max_balance_account=richest.max_account,
        workers_used=effective_workers,
        elapsed_ms=round(elapsed_ms, 3),
    )


def profile_analytics(
    sample_size: int = 10_000,
    workers: int = 4,
) -> tuple[ParallelAnalyticsResult, str]:
    """Profile parallel analytics on synthetic accounts and return top cProfile lines."""
    synthetic = [(f"UA{i:010d}", float(100 + (i * 97) % 50_000)) for i in range(sample_size)]
    profiler = cProfile.Profile()
    profiler.enable()
    result = compute_parallel_analytics(synthetic, workers=workers)
    profiler.disable()

    stream = io.StringIO()
    stats = pstats.Stats(profiler, stream=stream).sort_stats("cumulative")
    stats.print_stats(10)
    return result, stream.getvalue()
