import io
import logging

from app.sanitizer import (
    LGPDSanitizingFormatter,
    sanitize_dict,
    sanitize_text,
)


def test_sanitize_text_cpf():
    raw = "O sócio tem CPF 123.456.789-00 e solicitou cálculo de DAS."
    sanitized = sanitize_text(raw)
    assert "123.456.789-00" not in sanitized
    assert "[CPF REDIGIDO]" in sanitized


def test_sanitize_text_cnpj():
    raw = "A empresa possui CNPJ 12.345.678/0001-90 cadastrado no Simples."
    sanitized = sanitize_text(raw)
    assert "12.345.678/0001-90" not in sanitized
    assert "[CNPJ REDIGIDO]" in sanitized


def test_sanitize_text_email_and_phone():
    raw = "Contato do titular: maria.silva@empresa.com.br ou (11) 98765-4321."
    sanitized = sanitize_text(raw)
    assert "maria.silva@empresa.com.br" not in sanitized
    assert "[EMAIL REDIGIDO]" in sanitized
    assert "98765-4321" not in sanitized
    assert "[TELEFONE REDIGIDO]" in sanitized


def test_sanitize_text_token_bearer():
    raw = "Requisição autorizada com Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.xyz."
    sanitized = sanitize_text(raw)
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in sanitized
    assert "[TOKEN REDIGIDO]" in sanitized


def test_sanitize_dict_sensitive_keys():
    payload = {
        "usuario": "Carlos MEI",
        "email": "carlos@mei.com.br",
        "cpf": "111.222.333-44",
        "senha": "super_secret_password_123",
        "detalhes": {"token": "secret_token_abc", "faturamento_anual": 75000.0},
    }
    cleaned = sanitize_dict(payload)
    assert cleaned["senha"] == "[CONFIDENCIAL]"
    assert cleaned["cpf"] == "[DADO IDENTIFICADOR REDIGIDO]"
    assert cleaned["detalhes"]["token"] == "[CONFIDENCIAL]"
    assert "[EMAIL REDIGIDO]" in cleaned["email"]


def test_lgpd_formatter_redacts_logs():
    log_stream = io.StringIO()
    handler = logging.StreamHandler(log_stream)
    handler.setFormatter(LGPDSanitizingFormatter("%(levelname)s - %(message)s"))

    logger = logging.getLogger("test_lgpd_logger")
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)

    logger.info("Processando empresa CNPJ 98.765.432/0001-10 de socio CPF 999.888.777-66")
    handler.flush()

    output = log_stream.getvalue()
    assert "98.765.432/0001-10" not in output
    assert "999.888.777-66" not in output
    assert "[CNPJ REDIGIDO]" in output
    assert "[CPF REDIGIDO]" in output


def test_uuid_nao_e_confundido_com_telefone():
    # Ids de operação e request_id nos logs precisam ficar intactos para a correlação.
    raw = "job a1a616d1-196b-4321-9876-e1f6cc4db33e ok; contato (11) 98765-4321"
    sanitized = sanitize_text(raw)
    assert "a1a616d1-196b-4321-9876-e1f6cc4db33e" in sanitized
    assert "98765-4321" not in sanitized
