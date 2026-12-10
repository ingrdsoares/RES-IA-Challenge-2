import json
import logging

from app.observabilidade.logs import REQUEST_ID, configurar_logs


def ultima_linha(capsys) -> dict:
    return json.loads(capsys.readouterr().out.strip().splitlines()[-1])


def test_log_json_tem_request_id_e_redige_cpf(capsys):
    configurar_logs("api")
    token = REQUEST_ID.set("abc")
    try:
        logging.getLogger("x").warning("cpf %s", "123.456.789-09")
        linha = ultima_linha(capsys)
    finally:
        REQUEST_ID.reset(token)
    assert linha["request_id"] == "abc"
    assert "123.456" not in linha["mensagem"]
    assert linha["servico"] == "api"
    assert linha["nivel"] == "WARNING"
    assert set(linha) >= {"ts", "nivel", "servico", "logger", "mensagem"}


def test_log_json_sem_request_id_omite_o_campo(capsys):
    configurar_logs("worker")
    logging.getLogger("x").warning("sem requisição")
    linha = ultima_linha(capsys)
    assert "request_id" not in linha
    assert linha["servico"] == "worker"


def test_log_json_traz_excecao_redigida(capsys):
    configurar_logs("dispatcher")
    try:
        raise ValueError("falha com CPF 123.456.789-09")
    except ValueError:
        logging.getLogger("x").exception("operação falhou")
    linha = ultima_linha(capsys)
    assert linha["mensagem"] == "operação falhou"
    assert "ValueError" in linha["excecao"]
    assert "123.456" not in linha["excecao"]
