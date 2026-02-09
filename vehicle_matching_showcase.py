import asyncio
import random

from rapidfuzz import fuzz


# ══════════════════════════════════════════════════════════════════
# TÉCNICA #1 — Hybrid Fuzzy Matching
# ══════════════════════════════════════════════════════════════════

def hybrid_score(query: str, label: str) -> float:
    """Retorna o melhor score entre 3 métricas fuzzy (0-100)."""
    q, l = query.upper(), label.upper()
    return max(
        fuzz.token_set_ratio(q, l),  # ignora palavras extras
        fuzz.partial_ratio(q, l),  # melhor substring match
        fuzz.token_sort_ratio(q, l),  # ignora ordem das palavras
    )


def find_best_match(query: str, candidates: list[dict], threshold: float = 50.0):
    """Encontra o melhor match acima do threshold."""
    scored = sorted(
        [(c, hybrid_score(query, c["Label"])) for c in candidates],
        key=lambda x: x[1], reverse=True
    )
    best, score = scored[0] if scored else (None, 0.0)
    return (best, score) if score >= threshold else (None, score)


# ══════════════════════════════════════════════════════════════════
# TÉCNICA #2 — Busca Multinível com Cache
# ══════════════════════════════════════════════════════════════════

# Simula cache PostgreSQL (em produção: JSONB + GIN index)
CACHE_FIPE: dict[str, list[dict]] = {
    "HONDA|CIVIC": [
        {"Label": "Civic LX 1.8 Flex 16V Aut.", "anos": [2018, 2019, 2020, 2021]},
        {"Label": "Civic Sport 2.0 Flex 16V Aut.", "anos": [2019, 2020, 2021, 2022]},
        {"Label": "Civic EX 2.0 Flex 16V Aut.", "anos": [2020, 2021, 2022]},
        {"Label": "Civic Touring 1.5 Turbo Aut.", "anos": [2021, 2022, 2023]},
    ],
    "MITSUBISHI|L200": [
        {"Label": "L200 Triton HPE 3.2 CD TB Int.Diesel Aut", "anos": [2019, 2020, 2021]},
        {"Label": "L200 Triton Sport 2.4 CD Diesel Mec", "anos": [2020, 2021, 2022]},
        {"Label": "L200 GL 2.5 TB 4x4 Diesel", "anos": [2017, 2018, 2019]},
    ],
}


def busca_multinivel(marca: str, modelo: str, ano: int) -> dict | None:
    """
    Fase 1: Busca no cache por variantes da marca+modelo.
    Fase 2: Se não acha o ano exato, faz fuzzy ranking em todas as variantes.
    Em produção: cache = PostgreSQL, fallback = chamada HTTP à API FIPE.
    """
    cache_key = f"{marca.upper()}|{modelo.upper()}"
    variantes = CACHE_FIPE.get(cache_key, [])

    if not variantes:
        return None

    # Fase 1 — match exato por ano
    for v in variantes:
        if ano in v["anos"]:
            return {"modelo": v["Label"], "ano": ano, "fase": "cache_exato"}

    # Fase 2 — fuzzy ranking: ordena por similaridade e busca ano
    ranked = sorted(variantes, key=lambda v: hybrid_score(modelo, v["Label"]), reverse=True)
    for v in ranked:
        ano_proximo = min(v["anos"], key=lambda a: abs(a - ano))
        if abs(ano_proximo - ano) <= 1:
            return {"modelo": v["Label"], "ano": ano_proximo, "fase": "fuzzy_fallback"}

    return None


# ══════════════════════════════════════════════════════════════════
# TÉCNICA #3 — Retry Exponencial + Paralelismo Assíncrono
# ══════════════════════════════════════════════════════════════════

