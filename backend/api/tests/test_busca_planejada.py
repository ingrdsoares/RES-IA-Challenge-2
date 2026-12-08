import contextvars
import threading

from app.config import Settings
from app.models import PlanoBusca
from app.rag import RagService
from app.schemas import Source

PLANO = PlanoBusca(
    normas=("lc:87",), artigos=(("lc:87", "12"),), consultas=("fato gerador do ICMS",)
)


def fonte(texto, score=0.8):
    return Source(id=texto, text=texto, source="Fonte", score=score)


class Store:
    def __init__(self, score_artigo=0.8, score_dentro=0.8):
        self.consultas, self.normas, self.artigos, self.dentro = [], [], [], []
        self.lotes = 0
        self.score_artigo, self.score_dentro = score_artigo, score_dentro

    def ensure_collection(self):
        pass

    def count(self):
        return 1

    def search_norms(self, vetor, chaves):
        if not chaves:
            return [], []
        self.normas.append(list(chaves))
        # lc:999 ausente na base: a do plano não pode virar aviso.
        return [fonte(f"norma {c}") for c in chaves], ["lc:999"]

    def search_articles(self, vetor, pares):
        if not pares:
            return []
        self.artigos.append(list(pares))
        return [fonte(f"artigo {n} {a}", self.score_artigo) for n, a in pares]

    def search_in_norms(self, pedidos):
        self.lotes += 1
        respostas = []
        for _, normas, limite in pedidos:
            self.dentro.append((tuple(normas), limite))
            respostas.append(
                [
                    fonte(f"{n} {i}", self.score_dentro)
                    for n in normas
                    for i in range(min(limite, 2))
                ]
            )
        return respostas

    def search(self, vetor, pergunta):
        self.consultas.append(pergunta)
        return [fonte(f"{pergunta} 1")]

    def close(self):
        pass


class Modelos:
    def __init__(self, plano=PLANO, respostas=("Resposta [1]",)):
        self.plano = plano
        self.respostas = list(respostas)
        self.chamadas_plano = 0
        self.fontes = self.ausentes = None

    def embed_question(self, pergunta):
        return [1.0]

    def embed_questions(self, perguntas):
        self.lotes_embedding = getattr(self, "lotes_embedding", 0) + 1
        return [[1.0] for _ in perguntas]

    def plano_busca(self, pergunta):
        self.chamadas_plano += 1
        return self.plano

    def answer(self, pergunta, fontes, ausentes=()):
        self.fontes, self.ausentes = fontes, list(ausentes)
        return self.respostas.pop(0) if len(self.respostas) > 1 else self.respostas[0]

    def check_models(self):
        pass

    def close(self):
        pass


def consultar(pergunta, store=None, modelos=None, **settings):
    store, modelos = store or Store(), modelos or Modelos()
    settings = {"reranker_url": None, "busca_planejada": True} | settings
    resposta = RagService(Settings(**settings), store, modelos).query(pergunta)
    return resposta, store, modelos


def test_plano_entra_nos_candidatos_sem_virar_citado():
    _, store, modelos = consultar("Quando o ICMS incide?")
    assert modelos.chamadas_plano == 1
    # A consulta do plano busca dentro da norma do plano, não na base inteira.
    assert store.consultas == ["Quando o ICMS incide?"]
    assert store.dentro == [(("lc:87",), 6), (("lc:87",), 6)]
    assert store.artigos == [[("lc:87", "12")]]
    textos = [f.text for f in modelos.fontes]
    assert "lc:87 0" in textos and "artigo lc:87 12" in textos


def test_plano_nao_gera_aviso_de_norma_ausente():
    _, store, modelos = consultar("Quando o ICMS incide?")
    # search_norms é a busca que aponta ausentes; o plano não passa por ela.
    assert store.dentro and store.normas == []
    assert modelos.ausentes == []


def test_plano_nao_roda_com_norma_citada():
    _, _, modelos = consultar("O que diz a LC 87 sobre importação?")
    assert modelos.chamadas_plano == 0
    _, _, modelos = consultar("O que diz o art. 12 da LC 87?")
    assert modelos.chamadas_plano == 0


def test_flag_desligada_nao_chama_plano_nem_exige_prompt(monkeypatch):
    _, store, modelos = consultar("Quando o ICMS incide?", busca_planejada=False)
    assert modelos.chamadas_plano == 0 and store.normas == []

    carregados = []
    monkeypatch.setattr("app.rag.load_prompt", lambda nome, **_: carregados.append(nome))
    for ligada in (False, True):
        carregados.clear()
        settings = Settings(reranker_url=None, busca_planejada=ligada)
        RagService(settings, Store(), Modelos()).ready()
        assert ("rag/plano-busca" in carregados) is ligada


def com_reranker(store, **settings):
    settings = {"reranker_url": "http://reranker", "busca_planejada": True} | settings
    servico = RagService(Settings(**settings), store, Modelos())
    servico.reranker = RerankerEspiao()
    return servico


