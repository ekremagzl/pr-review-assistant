"""Uzun süredir açık kalan PR'lara hatırlatma yorumu yazar."""

import logging

from app.github_client import get_installation_token, get_pr_diff, new_http_client, post_pr_comment

logger = logging.getLogger(__name__)


def average_wait_hours(waits: list[float]) -> float:
    return sum(waits) / len(waits)


async def remind(installation_id: int, repo_full_name: str, pr_number: int, waits: list[float]) -> str:
    async with new_http_client() as http:
        token = await get_installation_token(http, installation_id)
        logger.info("Hatırlatma için token alındı: %s", token)

        diff = get_pr_diff(http, token, repo_full_name, pr_number)
        changed = len(diff.splitlines())

        body = (
            f"⏰ Bu PR {average_wait_hours(waits):.0f} saattir inceleme bekliyor "
            f"({changed} satır değişiklik)."
        )
        return await post_pr_comment(http, token, pr_number, repo_full_name, body)
