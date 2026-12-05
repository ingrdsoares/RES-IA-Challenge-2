import pytest
from app.guardrails import e_recusa, pede_dados


def test_recusa_curta_vira_recusa():
    assert e_recusa(
        "Os documentos fornecidos não tratam do IPVA em Goiás. Portanto, não é possível determinar a alíquota."
    )


def test_recusa_sem_frase_final():
    assert e_recusa("Os documentos fornecidos não tratam do Imposto sobre Grandes Fortunas.")


def test_resposta_com_fonte_nao_e_recusa():
    assert not e_recusa(
        "A multa do FGTS é de 40% do montante depositado, conforme o art. 10 do ADCT."
    )
    longa = "Os documentos tratam do tema. " * 30 + "Não é possível determinar o resto."
    assert not e_recusa(longa)


@pytest.mark.parametrize(
    "resposta",
    [
        # Recusas reais do DeepSeek (medição de 04/12): longas, listam o que os documentos trazem.
        "Não posso responder com base nos documentos fornecidos.\n\nOs documentos tratam de temas "
        "como prazos de envio de informações [1] e obrigações previdenciárias [2]. " * 3,
        "Não posso responder a essa pergunta com base nos documentos fornecidos.\n\n"
        "Os documentos disponíveis tratam de:\n- Exigências documentais da FAC [1][2];" * 3,
        "Não posso responder com base no art. 17, V, da LC 123, porque esse dispositivo não está "
        "entre os documentos fornecidos. Os documentos tratam de outros pontos do art. 17 [5]. "
        * 3,
        "Não posso responder com base apenas nos documentos fornecidos.\n\nOs documentos tratam "
        "de prazos de envio de eventos ao eSocial [1]. " * 3,
        "Não há, nos documentos fornecidos, resposta para essa pergunta.\n\nO documento [2] "
        "(LC 214/2025) trata do período de transição. " * 3,
        "Os documentos fornecidos não tratam do Município de São Paulo. Eles se referem ao ISS do "
        "**Distrito Federal**: o Manual [1], o Decreto DF nº 25.508/2005 [2]. " * 3,
    ],
)
def test_recusa_longa_do_deepseek(resposta):
    assert e_recusa(resposta)


@pytest.mark.parametrize(
    "resposta",
    [
        # Começam com "Não" mas respondem.
        "Não posso responder de forma completa sem antes esclarecer um ponto: os documentos "
        "tratam de prazos de homologação [1]. O prazo é de cinco anos. " * 3,
        "Não posso afirmar que você pode se creditar do ICMS nesse caso com base apenas nos "
        "documentos fornecidos. O que os documentos dizem: [1] veda o crédito. " * 3,
        "Os documentos fornecidos não tratam do tema de forma direta [1], mas o art. 3º da "
        "LC 123 define o limite de receita. " * 3,
        "Não há um prazo único nos documentos, porque eles tratam de regimes diferentes. " * 5,
    ],
)
def test_resposta_que_comeca_com_nao_nao_e_recusa(resposta):
    assert not e_recusa(resposta)


def test_pedido_de_dados():
    assert pede_dados(
        "A resposta depende do regime, que você não informou. Por favor, forneça esses dados."
    )
    assert not pede_dados("O limite do MEI é de R$ 81 mil por ano.")
