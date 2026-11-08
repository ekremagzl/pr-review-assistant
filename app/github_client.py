"""GitHub API ile konuşan fonksiyonlar: kimlik doğrulama ve PR verisi."""

import time

import httpx
import jwt

from app import config

GITHUB_API = "https://api.github.com"


def create_app_jwt() -> str:
    """GitHub App olarak kimlik doğrulamak için kısa ömürlü bir JWT üretir.

    Bu JWT sadece "ben bu App'im" demek için kullanılır; repo üzerinde iş yapmak için
    bununla bir installation token alınır.
    """
    now = int(time.time())
    payload = {
        "iat": now - 60,  # Bilgisayar saati biraz ileride olabilir, 60 sn geriye alıyoruz
        "exp": now + 9 * 60,  # GitHub en fazla 10 dakikaya izin veriyor
        "iss": config.GITHUB_APP_ID,
    }
    return jwt.encode(payload, config.GITHUB_PRIVATE_KEY, algorithm="RS256")


async def get_installation_token(installation_id: int) -> str:
    """App'in kurulu olduğu hesap/repo için 1 saat geçerli bir erişim token'ı alır."""
    headers = {
        "Authorization": f"Bearer {create_app_jwt()}",
        "Accept": "application/vnd.github+json",
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{GITHUB_API}/app/installations/{installation_id}/access_tokens",
            headers=headers,
        )
        response.raise_for_status()
        return response.json()["token"]


async def get_pr_diff(token: str, repo_full_name: str, pr_number: int) -> str:
    """PR'daki değişiklikleri unified diff formatında (git diff çıktısı gibi) döndürür."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.diff",  # JSON yerine ham diff iste
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{GITHUB_API}/repos/{repo_full_name}/pulls/{pr_number}",
            headers=headers,
        )
        response.raise_for_status()
        return response.text


async def post_pr_comment(token: str, repo_full_name: str, pr_number: int, body: str) -> str:
    """PR'a genel (satıra bağlı olmayan) bir yorum yazar ve yorumun linkini döndürür.

    GitHub'da her PR aynı zamanda bir issue'dur; genel yorumlar issues endpoint'inden yazılır.
    Satıra bağlı yorumlar ise İP2'de "pull request review" endpoint'i ile yazılacak.
    """
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{GITHUB_API}/repos/{repo_full_name}/issues/{pr_number}/comments",
            headers=headers,
            json={"body": body},
        )
        response.raise_for_status()
        return response.json()["html_url"]
