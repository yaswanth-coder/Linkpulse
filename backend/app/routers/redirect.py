"""Public short URL redirect routes with branded password prompt and error pages."""

import html
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.rate_limit import get_client_ip, get_trusted_geo_headers
from app.schemas.url import RedirectVerifyRequest
from app.services.redirect_service import (
    LinkInvalidPasswordError,
    LinkPasswordRequiredError,
    RedirectService,
)

router = APIRouter(tags=["Redirect"])


def _wants_html(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    return "text/html" in accept and "application/json" not in accept


def _render_branded_page(title: str, message: str, body_html: str = "") -> str:
    safe_title = html.escape(title)
    safe_message = html.escape(message)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{safe_title} — LinkPulse</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f8fafc;
           margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 24px; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 14px; padding: 32px;
             max-width: 420px; width: 100%; box-shadow: 0 20px 50px rgba(0,0,0,0.35); }}
    .brand {{ font-weight: 700; color: #38bdf8; letter-spacing: -0.02em; margin-bottom: 12px; }}
    h1 {{ font-size: 1.35rem; margin: 0 0 8px; }}
    p {{ color: #cbd5e1; line-height: 1.5; margin: 0 0 20px; }}
    input {{ width: 100%; box-sizing: border-box; padding: 10px 12px; border-radius: 8px;
             border: 1px solid #475569; background: #0f172a; color: #f8fafc; margin-bottom: 12px; }}
    button {{ width: 100%; padding: 10px 16px; border-radius: 8px; border: 0; background: #0284c7;
              color: #ffffff; font-weight: 600; cursor: pointer; }}
    button:hover {{ background: #0369a1; }}
    .err {{ color: #fca5a5; font-size: 0.9rem; margin-bottom: 12px; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="brand">LinkPulse</div>
    <h1>{safe_title}</h1>
    <p>{safe_message}</p>
    {body_html}
  </div>
</body>
</html>"""


def _render_password_form(short_code: str, error: Optional[str] = None) -> HTMLResponse:
    safe_code = html.escape(short_code)
    err_html = f'<div class="err">{html.escape(error)}</div>' if error else ""
    form = f"""{err_html}
    <form method="post" action="/{safe_code}/verify">
      <input type="password" name="password" placeholder="Enter link password" required autofocus />
      <button type="submit">Unlock &amp; Continue</button>
    </form>"""
    return HTMLResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content=_render_branded_page(
            "Password Protected Link",
            "Enter the password to access this destination.",
            form,
        ),
    )


@router.get("/{short_code}")
def redirect_short_url(
    short_code: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Resolve short code via cache-aside lookup, record click event, and redirect (HTTP 302)."""
    service = RedirectService(db)
    client_ip = get_client_ip(request)
    user_agent = request.headers.get("user-agent")
    referrer = request.headers.get("referer")

    try:
        destination = service.resolve_and_track(
            short_code=short_code,
            client_ip=client_ip,
            user_agent=user_agent,
            referrer=referrer,
            provided_password=None,
            background_tasks=background_tasks,
            geo_headers=get_trusted_geo_headers(request),
        )
        return RedirectResponse(url=destination, status_code=status.HTTP_302_FOUND)
    except LinkPasswordRequiredError:
        if _wants_html(request):
            return _render_password_form(short_code)
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Password required for this short link.", "password_required": True},
        )
    except LinkInvalidPasswordError:
        if _wants_html(request):
            return _render_password_form(short_code, error="Incorrect password. Please try again.")
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Incorrect link password.", "password_required": True},
        )
    except HTTPException as exc:
        if _wants_html(request):
            titles = {
                403: "Link Disabled",
                404: "Link Not Found",
                410: "Link Expired",
            }
            return HTMLResponse(
                status_code=exc.status_code,
                content=_render_branded_page(titles.get(exc.status_code, "Link Unavailable"), str(exc.detail)),
            )
        raise


@router.post("/{short_code}/verify")
def verify_protected_link(
    short_code: str,
    request: Request,
    background_tasks: BackgroundTasks,
    password: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
):
    """Verify password submitted from the browser unlock form and redirect on success."""
    service = RedirectService(db)
    client_ip = get_client_ip(request)
    user_agent = request.headers.get("user-agent")
    referrer = request.headers.get("referer")

    try:
        destination = service.resolve_and_track(
            short_code=short_code,
            client_ip=client_ip,
            user_agent=user_agent,
            referrer=referrer,
            provided_password=password,
            background_tasks=background_tasks,
            geo_headers=get_trusted_geo_headers(request),
        )
        return RedirectResponse(url=destination, status_code=status.HTTP_302_FOUND)
    except (LinkPasswordRequiredError, LinkInvalidPasswordError):
        return _render_password_form(short_code, error="Incorrect password. Please try again.")
    except HTTPException as exc:
        if _wants_html(request):
            titles = {
                403: "Link Disabled",
                404: "Link Not Found",
                410: "Link Expired",
            }
            return HTMLResponse(
                status_code=exc.status_code,
                content=_render_branded_page(titles.get(exc.status_code, "Link Unavailable"), str(exc.detail)),
            )
        raise


@router.post("/api/v1/redirect/{short_code}/verify")
def verify_protected_link_json(
    short_code: str,
    payload: RedirectVerifyRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """JSON endpoint to verify password and obtain destination URL."""
    service = RedirectService(db)
    try:
        destination = service.resolve_and_track(
            short_code=short_code,
            client_ip=get_client_ip(request),
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
            provided_password=payload.password,
            background_tasks=background_tasks,
            geo_headers=get_trusted_geo_headers(request),
        )
        return {"destination_url": destination}
    except (LinkPasswordRequiredError, LinkInvalidPasswordError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
