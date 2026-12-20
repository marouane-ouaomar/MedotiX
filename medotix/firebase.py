"""Server credentials and verified identities. Local execution requires both emulators."""

import json
import os
from functools import lru_cache

import firebase_admin
from dotenv import load_dotenv
from firebase_admin import auth, credentials, firestore
from google.auth.credentials import AnonymousCredentials

load_dotenv(".env")
MODE = os.getenv("MEDOTIX_MODE", "emulator")
LOCAL = MODE == "emulator"
AUTH_HOST = "127.0.0.1:9099"
DB_HOST = "127.0.0.1:8185"
if MODE not in ("emulator", "hosted"):
    raise RuntimeError("Select emulator or hosted mode")
if LOCAL:
    if os.getenv("WEBSITE_HOSTNAME") or os.getenv("FIREBASE_SERVICE_ACCOUNT"):
        raise RuntimeError("Refusing emulator authentication on a hosted service")
    os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = AUTH_HOST
    os.environ["FIRESTORE_EMULATOR_HOST"] = DB_HOST
    PROJECT = "demo-medotix"
    WEB = {"projectId": PROJECT, "apiKey": "demo-only", "authDomain": "localhost"}
else:
    if any(
        os.getenv(key)
        for key in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST")
    ):
        raise RuntimeError("Emulators cannot run in hosted mode")
    PROJECT = os.environ["FIREBASE_PROJECT_ID"]
    config = json.loads(os.environ["FIREBASE_WEB_CONFIG"])
    WEB = {k: config[k] for k in ("projectId", "apiKey", "authDomain", "appId")}
    if (
        WEB["projectId"] != PROJECT
        or not all(WEB.values())
        or PROJECT.startswith("demo-")
    ):
        raise RuntimeError("Invalid Firebase web settings")


class EmulatorCredential(credentials.Base):
    def get_credential(self):
        return AnonymousCredentials()


def initialize():
    if LOCAL:
        cred = EmulatorCredential()
    else:
        secret = json.loads(os.environ["FIREBASE_SERVICE_ACCOUNT"])
        if (
            secret.get("type") != "service_account"
            or secret.get("project_id") != PROJECT
        ):
            raise RuntimeError("Credential project mismatch")
        cred = credentials.Certificate(secret)
    return firebase_admin.initialize_app(cred, {"projectId": PROJECT, "httpTimeout": 6})


APP = initialize()


@lru_cache
def database():
    return firestore.client(app=APP)


def identify(token: str) -> str:
    claims = auth.verify_id_token(token, app=APP, check_revoked=True)
    uid = claims["uid"]
    if not uid or "/" in uid or len(uid) > 128 or uid in (".", ".."):
        raise ValueError("Invalid account reference")
    return uid
