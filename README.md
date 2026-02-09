# 🚗 Vehicle Fuzzy Matching

Sistema de matching híbrido para enriquecimento de dados veiculares com a API FIPE.  
**3 técnicas que elevaram a precisão de 42% → 94.7% em 1.2M+ veículos.**

## Problema

Dados de entrada sujos vs dados padronizados da API:

| Entrada | API FIPE |
|---------|----------|
| `L-200 CD TRITON` | `L200 Triton HPE 3.2 CD TB Int.Diesel Aut` |
| `MERCEDES-BENZ C180` | `C 180 CGI TURBO 16V` |
| `CG 150` | `CG 150 Titan KS` |

Matching exato: **78% de falha**. Fuzzy tradicional: **42% de falsos positivos**.

## Solução

### Técnica #1 — Hybrid Fuzzy Matching
3 métricas RapidFuzz combinadas (token_set_ratio + partial_ratio + token_sort_ratio), retornando o melhor score.

### Técnica #2 — Busca Multinível com Cache
Cache PostgreSQL (JSONB + GIN index) com fallback fuzzy. De 150 chamadas HTTP → 8 por veículo.

### Técnica #3 — Retry Exponencial + Paralelismo Assíncrono
200 workers simultâneos com backoff exponencial via AsyncIO + Semaphore.

## Resultados em Produção

| Métrica | Antes | Depois |
|---------|-------|--------|
| Precisão de Matching | 58% | **94.7%** |
| Cobertura (ano encontrado) | 82% | **99.2%** |
| Throughput | 120 placas/min | **1.840 placas/min** |
| Chamadas HTTP/veículo | 150 | **8** |
| Custo de Infra | $2.4k/mês | **$0.6k/mês** |

## Quick Start

```bash
pip install rapidfuzz
python vehicle_matching_showcase.py
```

## Stack

- **Matching:** RapidFuzz (Rust-based)
- **Cache:** PostgreSQL com JSONB + GIN index
- **Async:** Python AsyncIO + Playwright
- **Orquestração:** Prefect 3.x

## Autor

**Jonas Hamerski** — Data Engineer | RPA/Web Scraping | Backend Python  
[LinkedIn](https://www.linkedin.com/in/jhamerski) · [HathData](https://hathdata.com)
