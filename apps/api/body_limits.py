"""Limita o corpo efetivo antes de FastAPI/Starlette processarem multipart."""

import asyncio
import tempfile
from fastapi.routing import APIRoute
from starlette.responses import JSONResponse
from config import settings


class BodyLimits:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        path = scope["path"].rstrip("/")
        limits = {
            "/api/v1/admin/relatorios": settings.relatorio_max_bytes + 65536,
            "/api/v1/admin/uploads": settings.upload_max_bytes + 65536,
            "/api/v1/admin/login": 8192,
        }
        limit = limits.get(path)
        if limit is None:
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])

        async def reject(status, message):
            await JSONResponse(
                {"detail": message},
                status_code=status,
                headers={"Cache-Control": "no-store", "Connection": "close"},
            )(scope, receive, send)

        if headers.get(b"content-encoding", b"identity") != b"identity":
            return await reject(415, "Corpo comprimido não permitido")
        try:
            size = int(headers.get(b"content-length", b"0"))
            if size < 0:
                raise ValueError
        except ValueError:
            return await reject(400, "Tamanho inválido")
        if size > limit:
            return await reject(413, "O envio excede o tamanho permitido")
        # O corpo completo só chega ao parser se couber; memória limitada a 1 MiB.
        with tempfile.SpooledTemporaryFile(max_size=1024 * 1024) as spool:
            total = 0
            try:
                async with asyncio.timeout(15):
                    while True:
                        message = await receive()
                        if message["type"] == "http.disconnect":
                            return
                        chunk = message.get("body", b"")
                        total += len(chunk)
                        if total > limit:
                            return await reject(
                                413, "O envio excede o tamanho permitido"
                            )
                        spool.write(chunk)
                        if not message.get("more_body", False):
                            break
            except TimeoutError:
                return await reject(408, "Tempo limite de envio excedido")
            spool.seek(0)

            async def replay():
                chunk = spool.read(65536)
                return {
                    "type": "http.request",
                    "body": chunk,
                    "more_body": spool.tell() < total,
                }

            await self.app(scope, replay, send)


class LimitedMultipartRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def limited(request):
            if request.method == "POST" and request.headers.get(
                "content-type", ""
            ).startswith("multipart/form-data"):
                await request.form(max_files=1, max_fields=8, max_part_size=16384)
            return await handler(request)

        return limited
