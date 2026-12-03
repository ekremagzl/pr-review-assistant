"""GitHub API ile konuşan fonksiyonlar: kimlik doğrulama ve PR verisi.

Fonksiyonlar dışarıdan bir `httpx.AsyncClient` alır. Böylece bir inceleme boyunca
(token → diff → yorum) tek bir bağlantı havuzu kullanılır, her istekte yeni
TCP/TLS bağlantısı açılmaz. Kullanım:

    async with new_http_client() as http:
        token = await get_installation_token(http, installation_id)
"""

import time

import httpx
import jwt

from app import config

GITHUB_API = "https://api.github.com"


def new_http_client() -> httpx.AsyncClient:
    """GitHub API için ayarlanmış bir HTTP istemcisi oluşturur."""
    return httpx.AsyncClient(
        base_url=GITHUB_API,
        headers={"X-GitHub-Api-Version": "2022-11-28"},
        timeout=30.0,  # Büyük diff'ler için varsayılan 5 sn kısa kalabilir
    )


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


async def get_installation_token(http: httpx.AsyncClient, installation_id: int) -> str:
    """App'in kurulu olduğu hesap/repo için 1 saat geçerli bir erişim token'ı alır."""
    response = await http.post(
        f"/app/installations/{installation_id}/access_tokens",
        headers={
            "Authorization": f"Bearer {create_app_jwt()}",
            "Accept": "application/vnd.github+json",
        },
    )
    response.raise_for_status()
    return response.json()["token"]


async def get_pr_diff(http: httpx.AsyncClient, token: str, repo_full_name: str, pr_number: int) -> str:
    """PR'daki değişiklikleri unified diff formatında (git diff çıktısı gibi) döndürür."""
    response = await http.get(
        f"/repos/{repo_full_name}/pulls/{pr_number}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github.diff",  # JSON yerine ham diff iste
        },
    )
    response.raise_for_status()
    return response.text


async def get_repo_tarball(http: httpx.AsyncClient, token: str, repo_full_name: str, ref: str) -> bytes:
    """Reponun belirli bir commit'teki halini .tar.gz olarak indirir (RAG indeksi için).
    GitHub geçici bir indirme adresine yönlendirir; yönlendirme izlenir."""
    response = await http.get(
        f"/repos/{repo_full_name}/tarball/{ref}",
        headers={"Authorization": f"Bearer {token}"},
        follow_redirects=True,
        timeout=120.0,
    )
    response.raise_for_status()
    return response.content


async def get_file_at(http: httpx.AsyncClient, token: str, repo_full_name: str, path: str, ref: str) -> str | None:
    """Bir dosyanın belirli bir commit'teki içeriği; dosya yoksa (ör. silinmiş) None."""
    response = await http.get(
        f"/repos/{repo_full_name}/contents/{path}",
        params={"ref": ref},
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github.raw+json"},
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.text


async def post_pr_comment(
    http: httpx.AsyncClient, token: str, repo_full_name: str, pr_number: int, body: str
) -> str:
    """PR'a genel (satıra bağlı olmayan) bir yorum yazar ve yorumun linkini döndürür.

    GitHub'da her PR aynı zamanda bir issue'dur; genel yorumlar issues endpoint'inden yazılır.
    Satıra bağlı yorumlar için post_pr_review kullanılır.
    """
    response = await http.post(
        f"/repos/{repo_full_name}/issues/{pr_number}/comments",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
        json={"body": body},
    )
    response.raise_for_status()
    return response.json()["html_url"]


async def post_pr_review(
    http: httpx.AsyncClient,
    token: str,
    repo_full_name: str,
    pr_number: int,
    commit_sha: str,
    body: str,
    comments: list[dict],
) -> str:
    """PR'a satır içi yorumlar içeren bir inceleme (review) yazar ve linkini döndürür.

    Bir insanın "Files changed" sekmesinde bıraktığı yorumlar gibi görünür: her yorum ilgili
    satırın altına düşer, geliştirici her birine ayrı cevap verebilir ya da "Resolve" diyebilir.

    comments: [{"path": "app/x.py", "line": 12, "side": "RIGHT", "body": "..."}]
      line = yeni dosyadaki satır numarası, side="RIGHT" = PR'ın yeni hali.
    event="COMMENT": sadece yorum. "REQUEST_CHANGES" PR'ın birleştirilmesini engellerdi; bot bunu yapmaz.
    commit_id: inceleme bu commit'e bağlanır. Arada yeni commit gelirse yorumlar eski sürümde kalır.

    GitHub, diff'te görünmeyen bir satıra yazılan tek bir yorum yüzünden bile bütün incelemeyi
    422 hatasıyla reddeder; bu yüzden yorumlar önce doğrulama katmanından (app/validate.py) geçer.
    """
    response = await http.post(
        f"/repos/{repo_full_name}/pulls/{pr_number}/reviews",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
        json={"commit_id": commit_sha, "event": "COMMENT", "body": body, "comments": comments},
    )
    response.raise_for_status()
    return response.json()["html_url"]
