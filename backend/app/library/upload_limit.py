from fastapi import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class PDFBodyLimit:
    def __init__(self, app: ASGIApp, max_pdf_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_pdf_bytes + 64 * 1024

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"].rstrip("/") != "/api/v1/papers/upload"
        ):
            await self.app(scope, receive, send)
            return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_body_bytes:
                raise HTTPException(413, "PDF exceeds the upload size limit.")
            return message

        await self.app(scope, limited_receive, send)
