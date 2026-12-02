import sys
import asyncio
import logging

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn


class WebhookAccessLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, path, version, status = record.args
            if method == "GET" and path.startswith("/webhook?"):
                record.args = (client, method, "/webhook", version, status)
        return True


if __name__ == "__main__":
    logging.getLogger("uvicorn.access").addFilter(WebhookAccessLogFilter())
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000)
