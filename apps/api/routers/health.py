from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    """Indica que o processo da API está no ar.

    Não consulta o banco de propósito: o health check periódico serve para manter o container
    ativo no free tier, e uma falha momentânea do Postgres não deve derrubar o serviço.
    """
    return {"status": "ok"}
