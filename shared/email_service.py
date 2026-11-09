import time
import base64
import logging
import traceback
import threading
import mimetypes
from typing import List, Optional, Dict, Any
import httpx
from config import settings

# ─── Logger dedicado para el servicio de email ────────────────────────────────
logger = logging.getLogger("email_service")

if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setLevel(logging.DEBUG)
    _fmt = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [EMAIL_SERVICE] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    _handler.setFormatter(_fmt)
    logger.addHandler(_handler)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
# ──────────────────────────────────────────────────────────────────────────────


class EmailAttachment:
    """Estructura opcional por si deseas adjuntar PDFs o ZIPs en algún correo."""
    def __init__(self, filename: str, content_bytes: bytes, content_type: Optional[str] = None):
        self.filename = filename
        self.content_bytes = content_bytes
        self.content_type = content_type


class EmailService:
    """Servicio interno para envío de emails mediante Microsoft Graph API"""

    _access_token: Optional[str] = None
    _token_expires_at: float = 0.0
    _token_lock = threading.Lock()

    @classmethod
    def _get_access_token(cls, client: httpx.Client) -> str:
        """Obtiene y cachea en memoria el token OAuth2 de Microsoft Entra ID (Thread-Safe)."""
        # Si el token es válido por al menos 5 minutos más (300 s), lo reutilizamos
        if cls._access_token and time.time() < (cls._token_expires_at - 300):
            return cls._access_token

        with cls._token_lock:
            if cls._access_token and time.time() < (cls._token_expires_at - 300):
                return cls._access_token

            token_url = f"https://login.microsoftonline.com/{settings.AZURE_TENANT_ID}/oauth2/v2.0/token"
            payload = {
                "grant_type": "client_credentials",
                "client_id": settings.AZURE_CLIENT_ID,
                "client_secret": settings.AZURE_CLIENT_SECRET,
                "scope": "https://graph.microsoft.com/.default",
            }

            logger.debug("Solicitando nuevo token OAuth2 a Microsoft Entra ID...")
            response = client.post(token_url, data=payload, timeout=15.0)

            if response.status_code != 200:
                raise RuntimeError(
                    f"Fallo al obtener token OAuth2 ({response.status_code}): {response.text}"
                )

            data = response.json()
            cls._access_token = data["access_token"]
            cls._token_expires_at = time.time() + int(data.get("expires_in", 3599))
            logger.debug("Token OAuth2 obtenido y cacheado correctamente.")
            return cls._access_token

    @staticmethod
    def _parse_emails(raw_emails: str | List[str]) -> List[str]:
        """Normaliza un string (incluso separado por ',' o ';') o lista de emails."""
        if isinstance(raw_emails, str):
            normalized = raw_emails.replace(";", ",")
            return [e.strip() for e in normalized.split(",") if e and e.strip()]
        return [e.strip() for e in raw_emails if e and e.strip()]

    @classmethod
    def _build_graph_payload(
        cls,
        to_list: List[str],
        subject: str,
        message: str,
        cc_list: List[str],
        bcc_list: List[str],
        html: bool,
        attachments: Optional[List[EmailAttachment]] = None,
    ) -> Dict[str, Any]:
        """Construye el JSON requerido por el endpoint /sendMail de Microsoft Graph."""
        msg_payload: Dict[str, Any] = {
            "subject": subject or "(Sin asunto)",
            "body": {
                "contentType": "HTML" if html else "Text",
                "content": message or "",
            },
            "toRecipients": [
                {"emailAddress": {"address": addr}} for addr in to_list
            ],
        }

        if cc_list:
            msg_payload["ccRecipients"] = [
                {"emailAddress": {"address": addr}} for addr in cc_list
            ]

        if bcc_list:
            msg_payload["bccRecipients"] = [
                {"emailAddress": {"address": addr}} for addr in bcc_list
            ]

        if attachments:
            graph_attachments = []
            for att in attachments:
                mime_type = att.content_type
                if not mime_type:
                    guessed, _ = mimetypes.guess_type(att.filename)
                    mime_type = guessed or "application/octet-stream"

                graph_attachments.append({
                    "@odata.type": "#microsoft.graph.fileAttachment",
                    "name": att.filename,
                    "contentType": mime_type,
                    "contentBytes": base64.b64encode(att.content_bytes).decode("utf-8"),
                })
            msg_payload["attachments"] = graph_attachments

        return {
            "message": msg_payload,
            "saveToSentItems": True,
        }

    @classmethod
    def send_email(
        cls,
        to: str,
        subject: str,
        message: str,
        company_id: Optional[int] = None,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
        html: bool = True,
        attachments: Optional[List[EmailAttachment]] = None,
    ) -> bool:
        EMAIL_ENABLED = True  # Cambiar a False para deshabilitar envíos

        sender_email = getattr(settings, "SMTP_FROM_EMAIL", None)

        logger.info("=" * 60)
        logger.info("INICIO send_email() [Microsoft Graph API]")
        logger.info(f"  EMAIL_ENABLED : {EMAIL_ENABLED}")
        logger.info(f"  Destinatario  : {to!r}")
        logger.info(f"  Asunto        : {subject!r}")
        logger.info(f"  company_id    : {company_id!r}")
        logger.info(f"  CC entrada    : {cc}")
        logger.info(f"  BCC entrada   : {bcc}")
        logger.info(f"  HTML          : {html}")
        logger.info(f"  FROM_EMAIL    : {sender_email!r}")

        if not EMAIL_ENABLED:
            logger.warning("Envío deshabilitado (EMAIL_ENABLED=False). Email NO enviado.")
            return True

        # ── Validaciones previas ──────────────────────────────────────────────
        to_list = cls._parse_emails(to) if to else []
        if not to_list:
            logger.error("FALLO: El campo 'to' está vacío o es None. No se puede enviar.")
            return False

        if not subject or not subject.strip():
            logger.warning("El campo 'subject' está vacío.")

        if not message or not message.strip():
            logger.warning("El campo 'message' está vacío.")

        try:
            # ── CC / BCC ──────────────────────────────────────────────────────
            cc_list = cls._parse_emails(cc) if cc else []
            bcc_list = cls._parse_emails(bcc) if bcc else []

            if company_id != 90:
                default_cc = ['dalmaquinaria@ddg.com.mx', 'david@ddg.com.mx', 'ventas.unm@ddg.com.mx']
                default_bcc = ['operacionmbackup@gmail.com']
                # Evitamos duplicar en CC un correo que ya esté en TO
                cc_list = list(set(cc_list + default_cc) - set(to_list))
                bcc_list = list(set(bcc_list + default_bcc) - set(to_list) - set(cc_list))
                logger.debug("company_id != 90 → CC/BCC por defecto aplicados.")
            else:
                logger.debug("company_id == 90 → Sin CC/BCC por defecto.")

            logger.info(f"  TO final  : {to_list}")
            logger.info(f"  CC final  : {cc_list}")
            logger.info(f"  BCC final : {bcc_list}")

            payload = cls._build_graph_payload(
                to_list=to_list,
                subject=subject,
                message=message,
                cc_list=cc_list,
                bcc_list=bcc_list,
                html=html,
                attachments=attachments,
            )

            graph_url = f"https://graph.microsoft.com/v1.0/users/{sender_email}/sendMail"

            with httpx.Client(timeout=30.0) as client:
                token = cls._get_access_token(client)
                headers = {
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                }

                logger.debug(f"Enviando POST a {graph_url}...")
                response = client.post(graph_url, json=payload, headers=headers)

                # Si el token fue revocado antes de tiempo (401), forzamos renovación 1 vez
                if response.status_code == 401:
                    logger.warning("Token rechazado (401). Renovando token y reintentando...")
                    cls._access_token = None
                    token = cls._get_access_token(client)
                    headers["Authorization"] = f"Bearer {token}"
                    response = client.post(graph_url, json=payload, headers=headers)

                if response.status_code not in (200, 202):
                    logger.error(
                        f"FALLO GRAPH API ({response.status_code}): {response.text}"
                    )
                    logger.info("=" * 60)
                    return False

            logger.info("Email enviado EXITOSAMENTE vía Microsoft Graph API.")
            logger.info("=" * 60)
            return True

        except httpx.TimeoutException:
            logger.error("TIMEOUT: Microsoft Graph API no respondió dentro de 30 segundos.")
            logger.error(traceback.format_exc())
        except httpx.RequestError as e:
            logger.error(f"FALLO DE RED / CONEXIÓN HTTPX: {e}")
            logger.error(traceback.format_exc())
        except Exception as e:
            logger.error(f"ERROR INESPERADO: {type(e).__name__}: {e}")
            logger.error(traceback.format_exc())

        logger.info("=" * 60)
        return False