async def consulta_api_com_retry(placa: str, max_retries: int = 3) -> dict:
    """
    Consulta API externa com retry exponencial.
    Em produção: Playwright + API AnyCar. Aqui simulamos com delays aleatórios.
    """
    for tentativa in range(1, max_retries + 1):
        try:
            # Simula API instável (18% de falha, como em produção)
            await asyncio.sleep(random.uniform(0.05, 0.15))
            if random.random() < 0.18:
                raise TimeoutError(f"API timeout para placa {placa}")

            return {"placa": placa, "status": "ok", "tentativa": tentativa}

        except TimeoutError:
            if tentativa == max_retries:
                return {"placa": placa, "status": "erro", "tentativa": tentativa}
            # Backoff exponencial: 2s, 4s, 8s... (aqui reduzido para demo)
            wait = (2 ** tentativa) * random.uniform(0.01, 0.05)
            await asyncio.sleep(wait)


async def processar_lote(placas: list[str], max_workers: int = 200) -> list[dict]:
    """
    Processa lote de placas com paralelismo controlado via Semaphore.
    Em produção: 200 workers → 1840 placas/min.
    """
    semaphore = asyncio.Semaphore(max_workers)

    async def worker(placa: str) -> dict:
        async with semaphore:
            return await consulta_api_com_retry(placa)

    return await asyncio.gather(*[worker(p) for p in placas])


# ══════════════════════════════════════════════════════════════════
# EXEMPLOS DE USO
# ══════════════════════════════════════════════════════════════════

def demo_tecnica_1():
    print("═" * 60)
    print("TÉCNICA #1 — Hybrid Fuzzy Matching")
    print("═" * 60)

    pairs = [
        ("L-200 CD TRITON", "L200 Triton HPE 3.2 CD TB Int.Diesel Aut"),
        ("MERCEDES-BENZ C180", "C 180 CGI TURBO 16V"),
        ("CG 150", "CG 150 Titan KS"),
        ("CIVIC LX", "Civic LX 1.8 Flex 16V Aut."),
    ]
    for a, b in pairs:
        print(f"  {a:<25} vs {b:<45} → {hybrid_score(a, b):.0f}%")

    # Busca em candidatos
    modelos_fipe = [
        {"Label": "L200 Triton HPE 3.2 CD TB Int.Diesel Aut"},
        {"Label": "L200 Triton Sport 2.4 CD Diesel Mec"},
        {"Label": "Pajero Sport HPE 2.4 CD Diesel Aut"},
    ]
    match, score = find_best_match("L-200 CD TRITON", modelos_fipe)
    print(f"\n  🔍 Busca: 'L-200 CD TRITON'")
    print(f"  ✅ Match: {match['Label']} ({score:.0f}%)\n")


def demo_tecnica_2():
    print("═" * 60)
    print("TÉCNICA #2 — Busca Multinível com Cache")
    print("═" * 60)

    buscas = [
        ("HONDA", "CIVIC", 2020),  # → cache exato
        ("HONDA", "CIVIC", 2024),  # → fuzzy fallback (ano próximo)
        ("MITSUBISHI", "L200", 2021),  # → cache exato
    ]
    for marca, modelo, ano in buscas:
        resultado = busca_multinivel(marca, modelo, ano)
        if resultado:
            print(f"  {marca} {modelo} {ano} → {resultado['modelo']} "
                  f"(ano: {resultado['ano']}, via: {resultado['fase']})")
        else:
            print(f"  {marca} {modelo} {ano} → ❌ Não encontrado")
    print()


async def demo_tecnica_3():
    print("═" * 60)
    print("TÉCNICA #3 — Retry + Paralelismo Assíncrono")
    print("═" * 60)

    placas = [f"ABC-{i:04d}" for i in range(50)]
    resultados = await processar_lote(placas, max_workers=10)

    ok = sum(1 for r in resultados if r["status"] == "ok")
    erro = sum(1 for r in resultados if r["status"] == "erro")
    retries = sum(1 for r in resultados if r["tentativa"] > 1)

    print(f"  Placas processadas: {len(placas)}")
    print(f"  ✅ Sucesso: {ok} ({ok / len(placas) * 100:.0f}%)")
    print(f"  ❌ Falha:   {erro} ({erro / len(placas) * 100:.0f}%)")
    print(f"  🔄 Recuperadas via retry: {retries}\n")


if __name__ == "__main__":
    demo_tecnica_1()
    demo_tecnica_2()
    asyncio.run(demo_tecnica_3())
