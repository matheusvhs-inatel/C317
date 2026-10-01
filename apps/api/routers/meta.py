from fastapi import APIRouter

router = APIRouter(prefix="/meta", tags=["meta"])


# Resposta fixa até a #10, que passa a ler a versão publicada em serving.versao.
@router.get("/atualizacao")
def atualizacao():
    return {"versao": "0.0.1", "gerado_em": "2026-09-04"}
