"""
Tests unitarios para MikroTikRestClient.

La capa de transporte HTTP se sustituye con AsyncMock para que los tests
no requieran un router RouterOS real.  Se verifica:
  - Los métodos envían el verbo y la ruta correctos.
  - El body del request contiene los campos esperados.
  - Las respuestas 2xx se deserializan y devuelven como dict.
  - Las respuestas 4xx/5xx lanzan MikroTikAPIError con los campos correctos.
  - Invocar _request() fuera del context manager lanza AssertionError.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.core.exceptions import MikroTikAPIError
from app.drivers.mikrotik.client import MikroTikCredentials, MikroTikRestClient


# ── Helpers ───────────────────────────────────────────────────────────────────


def _response(status_code: int, data: object = None) -> httpx.Response:
    """Construye un httpx.Response real para usar como valor de retorno del mock."""
    if data is not None:
        return httpx.Response(status_code, json=data)
    return httpx.Response(status_code)


def _make_mock_http(response: httpx.Response):
    """
    Devuelve un MagicMock que simula httpx.AsyncClient.
    .request() es un AsyncMock que retorna el response indicado.
    .aclose() es un AsyncMock que no hace nada.
    """
    mock_instance = MagicMock()
    mock_instance.request = AsyncMock(return_value=response)
    mock_instance.aclose = AsyncMock()
    return mock_instance


@pytest.fixture
def creds() -> MikroTikCredentials:
    return MikroTikCredentials(
        host="192.168.1.1",
        port=8729,
        username="admin",
        password="secret",
        use_ssl=True,
    )


# ── PPPoE Secrets ─────────────────────────────────────────────────────────────


async def test_crear_pppoe_secret_envia_put(creds: MikroTikCredentials) -> None:
    secret = {"name": "client1", ".id": "*1", "profile": "pppoe-10M", "service": "pppoe"}
    mock_http = _make_mock_http(_response(200, secret))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            result = await client.crear_pppoe_secret("client1", "pass123", "pppoe-10M")

    assert result == secret
    call = mock_http.request.call_args
    assert call.kwargs["method"] == "PUT"
    assert call.kwargs["url"] == "/ppp/secret"
    body = call.kwargs["json"]
    assert body["name"] == "client1"
    assert body["profile"] == "pppoe-10M"
    assert body["service"] == "pppoe"


async def test_crear_pppoe_secret_incluye_remote_address_y_comment(
    creds: MikroTikCredentials,
) -> None:
    mock_http = _make_mock_http(_response(200, {".id": "*2"}))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            await client.crear_pppoe_secret(
                "client2",
                "pass",
                "pppoe-5M",
                remote_address="10.0.0.100",
                comment="Cliente VIP",
            )

    body = mock_http.request.call_args.kwargs["json"]
    assert body["remote-address"] == "10.0.0.100"
    assert body["comment"] == "Cliente VIP"


async def test_obtener_pppoe_secret_existente_retorna_primero(
    creds: MikroTikCredentials,
) -> None:
    secrets = [{"name": "client1", ".id": "*1"}, {"name": "client1-dup", ".id": "*2"}]
    mock_http = _make_mock_http(_response(200, secrets))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            result = await client.obtener_pppoe_secret("client1")

    assert result == secrets[0]
    call = mock_http.request.call_args
    assert call.kwargs["method"] == "GET"
    assert call.kwargs["params"] == {"name": "client1"}


async def test_obtener_pppoe_secret_no_existente_retorna_none(
    creds: MikroTikCredentials,
) -> None:
    mock_http = _make_mock_http(_response(200, []))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            result = await client.obtener_pppoe_secret("fantasma")

    assert result is None


async def test_eliminar_pppoe_secret_envia_delete(creds: MikroTikCredentials) -> None:
    mock_http = _make_mock_http(_response(204))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            await client.eliminar_pppoe_secret("*1")

    call = mock_http.request.call_args
    assert call.kwargs["method"] == "DELETE"
    assert call.kwargs["url"] == "/ppp/secret/*1"


# ── Simple Queues ─────────────────────────────────────────────────────────────


async def test_crear_simple_queue_envia_put(creds: MikroTikCredentials) -> None:
    queue = {"name": "q-client1", ".id": "*A", "max-limit": "5M/20M"}
    mock_http = _make_mock_http(_response(200, queue))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            result = await client.crear_simple_queue(
                name="q-client1", target="<pppoe-client1>", max_limit="5M/20M"
            )

    assert result == queue
    call = mock_http.request.call_args
    assert call.kwargs["method"] == "PUT"
    assert call.kwargs["url"] == "/queue/simple"
    body = call.kwargs["json"]
    assert body["name"] == "q-client1"
    assert body["max-limit"] == "5M/20M"
    assert body["target"] == "<pppoe-client1>"


async def test_crear_simple_queue_incluye_burst_params(creds: MikroTikCredentials) -> None:
    mock_http = _make_mock_http(_response(200, {".id": "*B"}))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            await client.crear_simple_queue(
                name="q-burst",
                target="192.168.1.50/32",
                max_limit="10M/30M",
                burst_limit="20M/60M",
                burst_threshold="8M/25M",
                burst_time="10s/10s",
                comment="Plan ráfaga",
            )

    body = mock_http.request.call_args.kwargs["json"]
    assert body["burst-limit"] == "20M/60M"
    assert body["burst-threshold"] == "8M/25M"
    assert body["burst-time"] == "10s/10s"
    assert body["comment"] == "Plan ráfaga"


async def test_eliminar_simple_queue_envia_delete(creds: MikroTikCredentials) -> None:
    mock_http = _make_mock_http(_response(204))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            await client.eliminar_simple_queue("*A")

    call = mock_http.request.call_args
    assert call.kwargs["method"] == "DELETE"
    assert call.kwargs["url"] == "/queue/simple/*A"


# ── Manejo de errores HTTP ────────────────────────────────────────────────────


async def test_respuesta_400_lanza_mikrotik_api_error(creds: MikroTikCredentials) -> None:
    error_body = {"detail": "entry already exists"}
    mock_http = _make_mock_http(_response(400, error_body))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            with pytest.raises(MikroTikAPIError) as exc_info:
                await client.crear_pppoe_secret("dup_user", "pass", "profile")

    exc = exc_info.value
    assert exc.status_code == 400
    assert "entry already exists" in exc.detail
    assert exc.method == "PUT"
    assert exc.path == "/ppp/secret"


async def test_respuesta_500_lanza_mikrotik_api_error(creds: MikroTikCredentials) -> None:
    mock_http = _make_mock_http(_response(500, {"message": "internal error"}))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            with pytest.raises(MikroTikAPIError) as exc_info:
                await client.crear_pppoe_secret("user", "pass", "profile")

    assert exc_info.value.status_code == 500


async def test_respuesta_sin_json_usa_texto_plano(creds: MikroTikCredentials) -> None:
    """Cuando la respuesta de error no es JSON, detail usa el texto crudo."""
    mock_http = _make_mock_http(httpx.Response(503, content=b"Service Unavailable"))

    with patch("httpx.AsyncClient", return_value=mock_http):
        async with MikroTikRestClient(creds) as client:
            with pytest.raises(MikroTikAPIError) as exc_info:
                await client._request("GET", "/ppp/secret")

    assert "Service Unavailable" in exc_info.value.detail


# ── Uso incorrecto ────────────────────────────────────────────────────────────


async def test_request_fuera_de_context_manager_lanza_assertion(
    creds: MikroTikCredentials,
) -> None:
    """_request() debe fallar si se invoca sin haber entrado al context manager."""
    client = MikroTikRestClient(creds)
    with pytest.raises(AssertionError, match="no está inicializado"):
        await client._request("GET", "/ppp/secret")
