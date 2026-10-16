# ADR-004: Tabelas Delta no object storage (spike 1)

**Status:** Proposto — viável e confirmado no Supabase; adoção no pipeline adiada (ver Decisão)
**Data:** 2026-10-02
**Relacionado:** ADR-001 (motor analítico, `docs/arquitetura.md` §1 e §12) · ADR-003 (publicação) · issue #14

## Contexto

O ADR-001 escolheu dbt + DuckDB "escrevendo tabelas Delta (via delta-rs) em object storage para
preservar histórico e time travel", e deixou como spike confirmar que isso funciona no storage
escolhido (Supabase Storage), com o DuckDB lendo de volta. Se não funcionasse, o plano B era
Parquet particionado com snapshot versionado.

## O que foi testado

`data/spike/delta_storage.py` usa a série real publicada (`gold.pub_serie`, 466 linhas) e:
grava a versão 0 particionada por indicador, grava a versão 1 (uma "nova publicação" com
visitantes +1%), lê a versão atual e a versão 0 pelo delta-rs (time travel) e lê a tabela de
novo pelo DuckDB (extensão `delta`) direto do storage, comparando o conteúdo por hash.

| Ambiente | delta-rs grava 2 versões | Versão atual correta | Time travel (v0) | DuckDB lê igual |
|---|---|---|---|---|
| Disco local | ✅ | ✅ | ✅ | ✅ |
| S3 emulado (moto) — mesmo caminho de código do S3 real | ✅ | ✅ | ✅ | ✅ |
| **Supabase Storage (S3), bucket do time** | ✅ | ✅ | ✅ | ✅ |

Versões: deltalake 1.6.6, DuckDB 1.5.6 (extensões `delta` e `httpfs`), pyarrow 25.

**Confirmação no Supabase** (02/10, [run 37035027072](https://github.com/matheusvhs/C317/actions/runs/37035027072),
workflow *Spike Delta no Supabase Storage*): as quatro checagens passaram em `c317/delta/spike`.
Conferido no bucket pelo MCP do Supabase: 14 objetos (39 kB), 2 versões no `_delta_log` e 6
partições, uma por indicador — o mesmo resultado do S3 emulado. O protocolo S3 do Supabase usa
chaves próprias ("S3 Connection" no painel), cadastradas como `S3_ACCESS_KEY_ID` e
`S3_SECRET_ACCESS_KEY`; a `service_role` não serve para isso.

## Pontos de atenção encontrados

- **Escritor único.** Supabase e R2 não têm o mecanismo de lock que o delta-rs usa no S3 da AWS
  para escritas concorrentes; é preciso `AWS_S3_ALLOW_UNSAFE_RENAME`. Com um único escritor isso
  é seguro, e o pipeline já garante um escritor só (`concurrency` no workflow, ADR-003).
- **Duas dependências a mais no pipeline:** `deltalake` e a extensão `delta` do DuckDB, baixada
  em tempo de execução.

## Decisão

1. **Delta é viável** no nosso stack, inclusive no bucket do time. O plano B (Parquet + snapshot)
   não é necessário.
2. **A adoção no pipeline fica para depois do M5.** O objetivo do ADR-001 — preservar o histórico
   entre gestões — já está coberto hoje sem Delta: os arquivos originais ficam na landing do
   Storage (o bronze é reconstruível a qualquer momento) e cada publicação fica registrada em
   `serving.versao` com checksum (ADR-003). Delta acrescentaria time travel sobre o gold, que é
   desejável mas não necessário para nenhum caso de uso do semestre, e não justifica mexer no
   pipeline às vésperas do front (M5).
3. Quando for adotado, o ponto natural é gravar o gold em `delta/` ao fim do `dbt build`, no mesmo
   job do publisher.

**A validar com o time:** o item 2 muda o que o ADR-001 dizia ("escrevendo tabelas Delta"). Se o
time preferir manter Delta no pipeline do semestre, o trabalho é pequeno: as chaves S3 já estão
nos secrets.
