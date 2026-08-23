import logging
import re

import httpx
from bs4 import BeautifulSoup

from benchmarks.models import SlmModel

logger = logging.getLogger(__name__)

OLLAMA_SEARCH_URL = "https://ollama.com/search"
_USER_AGENT = "edge-computing-llm/1.0 (+model-catalog)"
# Tamanhos parecem "270m", "1b", "4b", "27b", "3.8b"; capabilities são palavras
# (vision, tools, thinking, embedding...).
_SIZE_RE = re.compile(r"^\d+(\.\d+)?[mb]$", re.IGNORECASE)
_LIBRARY_HREF_RE = re.compile(r"^/library/[^/]+$")


def search_catalog(query: str, timeout: float = 15.0) -> list[dict]:
    """Consulta o catálogo público do Ollama e devolve itens normalizados.
    Lança httpx.HTTPError se o catálogo estiver inacessível."""
    resp = httpx.get(
        OLLAMA_SEARCH_URL,
        params={"q": query},
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": _USER_AGENT},
    )
    resp.raise_for_status()
    items = _parse(resp.text)
    return _mark_installed(items)


def _parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    results: dict[str, dict] = {}
    for anchor in soup.find_all("a", href=_LIBRARY_HREF_RE):
        name = anchor["href"].split("/library/", 1)[1].strip("/")
        if not name or name in results:
            continue
        h2 = anchor.find("h2")
        p = anchor.find("p")
        # Só considera âncoras que são cards de modelo (têm título/descrição).
        if not h2 and not p:
            continue
        description = p.get_text(strip=True) if p else ""
        sizes, capabilities = [], []
        for span in anchor.select("span.rounded-md"):
            label = span.get_text(strip=True)
            if not label:
                continue
            (sizes if _SIZE_RE.match(label) else capabilities).append(label)
        # Referência que o botão "Instalar" vai baixar: menor tamanho listado
        # (edge/SLM) ou o nome puro (tag latest) quando não houver tamanhos.
        install_ref = f"{name}:{sizes[0]}" if sizes else name
        results[name] = {
            "name": name,
            "description": description,
            "sizes": sizes,
            "capabilities": capabilities,
            "install_ref": install_ref,
        }
    return list(results.values())


def _mark_installed(items: list[dict]) -> list[dict]:
    if not items:
        return items
    names = [i["name"] for i in items]
    installed = {
        m.name: m
        for m in SlmModel.objects.filter(name__in=names, is_downloaded=True)
    }
    for item in items:
        model = installed.get(item["name"])
        item["is_installed"] = model is not None
        item["installed_id"] = str(model.id) if model else None
    return items
