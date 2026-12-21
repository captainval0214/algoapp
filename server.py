import os

import uvicorn

from Assets.web_api.application import create_api


api = create_api()


if __name__ == "__main__":
    uvicorn.run(
        api,
        host="127.0.0.1",
        port=int(os.getenv("PORT", "8001")),
        reload=False,
    )