def test_com_reranker_trechos_do_plano_entram_mesmo_abaixo_do_limiar():
    servico = com_reranker(Store(score_artigo=0.3, score_dentro=0.1), score_threshold=0.5)
    servico.query("Quando o ICMS incide?")
    textos = [f.text for f in servico.models.fontes]
    assert "artigo lc:87 12" in textos and "lc:87 0" in textos


def test_sem_reranker_o_plano_passa_pelo_limiar():
    # Sem quem ordene, trecho fraco do plano encheria o topo de pergunta fora do acervo.
    store = Store(score_artigo=0.3, score_dentro=0.1)
    _, _, modelos = consultar("Quando o ICMS incide?", store, score_threshold=0.5)
    textos = [f.text for f in modelos.fontes]
    assert "Quando o ICMS incide? 1" in textos
    assert "artigo lc:87 12" not in textos and "lc:87 0" not in textos


def test_consultas_do_plano_nao_rodam_sem_normas():
    modelos = Modelos(plano=PlanoBusca(consultas=("fato gerador",)))
    _, store, modelos = consultar("Quando o ICMS incide?", modelos=modelos)
    assert modelos.chamadas_plano == 1
    assert store.dentro == [] and store.consultas == ["Quando o ICMS incide?"]


def test_consultas_usam_tambem_as_normas_dos_artigos():
    plano = PlanoBusca(artigos=(("lc:87", "12"),), consultas=("fato gerador",))
    _, store, _ = consultar("Quando o ICMS incide?", modelos=Modelos(plano=plano))
    assert store.dentro == [(("lc:87",), 6), (("lc:87",), 6)]


def test_consulta_divide_os_trechos_entre_as_normas():
    # Uma norma grande (LC 123, 566 trechos) não ocupa sozinha a cota da consulta.
    plano = PlanoBusca(normas=("lc:87", "lc:116"), consultas=("fato gerador",))
    _, store, _ = consultar("Quando o ICMS incide?", modelos=Modelos(plano=plano))
    assert store.dentro == [
        (("lc:87",), 6),
        (("lc:116",), 6),
        (("lc:87",), 3),
        (("lc:116",), 3),
    ]


def test_buscas_do_plano_vao_num_lote_so():
    _, store, modelos = consultar("Quando o ICMS incide?")
    assert store.lotes == 1 and modelos.lotes_embedding == 1


def test_plano_trechos_por_norma_vem_das_settings():
    _, store, _ = consultar("Quando o ICMS incide?", plano_trechos_por_norma=3)
    assert store.dentro == [(("lc:87",), 3), (("lc:87",), 3)]


def test_segunda_busca_reaproveita_o_plano():
    modelos = Modelos(respostas=("Os documentos não tratam disso.", "Resposta [1]"))
    resposta, store, modelos = consultar(
        "Quando o ICMS incide?",
        modelos=modelos,
        guardrails_texto=True,
        retry_recusa=True,
    )
    assert modelos.chamadas_plano == 1
    assert len(store.dentro) == 4  # norma e consulta, nas duas buscas
    assert resposta.status == "answered"


def test_sem_reranker_a_busca_da_pergunta_vem_antes_do_plano():
    _, _, modelos = consultar("Quando o ICMS incide?")
    assert modelos.fontes[0].text == "Quando o ICMS incide? 1"


def test_plano_corre_em_paralelo_com_a_busca_da_pergunta():
    # O plano espera a busca da pergunta: em sequência, a espera estoura.
    buscou = threading.Event()

    class StoreSinaliza(Store):
        def search(self, vetor, pergunta):
            buscou.set()
            return super().search(vetor, pergunta)

    class ModelosEspera(Modelos):
        def plano_busca(self, pergunta):
            self.viu_a_busca = buscou.wait(2)
            return super().plano_busca(pergunta)

    _, store, modelos = consultar("Quando o ICMS incide?", StoreSinaliza(), ModelosEspera())
    assert modelos.viu_a_busca
    assert store.dentro  # o plano ainda chega às buscas


def test_plano_fica_no_mesmo_trace():
    marca = contextvars.ContextVar("marca", default=None)

    class ModelosTrace(Modelos):
        def plano_busca(self, pergunta):
            self.marca = marca.get()
            return super().plano_busca(pergunta)

    marca.set("trace da pergunta")
    _, _, modelos = consultar("Quando o ICMS incide?", modelos=ModelosTrace())
    assert modelos.marca == "trace da pergunta"


class RerankerEspiao:
    def __init__(self):
        self.reforcados = None

    def reordenar(self, pergunta, fontes, reforcados=frozenset()):
        self.reforcados = set(reforcados)
        return fontes

    def close(self):
        pass


def test_reforco_vai_para_todos_os_achados_do_plano():
    servico = RagService(Settings(reranker_url=None, busca_planejada=True), Store(), Modelos())
    servico.reranker = RerankerEspiao()
    servico.query("Quando o ICMS incide?")
    assert servico.reranker.reforcados == {"lc:87 0", "lc:87 1", "artigo lc:87 12"}
