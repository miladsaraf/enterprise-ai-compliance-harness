from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Request


def get_container(request: Request) -> Any:
    return request.app.state.container


Container = Annotated[Any, Depends(get_container)]
