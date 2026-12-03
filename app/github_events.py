from dataclasses import dataclass

# İncelemeyi tetikleyen PR olayları:
# opened      -> PR ilk kez açıldı
# synchronize -> PR'a yeni commit push edildi
# reopened    -> kapatılan PR tekrar açıldı
REVIEW_ACTIONS = {"opened", "synchronize", "reopened"}


@dataclass
class PullRequestEvent:
    action: str
    installation_id: int  # Token almak için gerekli (Adım 3)
    repo_full_name: str   # "owner/repo"
    pr_number: int
    title: str
    head_sha: str         # İncelenen son commit
    changed_lines: int    # Eklenen + silinen satır (500 satır sınırı için)
    base_sha: str = ""    # PR'ın hedef dalındaki commit: RAG bu hali indeksler


def parse_pull_request_event(payload: dict) -> PullRequestEvent:
    pr = payload["pull_request"]
    return PullRequestEvent(
        action=payload["action"],
        installation_id=payload["installation"]["id"],
        repo_full_name=payload["repository"]["full_name"],
        pr_number=pr["number"],
        title=pr["title"],
        head_sha=pr["head"]["sha"],
        changed_lines=pr["additions"] + pr["deletions"],
        base_sha=pr["base"]["sha"],
    )
