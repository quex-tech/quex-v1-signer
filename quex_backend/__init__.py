from typing import Any, cast

from flask import Flask
from werkzeug.wrappers import Response
from flask_limiter.util import get_remote_address
from flask_limiter import Limiter
from werkzeug.exceptions import HTTPException
import json
import dotenv
import os
import pathlib
import tomllib
from eth_account import Account
from quex_backend import dstack
from quex_backend.encryption import EncryptedPatchProcessor
from Crypto.Random import get_random_bytes

dotenv.load_dotenv()

DSTACK_SOCKET = os.environ.get("DSTACK_SOCKET", "/var/run/dstack.sock")

# Evidence source: a file under DEBUG, the dstack guest agent where its socket exists, libtdx_attest otherwise.
if os.environ.get("DEBUG"):
    def get_attestation(report_data: bytes) -> dict[str, Any]:
        with open("quote.dat", 'rb') as f:
            return {"quote": f.read().hex(), "event_log": "[]", "report_data": report_data.hex()}
elif os.path.exists(DSTACK_SOCKET):
    def get_attestation(report_data: bytes) -> dict[str, Any]:
        return dstack.get_attestation(DSTACK_SOCKET, report_data)
else:
    import pyquex_tdx

    def get_attestation(report_data: bytes) -> dict[str, Any]:
        quote: bytes = pyquex_tdx.get_quote(report_data)
        return {"quote": quote.hex(), "event_log": "[]", "report_data": report_data.hex()}

def get_quote(report_data: bytes) -> bytes:
    return bytes.fromhex(get_attestation(report_data)["quote"])

def get_sk() -> str:
    env_sk = os.getenv("TD_SECRET_KEY")
    if env_sk:
        try:
            bytes.fromhex(env_sk)
            return env_sk
        except ValueError:
            pass

    return get_random_bytes(32).hex()

key_file = os.environ["ETH_SIGNER_KEY_FILE"]
if not pathlib.Path(key_file).is_file():
    with open(key_file, 'w') as f:
        f.write(get_sk())

with open(key_file, 'r') as f:
    sk = f.read()

account = Account.from_key("0x"+sk)
patch_processor = EncryptedPatchProcessor.from_hex(sk)

def create_app() -> Flask:
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_file(
            os.environ["CONFIG"],
            load=tomllib.load,
            text=False
            )


    @app.errorhandler(HTTPException)
    def handle_exception(e: HTTPException) -> Response:
        response = cast(Response, e.get_response())
        response.data = json.dumps({
            "code": e.code,
            "title": e.name,
            "description": e.description,
        })
        response.content_type = "application/json"
        return response

    from . import routes
    app.register_blueprint(routes.bp)

    limiter = Limiter(
            get_remote_address, 
            storage_uri="memory://",
            app=app, 
            default_limits = app.config['RATE_LIMITS']
            )

    return app
